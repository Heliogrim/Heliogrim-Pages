# Canvas: Uber-Shader Draft (fine stage, ASL)

**Status**: <span class="hg-status exploration">exploration</span> 2026-12-09. A first draft of the `fine` dispatch from the [canvas primitives exploration, section 4.4](canvas-primitives-exploration.md#44-dispatches), for [W42.4](work.md). **Not compiled.** The syntax follows the compute shaders that pass `IrSpirvGateTest` (storage blocks, `workgroup` memory, `@compute (local_size = ...)`, `barrier()`, `for`, structs). Builtin names marked `// check:` are guesses and must be checked against `Engine.Accel.Lang/Ir/Builtin.hpp` before use.

## What the draft shows

- **One workgroup per dirty 16×16 tile**, 8×8 lanes, 2×2 pixels per lane, all accumulators in registers.
- **The command loop is workgroup-uniform.** All 64 lanes load one command each into LDS, then every lane walks the same list. The `if` chain on the opcode therefore never masks lanes by kind: ASL `switch` (W11.5 B1) and subgroup operations (B6) are not needed.
- **Per-tile classification from `ptcl_build`**: `CLASS_SOLID` skips the distance evaluation, `CLASS_EDGE` runs it.
- **Groups** combine signed distances (union, subtract, intersect, smooth union) and take coverage once. **Clips** and **opacity layers** use small per-pixel stacks.
- **Left out of the draft**: closed paths with winding (per-tile segment lists, W42.6), plots with a filled area, gradients beyond 2 stops, the conic gradient, patterns, dashes on curves, cubic Béziers (flattened to polylines on the CPU, Q42.4), nested groups (the draft supports depth 1).

## Draft

```text
// ---- records (layouts match the exploration, section 4.3) -------------------------------

// Command, 16 B: x = opcode | class << 8 | flags << 16, y = primitive index,
//                z = paint index, w = argument (group op, layer alpha in 1/65535)
// Primitive, 48 B: head.x = flags, head.y = geom offset, head.z = geom count, head.w = unused
//                  a, b = kind data (see each opcode)
struct Prim { u32vec4 head; f32vec4 a; f32vec4 b; };

// Paint: kind 0 = solid (c0), 1 = linear (c0 -> c1 from g.xy to g.zw), 2 = radial (centre g.xy, radius g.z)
struct Paint { f32vec4 c0; f32vec4 c1; f32vec4 g; u32vec4 info; };

@input (mode = bind, id = "canvas-prims", class = storage) block prims { Prim[] list; };
@input (mode = bind, id = "canvas-geom", class = storage) block geom { f32vec2[] points; };
@input (mode = bind, id = "canvas-paints", class = storage) block paints { Paint[] list; };
@input (mode = bind, id = "canvas-ptcl", class = storage) block ptcl { u32vec4[] cmds; };
@input (mode = bind, id = "canvas-tiles", class = storage) block tiles { u32vec2[] range; };   // (offset, count) per tile
@input (mode = bind, id = "canvas-dirty", class = storage) block dirty { u32[] tile; };        // compacted dirty tile ids
@input (mode = bind, id = "canvas-atlas", class = texture) texture2d atlas;                    // MSDF glyphs and icons
@input (mode = bind, id = "canvas-atlas-sampler", class = sampler) sampler atlas_sampler;
@input (mode = bind, id = "canvas-target", class = image, access = write) image2d<rgba16f> target;
@input (mode = bind, id = "canvas-frame", class = push) block frame { u32 tiles_x; f32 aa; };

const OP_FILL_SOLID: u32 = 0u;     // a = colour is the paint; covers the whole tile
const OP_BOX: u32 = 1u;            // a = centre.xy, half.xy; b = radii (tr, br, tl, bl)
const OP_ELLIPSE: u32 = 2u;        // a = centre.xy, radii.xy (circle and point: radii equal)
const OP_ARC: u32 = 3u;            // a = centre.xy, radius, thickness; b = rot.cos, rot.sin, aperture.sin, aperture.cos
const OP_LINE: u32 = 4u;           // a = p0.xy, p1.xy; b = width, dash on, dash period, unused
const OP_POLYLINE: u32 = 5u;       // head.y/z = points; b.x = width
const OP_QBEZ: u32 = 6u;           // a = p0.xy, p1.xy; b = p2.xy, width, unused
const OP_TRIANGLE: u32 = 7u;       // head.y = 3 points
const OP_GLYPH: u32 = 8u;          // a = screen rect min.xy max.xy; b = atlas uv rect; head.w unused
const OP_IMAGE: u32 = 9u;          // as glyph, sampled colour instead of distance
const OP_SHADOW_BOX: u32 = 10u;    // as box; head.w = sigma bits
const OP_CLIP_BEGIN: u32 = 16u;    // primitive = clip shape (box)
const OP_CLIP_END: u32 = 17u;
const OP_GROUP_BEGIN: u32 = 18u;   // w = 0 union, 1 subtract, 2 intersect, 3 smooth union (k = prim a.x)
const OP_GROUP_END: u32 = 19u;     // z = paint of the group
const OP_LAYER_BEGIN: u32 = 20u;
const OP_LAYER_END: u32 = 21u;     // w = alpha

const CLASS_EDGE: u32 = 0u;
const CLASS_SOLID: u32 = 1u;
const FLAG_STROKE: u32 = 1u;
const FLAG_IN_GROUP: u32 = 2u;     // primitive returns a distance to the group, does not paint
const FLAG_BUTT: u32 = 4u;

const BIG: f32 = 1.0e9;

// ---- distance functions (Inigo Quilez 2D distance functions, reimplemented) ----------------

fn sd_round_box(p: f32vec2, half: f32vec2, radii: f32vec4) -> f32 {
	let r = p.x > 0.0 ? radii.xy : radii.zw;
	let rr = p.y > 0.0 ? r.x : r.y;
	let q = abs(p) - half + f32vec2(rr, rr);
	return min(max(q.x, q.y), 0.0) + length(max(q, f32vec2(0.0, 0.0))) - rr;
}

fn sd_ellipse_approx(p: f32vec2, ab: f32vec2) -> f32 {
	// exact for circles; first-order approximation otherwise (enough for UI sizes)
	let k1 = length(p / ab);
	let k2 = length(p / (ab * ab));
	return k1 * (k1 - 1.0) / max(k2, 1.0e-6);
}

fn sd_arc(p: f32vec2, sc: f32vec2, ra: f32, rb: f32) -> f32 {
	// sc = (sin, cos) of half the aperture, arc symmetric around +y
	let q = f32vec2(abs(p.x), p.y);
	let d = sc.y * q.x > sc.x * q.y ? length(q - sc * ra) : abs(length(q) - ra);
	return d - rb;
}

fn sd_segment(p: f32vec2, a: f32vec2, b: f32vec2) -> f32 {
	let pa = p - a;
	let ba = b - a;
	let h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

fn seg_param(p: f32vec2, a: f32vec2, b: f32vec2) -> f32 {
	let ba = b - a;
	return dot(p - a, ba) / dot(ba, ba);
}

fn cbrt_signed(x: f32) -> f32 {
	return sign(x) * pow(abs(x), 1.0 / 3.0);
}

fn sd_qbezier(p: f32vec2, a: f32vec2, b: f32vec2, c: f32vec2) -> f32 {
	// closed form: nearest point on a quadratic via the cubic resolvent
	let ab = b - a;
	let bc = a - 2.0 * b + c;
	let ap = a - p;
	let kk = 1.0 / max(dot(bc, bc), 1.0e-8);
	let kx = kk * dot(ab, bc);
	let ky = kk * (2.0 * dot(ab, ab) + dot(ap, bc)) / 3.0;
	let kz = kk * dot(ap, ab);
	let pp = ky - kx * kx;
	let q = kx * (2.0 * kx * kx - 3.0 * ky) + kz;
	let h = q * q + 4.0 * pp * pp * pp;
	let res = 0.0;
	if (h >= 0.0) {
		let sh = sqrt(h);
		let t = clamp(cbrt_signed((sh - q) * 0.5) + cbrt_signed((-sh - q) * 0.5) - kx, 0.0, 1.0);
		let d = ap + (2.0 * ab + bc * t) * t;
		res = length(d);
	} else {
		let z = sqrt(-pp);
		let v = acos(q / (pp * z * 2.0)) / 3.0;    // check: acos builtin name
		let m = cos(v);
		let n = sin(v) * 1.732050808;
		let t0 = clamp((m + m) * z - kx, 0.0, 1.0);
		let t1 = clamp((-n - m) * z - kx, 0.0, 1.0);
		let d0 = ap + (2.0 * ab + bc * t0) * t0;
		let d1 = ap + (2.0 * ab + bc * t1) * t1;
		res = sqrt(min(dot(d0, d0), dot(d1, d1)));
	}
	return res;
}

fn cross2(a: f32vec2, b: f32vec2) -> f32 {
	return a.x * b.y - a.y * b.x;
}

fn sd_triangle(p: f32vec2, p0: f32vec2, p1: f32vec2, p2: f32vec2) -> f32 {
	let e0 = p1 - p0;
	let e1 = p2 - p1;
	let e2 = p0 - p2;
	let v0 = p - p0;
	let v1 = p - p1;
	let v2 = p - p2;
	let q0 = v0 - e0 * clamp(dot(v0, e0) / dot(e0, e0), 0.0, 1.0);
	let q1 = v1 - e1 * clamp(dot(v1, e1) / dot(e1, e1), 0.0, 1.0);
	let q2 = v2 - e2 * clamp(dot(v2, e2) / dot(e2, e2), 0.0, 1.0);
	let s = sign(cross2(e0, e2));
	let d0 = f32vec2(dot(q0, q0), s * cross2(v0, e0));
	let d1 = f32vec2(dot(q1, q1), s * cross2(v1, e1));
	let d2 = f32vec2(dot(q2, q2), s * cross2(v2, e2));
	let d = min(min(d0, d1), d2);
	return -sqrt(d.x) * sign(d.y);
}

fn median3(v: f32vec3) -> f32 {
	return max(min(v.x, v.y), min(max(v.x, v.y), v.z));
}

fn erf_approx(x: f32) -> f32 {
	// Abramowitz and Stegun 7.1.26 style, |error| < 5e-4 (enough for 8-bit shadows)
	let s = sign(x);
	let a = abs(x);
	let t = 1.0 / (1.0 + 0.47047 * a);
	let y = 1.0 - (0.3480242 * t - 0.0958798 * t * t + 0.7478556 * t * t * t) * exp(-a * a);
	return s * y;
}

fn coverage(d: f32, aa: f32) -> f32 {
	return clamp(0.5 - d / aa, 0.0, 1.0);
}

fn paint_at(pi: u32, p: f32vec2) -> f32vec4 {
	let pt = paints.list[pi];
	let c = pt.c0;
	if (pt.info.x == 1u) {
		let dir = pt.g.zw - pt.g.xy;
		let t = clamp(dot(p - pt.g.xy, dir) / dot(dir, dir), 0.0, 1.0);
		c = mix(pt.c0, pt.c1, t);
	} else if (pt.info.x == 2u) {
		let t = clamp(length(p - pt.g.xy) / pt.g.z, 0.0, 1.0);
		c = mix(pt.c0, pt.c1, t);
	}
	return f32vec4(c.rgb * c.a, c.a);    // premultiplied
}

// Signed distance of one primitive at p. Uniform per command: every lane takes the same branch.
fn prim_distance(op: u32, pr: Prim, p: f32vec2) -> f32 {
	let d = BIG;
	if (op == OP_BOX || op == OP_SHADOW_BOX || op == OP_CLIP_BEGIN) {
		d = sd_round_box(p - pr.a.xy, pr.a.zw, pr.b);
	} else if (op == OP_ELLIPSE) {
		d = sd_ellipse_approx(p - pr.a.xy, pr.a.zw);
	} else if (op == OP_ARC) {
		let l = p - pr.a.xy;
		let r = f32vec2(pr.b.x * l.x + pr.b.y * l.y, -pr.b.y * l.x + pr.b.x * l.y);
		d = sd_arc(r, pr.b.zw, pr.a.z, pr.a.w * 0.5);
	} else if (op == OP_LINE) {
		d = sd_segment(p, pr.a.xy, pr.a.zw) - pr.b.x * 0.5;
		if ((pr.head.x & FLAG_BUTT) != 0u) {
			let len = length(pr.a.zw - pr.a.xy);
			let along = abs(seg_param(p, pr.a.xy, pr.a.zw) - 0.5) * len - len * 0.5;
			d = max(d, along);
		}
		if (pr.b.z > 0.0) {
			// dash: arc length along the segment, on for b.y of every b.z pixels
			let s = seg_param(p, pr.a.xy, pr.a.zw) * length(pr.a.zw - pr.a.xy);
			let ph = s - pr.b.z * floor(s / pr.b.z);
			d = max(d, max(ph - pr.b.y, -ph));    // > 0 in the gap, <= 0 inside the dash
		}
	} else if (op == OP_POLYLINE) {
		// loop count is uniform: every lane walks the same points
		let first = pr.head.y;
		let n = pr.head.z;
		for (let i = 1u; i < n; i++) {
			d = min(d, sd_segment(p, geom.points[first + i - 1u], geom.points[first + i]));
		}
		d = d - pr.b.x * 0.5;
	} else if (op == OP_QBEZ) {
		d = sd_qbezier(p, pr.a.xy, pr.a.zw, pr.b.xy) - pr.b.z * 0.5;
	} else if (op == OP_TRIANGLE) {
		let o = pr.head.y;
		d = sd_triangle(p, geom.points[o], geom.points[o + 1u], geom.points[o + 2u]);
	} else if (op == OP_GLYPH) {
		let t = (p - pr.a.xy) / (pr.a.zw - pr.a.xy);
		let uv = mix(pr.b.xy, pr.b.zw, t);
		let msd = sample_lod(atlas, atlas_sampler, uv, 0.0).rgb;    // check: explicit-lod sample in compute
		let px_range = 4.0;    // shortcut: fixed atlas range, move into the record with the glyph cache (W42.3)
		d = (0.5 - median3(msd)) * px_range;
		d = max(d, sd_round_box(p - (pr.a.xy + pr.a.zw) * 0.5, (pr.a.zw - pr.a.xy) * 0.5, f32vec4(0.0)));
	}
	if ((pr.head.x & FLAG_STROKE) != 0u && op != OP_LINE && op != OP_POLYLINE && op != OP_QBEZ) {
		d = abs(d) - pr.b.w * 0.5;    // shortcut: stroke width in b.w for closed shapes; box radii then move to the pool
	}
	return d;
}

fn combine(op: u32, acc: f32, d: f32, k: f32) -> f32 {
	let r = min(acc, d);
	if (op == 1u) {
		r = max(acc, -d);
	} else if (op == 2u) {
		r = max(acc, d);
	} else if (op == 3u) {
		let h = max(k - abs(acc - d), 0.0) / k;
		r = min(acc, d) - h * h * k * 0.25;
	}
	return r;
}

fn over(acc: f32vec4, src: f32vec4) -> f32vec4 {
	return src + acc * (1.0 - src.a);
}

// ---- fine stage --------------------------------------------------------------------------

workgroup cmd_cache: u32vec4[64];

@compute (local_size = [8, 8, 1])
fn main() {
	let tile = dirty.tile[workgroup_id.x];
	let tile_xy = u32vec2(tile % frame.tiles_x, tile / frame.tiles_x);
	let base_px = tile_xy * 16u + local_invocation_id.xy * 2u;

	// 2x2 pixels per lane, index i = x + 2y
	let acc: f32vec4[4];
	let clip: f32[4];
	let clip_stack: f32[16];       // 4 levels x 4 pixels
	let layer_stack: f32vec4[8];   // 2 levels x 4 pixels; deeper layers fold opacity on the CPU
	let group_d: f32[4];
	for (let i = 0u; i < 4u; i++) {
		acc[i] = f32vec4(0.0, 0.0, 0.0, 0.0);
		clip[i] = 1.0;
		group_d[i] = BIG;
	}
	// workgroup-uniform state: derived only from the command stream
	let clip_depth = 0u;
	let layer_depth = 0u;
	let group_op = 0u;
	let group_k = 0.0;
	let group_first = false;

	let range = tiles.range[tile];
	for (let chunk = 0u; chunk < range.y; chunk += 64u) {
		barrier();
		if (chunk + local_invocation_index < range.y) {
			cmd_cache[local_invocation_index] = ptcl.cmds[range.x + chunk + local_invocation_index];
		}
		barrier();
		let n = min(64u, range.y - chunk);

		for (let c = 0u; c < n; c++) {
			let cmd = cmd_cache[c];                 // same address in every lane: broadcast read
			let op = cmd.x & 0xFFu;
			let cls = (cmd.x >> 8u) & 0xFFu;
			let pr = prims.list[cmd.y];

			if (op == OP_GROUP_BEGIN) {
				group_op = cmd.w;
				group_k = pr.a.x;
				group_first = true;
				for (let i = 0u; i < 4u; i++) { group_d[i] = BIG; }
			} else if (op == OP_GROUP_END) {
				for (let i = 0u; i < 4u; i++) {
					let p = f32vec2(base_px + u32vec2(i & 1u, i >> 1u)) + f32vec2(0.5, 0.5);
					let cov = coverage(group_d[i], frame.aa) * clip[i];
					acc[i] = over(acc[i], paint_at(cmd.z, p) * cov);
				}
			} else if (op == OP_CLIP_BEGIN) {
				for (let i = 0u; i < 4u; i++) {
					let p = f32vec2(base_px + u32vec2(i & 1u, i >> 1u)) + f32vec2(0.5, 0.5);
					clip_stack[clip_depth * 4u + i] = clip[i];
					clip[i] = clip[i] * coverage(prim_distance(op, pr, p), frame.aa);
				}
				clip_depth += 1u;
			} else if (op == OP_CLIP_END) {
				clip_depth -= 1u;
				for (let i = 0u; i < 4u; i++) { clip[i] = clip_stack[clip_depth * 4u + i]; }
			} else if (op == OP_LAYER_BEGIN) {
				for (let i = 0u; i < 4u; i++) {
					layer_stack[layer_depth * 4u + i] = acc[i];
					acc[i] = f32vec4(0.0, 0.0, 0.0, 0.0);
				}
				layer_depth += 1u;
			} else if (op == OP_LAYER_END) {
				layer_depth -= 1u;
				let alpha = f32(cmd.w) / 65535.0;
				for (let i = 0u; i < 4u; i++) { acc[i] = over(layer_stack[layer_depth * 4u + i], acc[i] * alpha); }
			} else {
				// drawing commands
				for (let i = 0u; i < 4u; i++) {
					let p = f32vec2(base_px + u32vec2(i & 1u, i >> 1u)) + f32vec2(0.5, 0.5);
					if ((pr.head.x & FLAG_IN_GROUP) != 0u) {
						let d = prim_distance(op, pr, p);
						group_d[i] = group_first ? d : combine(group_op, group_d[i], d, group_k);
					} else if (op == OP_FILL_SOLID || cls == CLASS_SOLID) {
						acc[i] = over(acc[i], paint_at(cmd.z, p) * clip[i]);
					} else if (op == OP_IMAGE) {
						let t = (p - pr.a.xy) / (pr.a.zw - pr.a.xy);
						let s = sample_lod(atlas, atlas_sampler, mix(pr.b.xy, pr.b.zw, t), 0.0);    // check
						acc[i] = over(acc[i], f32vec4(s.rgb * s.a, s.a) * paint_at(cmd.z, p).a * clip[i]);
					} else if (op == OP_SHADOW_BOX) {
						let sigma = f32(pr.head.w) / 256.0;
						let d = prim_distance(op, pr, p);
						let cov = 0.5 - 0.5 * erf_approx(d / (1.41421356 * sigma));
						acc[i] = over(acc[i], paint_at(cmd.z, p) * cov * clip[i]);
					} else {
						let cov = coverage(prim_distance(op, pr, p), frame.aa);
						acc[i] = over(acc[i], paint_at(cmd.z, p) * cov * clip[i]);
					}
				}
				if ((pr.head.x & FLAG_IN_GROUP) != 0u) { group_first = false; }
			}
		}
	}

	for (let i = 0u; i < 4u; i++) {
		image_store(target, s32vec2(base_px + u32vec2(i & 1u, i >> 1u)), acc[i]);
	}
}
```

## Notes for the real shader

- **Register pressure** is the main risk. The uber shader's VGPR count is the maximum over all branches. `sd_qbezier`, the stacks and four accumulators are the heavy parts. Measure before splitting: first move the stacks to LDS (64 lanes × 4 pixels × 16 B = 4 KB per level), then try 1 pixel per lane.
- **Uniformity**: `op`, `cls`, `pr` and the depths come from the command stream, so they are uniform per workgroup. The SPIR-V backend should emit them as uniform values, and the B5 uniformity analysis can check that.
- **Shadow**: the erf glow is exact for straight edges. Corners need the closed-form rounded-box shadow (Wallace, Levien) as the next step.
- **Dashes**: the draft has them on lines only. Polylines and curves need an arc length per point in the pool.
- **Binning shader**: next to draft. It is lane-per-primitive with one kind per wave from the encoder's per-kind streams (exploration section 4.2), and it uses subgroup ballot and prefix sums once B6 exists.
