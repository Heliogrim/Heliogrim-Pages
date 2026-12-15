# Canvas: Primitive Set and Tiled Compute Rasteriser

**Status**: <span class="hg-status exploration">exploration</span> 2026-12-09. Input to [W42.1](work.md) (primitive check, ruling Q42.2) and [W42.4](work.md) (tiled compute backend, owner input 2026-12-08). Everything below is a proposal, except the four rulings of section 6 (owner, 2026-12-09).

**Method**: a script scanned the 28 latest accepted editor mockups (`assets/editor-ui/*.html`, the newest version of each screen) and `editor-kit.css`. It counted SVG elements, path commands, dashes, caps and joins, and CSS shapes and effects. Counts are static markup occurrences, not runtime volumes. The compute part condenses a web research pass. Section 7 lists the sources. A claim marked *(unverified)* rests on knowledge or a search summary only.

## 1. Primitives the accepted screens need

| Primitive | Needs | Where (examples) | Markup count | Issue |
|---|---|---|---|---|
| Rounded box | uniform radius 2 to 8 px; per-corner radii (tab and segment joins); elliptic corners (rare, pills); inset border | every screen | ~650 SVG `rect rx`, ~220 kit radius rules, ~16 per-corner or elliptic | [#13](https://github.com/Heliogrim/Heliogrim-Engine/issues/13) |
| Rect cells in bulk | axis-aligned, small radius, opacity | profiler bars, GPU ISA cells, texture histogram and texel grid | ~600, real profiler 10k+ | [#13](https://github.com/Heliogrim/Heliogrim-Engine/issues/13) |
| Circle, ellipse | fill, radial gradient | graph ports, bone joints, gizmo handles, particles | ~600 circles, ~20 ellipses | [#12](https://github.com/Heliogrim/Heliogrim-Engine/issues/12) |
| Ring, arc segment | stroke width, butt or round cap, start angle, dash | progress and toast rings, IK target rings, pie slices | ~15 rings, ~110 `A` path arcs | [#14](https://github.com/Heliogrim/Heliogrim-Engine/issues/14) |
| Line segment | width 1 to 2.5, butt or round cap, dash | separators, ruler ticks, tree guides, profiler steps | hundreds; profiler ~1700 H/V commands | [#15](https://github.com/Heliogrim/Heliogrim-Engine/issues/15) |
| Polyline | round join, dash | gizmo wireframes, waveforms (100 to 400 points), bounds hulls | ~520 `L` in viewport tools | [#15](https://github.com/Heliogrim/Heliogrim-Engine/issues/15) |
| Point (round dot) | radius, colour | scatter plots (dsp `M x y h0` dots) | ~60 per scatter | [#12](https://github.com/Heliogrim/Heliogrim-Engine/issues/12) |
| Quadratic Bézier stroke | width, round cap | graph wires: orthogonal routes with rounded corners (`L Q L`, owner default) | ~200 segments; 1k to 3k per real graph | [#16](https://github.com/Heliogrim/Heliogrim-Engine/issues/16) |
| Cubic Bézier stroke | width, dash, round cap | curve editor and tangents, rig limbs, curved wires (per-user setting) | ~800 segments | [#16](https://github.com/Heliogrim/Heliogrim-Engine/issues/16) |
| Open curve with filled area | stroke plus gradient or alpha fill below, clipped to the plot | EQ response, spectrum, envelopes, particle curves | ~40 plots | [#17](https://github.com/Heliogrim/Heliogrim-Engine/issues/17) |
| Triangle, convex polygon | fill | carets, play button, exec pin (pentagon) | ~4 kinds, many uses | [#11](https://github.com/Heliogrim/Heliogrim-Engine/issues/11) (gap) |
| Closed filled path | non-zero and even-odd fill | warning triangle with "!" hole, custom icons not in the atlas | ~900 closed subpaths (mostly icons) | [#11](https://github.com/Heliogrim/Heliogrim-Engine/issues/11) (gap) |
| Glyph run | 10 to 12 px, tabular numerals | everywhere; plot axes and track names | ~700 SVG texts plus all HTML text | [#41](https://github.com/Heliogrim/Heliogrim-Engine/issues/41) |
| Icon | 14 to 16 px, tinted by current colour, knocked-out variants | everywhere | ~2000 `<use>` | [#26](https://github.com/Heliogrim/Heliogrim-Engine/issues/26) |
| Image | sampled, clipped to a rounded box | thumbnails, previews, viewports, texture canvas | ~220 | [#26](https://github.com/Heliogrim/Heliogrim-Engine/issues/26) (data source) |

**Composition seen**:

- **Subtract** is the only boolean operation in use. Status and warning icons knock a glyph out of a filled shape, through an SVG `<mask>` (48 in the kit preview) or an even-odd fill.
- **Intersect** appears only as clipping. Rounded-rect clips (`overflow: hidden` with a radius) are everywhere. Axis-aligned `inset()` clips appear 6 times.
- **Union and smooth union** are not seen. The owner asked for combining, and union costs the same group mechanism as subtract (section 4.5), so it stays in the set. Smooth union is one extra operator on that mechanism.

**Paint and effects seen**: solid fills; linear gradients (~120); radial gradients (~65); conic gradients (~10, mostly the checker); patterns (checkerboard behind alpha, 45° hatch, grid lines, repeating gradients ~25); dashes (~160: `2 2`, `4 3`, `4 4`); outer shadow (~160, popups up to 36 px blur, spread-only focus rings); inset shadow (~80, mostly the 2 px accent bar); outline (~40); glow (1); `blur()` (4, stale content); backdrop blur (2, modal scrim); opacity groups (~400); 2D rotate and scale (~50, no skew). No blend modes.

**Not SDF work**: viewport images, thumbnails and previews, the edited texture, and material swatches are image quads. Text and icons go through atlases (MSDF or hinted bitmap). The static rig figures (facial, retarget) are dense cubic drawings. Caching them as a texture is an option *(inferred)*.

## 2. Issue mapping

| Issue | Today | Gets from this survey |
|---|---|---|
| [#11](https://github.com/Heliogrim/Heliogrim-Engine/issues/11) | umbrella: SDF shapes, composition | Composition (subtract, union, intersect via groups), clip stack, opacity layers, triangles and polygons, closed paths with even-odd, paint and effects. These are gaps without their own issue. |
| [#12](https://github.com/Heliogrim/Heliogrim-Engine/issues/12) | circle | plus ellipse and round point |
| [#13](https://github.com/Heliogrim/Heliogrim-Engine/issues/13) | rounded box | plus per-corner and elliptic radii, inset border, analytic shadow, bulk-rect fast path |
| [#14](https://github.com/Heliogrim/Heliogrim-Engine/issues/14) | arc | plus ring track, caps, dash |
| [#15](https://github.com/Heliogrim/Heliogrim-Engine/issues/15) | line | plus caps, polyline with round join, dashes |
| [#16](https://github.com/Heliogrim/Heliogrim-Engine/issues/16) | curve | quadratic exact (wires), cubic, dashes |
| [#17](https://github.com/Heliogrim/Heliogrim-Engine/issues/17) | open curve | filled area under the curve, plot clip |
| [#26](https://github.com/Heliogrim/Heliogrim-Engine/issues/26) | icon atlas | ~2000 icon uses, tint, knocked-out variants |
| [#41](https://github.com/Heliogrim/Heliogrim-Engine/issues/41) | text shaping | tabular numerals, plot labels |
| [#122](https://github.com/Heliogrim/Heliogrim-Engine/issues/122) | canvas, both backends | the pipeline of section 4 |

Work chunks: [W42.6](work.md) primitives, [W42.7](work.md) composition, [W42.8](work.md) paint and effects, [W42.4](work.md) tiled backend.

## 3. Volume: what drives binning

- **Profiler**: tens of thousands of bars per frame *(inferred)*. Needs a bulk-rect path and merging at low zoom.
- **DSP and audio**: 8 or more plots of 1k to 4k segments each, about 10k to 30k segments per screen *(inferred)*. Polylines with joins are the volume driver.
- **Node graphs**: 1k to 3k wire segments per graph.
- **Viewport tools and rigs**: hundreds of strokes, dashed and with alpha. The cost is overdraw, not count.
- **Every other screen**: tens to about 200 shapes. The quad backend handles these.

## 4. Tiled compute rasteriser (recommended setup)

### 4.1 Shape

Sort-middle, like Vello and hardware tilers. The CPU encodes primitive records. Compute bins them into tiles, sorts each tile's list, builds a per-tile command list (PTCL), and one uber shader walks it. UI primitives are analytic SDF records, so there is no flatten or segment-sort stage for them. Only polylines and paths carry segment data. All of it is core Vulkan compute. Device-generated commands are not used.

### 4.2 Where wavefront divergence comes from, and where the sort goes

The owner's requirement is to pre-sort so that lanes of a wave run the same primitive code without masked lanes. The pipeline has two kinds of stage:

| Stage | Lane does | Divergence by shape kind | What the sort does |
|---|---|---|---|
| Bin (count, scatter) | one primitive, or one (primitive, tile) pair | **yes**: each kind has its own tile-coverage test | **Sort by kind here.** The encoder appends records into one stream per kind (a free counting sort on the CPU), so each wave bins one kind. |
| Fine (uber shader) | one pixel, or 2×2 pixels | **none**: the whole workgroup reads the same command, so the kind branch is uniform (a scalar branch on AMD) | Sort each tile's list by z (painter's order). The key is total (z, then primitive index), so frames are stable. |

Sorting the fine stage's per-tile list by kind would break painter's order wherever primitives overlap. It is allowed only inside a run of commands that commute (disjoint bounds, or opaque fills that do not overlap). There it shortens kind switches, an instruction-cache gain. It does not reduce divergence. It is an optional measured step, not part of v1. The remaining divergence inside one command is the anti-aliasing band against the interior, and lanes outside the command's bounds. Bin time removes most of it by classifying each tile per command: outside the command (dropped), fully inside (a `FILL_SOLID` with no SDF evaluation) or edge (full evaluation).

### 4.3 Buffers

- `PrimRecord`: 48 B (3 × `u32vec4`): kind, flags, clip id; bounds; 32 B of kind data (control points of longer shapes go into a `GeomPool`); paint id. 20k primitives come to 960 KB, ring-buffered per frame.
- `GeomPool` (points of polylines, curves and paths), `PaintTable` (colour, gradient stops up to 8, atlas rect, image index), `GroupTable` (operator, smoothing k, child range, bounds).
- `TileCount`, `TileOffset` (14,400 tiles at 1440p with 16×16 tiles), `TileEntries` (4 B each, pool of 1M with an overflow counter), PTCL (16 B commands), `TileHash` ×2, dirty tile list, indirect arguments, a persistent UI target image.

### 4.4 Dispatches

1. **bin_count** (64 lanes, one kind per wave by stream order): bounds clamped by the clip bounds, a per-kind coverage test, per-tile counters. A wave prefix sum spreads (primitive, tile) pairs evenly across lanes. One atomic per wave through ballot.
2. **scan**: one 256-lane workgroup over 14,400 tile counts.
3. **bin_scatter**: the same pair spreading, writes `TileEntries`.
4. **tile_sort + ptcl_build** (one workgroup per non-empty tile): load the list into LDS, run a bitonic sort by primitive index (index = z), then walk it in order. The walk classifies each entry (outside, solid or edge), culls entries below an opaque full-tile cover, drops clip pairs that do not touch the tile, merges adjacent solid fills, hashes the result and marks clean tiles. Over-long lists spill to global memory, needed from day one.
5. **fine**, the uber shader (16×16 tile; 8×8 lanes, 2×2 pixels each, to be measured against 16×16 lanes with 1 pixel each): a uniform loop over the PTCL with a uniform branch on the opcode, a premultiplied accumulator in registers, and a small register or LDS stack for groups, clips and layers. Ends in one `image_store`.
6. **composite** (optional): blend the UI target over the scene.

Dirty tiles: the fine stage runs over a compacted dirty list through `vkCmdDispatchIndirect`. That is core Vulkan, not device-generated commands (Q42.6).

### 4.5 Groups, clips, layers

- **Boolean group** = one unit at bin time, an expression at fine time. Bounds: union = union of the child bounds (plus k for smooth union), intersect = intersection, subtract A − B = bounds of A. The tile gets `GROUP_BEGIN(op)`, its children, then `GROUP_END`. Children return a signed distance. The group combines with `min`, `max`, `max(a, −b)` or smooth-min, and converts to coverage once, so anti-aliasing stays correct on the combined edge. Dashes apply to path primitives only, not to group outlines.
- **Clip** = `CLIP_BEGIN(shape)` and `CLIP_END`, a coverage multiplier stack. Tiles fully inside a clip get no clip commands. Tiles fully outside drop the children (Vello's approach).
- **Opacity layer** = `LAYER_BEGIN(alpha)` and `LAYER_END` on a blend stack. Depth is capped at 4. Deeper layers fold their opacity into the children.

### 4.6 Effects

- **Shadow of a rounded box**: the closed-form Gaussian approximation (Evan Wallace; Raph Levien's blurred rounded rects). No blur pass. Bounds grow by 3σ.
- **Glow or shadow of any other SDF**: `0.5 − 0.5·erf(d / (√2·σ))`. Exact for a straight edge, good for convex shapes.
- **Backdrop blur** needs the finished pixels behind the shape, which one fine pass cannot provide. The UI splits into layers at backdrop boundaries: render below, blur (dual Kawase), then render above while sampling the blur (Q42.5).

### 4.7 Cost estimate and what to measure

Rough guess, not a benchmark *(unverified)*: 1440p with 20k primitives costs 0.7 to 1.5 ms from scratch, and 0.2 to 0.5 ms with dirty-tile skipping on a static editor. Measure:

- per-dispatch timestamps for 5k, 20k and 100k primitives, with text-heavy, shadow-heavy and clip-heavy mixes;
- the distribution of tile list lengths and the replication factor, for 8×8 and 16×16 tiles;
- VGPR count and occupancy of the uber shader (its VGPR count is the maximum over all kinds);
- wave32 against wave64;
- active-lane ratio per opcode;
- sort variants;
- dirty-tile hit rate;
- anti-aliasing seams at tile borders.

### 4.8 What ASL needs (W11.5)

- **Draft needs none.** The [uber-shader draft](canvas-uber-shader-draft.md) compiles in today's language in principle: compute, `workgroup` memory, atomics, structs, storage blocks, `barrier()`. An `if` chain on the opcode replaces `switch`.
- **B1 `switch`**: a nicer opcode dispatch.
- **B6 subgroup operations**: ballot-aggregated atomics and pair spreading in binning, and the `subgroupAll` early-out in fine. Fine needs no subgroup op for correctness.
- **B10 `local_size` from a specialisation constant**: the tile size and the wave32 or wave64 choice, its named first consumer.

## 5. Licence and patent screen

| Source | Licence | Patent |
|---|---|---|
| Vello ideas (PTCL, clip culling, blend stack) | Apache-2.0 or MIT *(unverified)* | none known |
| Plain per-tile lists, counting sort, bitonic sort | generic | decades of prior art |
| Nehab and Hoppe 2008, Ganacim 2014 (cell winding offsets, shortcut trees) | papers | **not used**; would need a patent search first |
| Slug glyphs | MIT reference shaders, credit required | US 10,373,352 dedicated to the public domain on 2026-03-17 (author's blog, fetched 2026-12-09); continuations unchecked. Optional later. |
| msdfgen | MIT *(unverified)* | none known |
| Rounded-box shadow (Wallace, Levien) | permissive *(unverified)*; reimplement | none known |
| Inigo Quilez 2D distance functions | MIT snippets *(unverified)* | none |

## 6. Questions for the owner

**All four decided by the owner on 2026-12-09 as recommended** (see [work decisions](work.md#decisions-owner-2026-12-09)).

**Q42.3: Where the shape-kind sort goes**

- **What**: you asked to pre-sort by shape kind before rasterisation, so that waves run without masked lanes. In the fine stage the kind is already uniform, because the whole workgroup walks one command list. Sorting that list by kind would break painter's order.
- **Recommendation**: sort by kind before binning (per-kind encoder streams, so the binning waves are uniform). Sort per tile by z. Allow kind reordering inside commuting runs only, as a measured option.
- **Why**: this puts the sort exactly where a lane handles one primitive and divergence actually happens. The output stays correct.

**Q42.4: Curves in v1**

- **What**: how quadratic and cubic Béziers are evaluated.
- **Recommendation**: quadratic Béziers exact in the shader, since they are the graph wires and the most common curve. Cubic Béziers flattened on the CPU into polylines, with tolerance set by zoom.
- **Why**: the exact cubic distance needs an iterative root solve per pixel, and cubics appear only in curve editors and rigs.

**Q42.5: Backdrop blur in v1**

- **What**: whether v1 includes backdrop blur. Only the modal scrim uses it (2 places).
- **Recommendation**: v1 draws the scrim as a plain dim, and the layer split comes with W42.8's second step.
- **Why**: one effect would otherwise force a second fine dispatch and a blur pass.

**Q42.6: Dirty-tile skip through indirect dispatch**

- **What**: whether the fine stage may run over a compacted dirty-tile list through `vkCmdDispatchIndirect`.
- **Recommendation**: yes.
- **Why**: it is core Vulkan, not device-generated commands, so it does not touch ruling 18.

## 7. Sources

- Raph Levien, *Vello* talk 2023: <https://www.datocms-assets.com/98516/1707130683-levien_2023.pdf>. Clipping post: <https://raphlinus.github.io/rust/graphics/gpu/2022/02/24/piet-gpu-clipping.html>. Blend stack: <https://github.com/linebender/vello/pull/77>.
- Slug patent dedication: <https://terathon.com/blog/decade-slug.html>. Reference code: <https://github.com/EricLengyel/Slug>.
- Rounded-box shadow: <https://madebyevan.com/shaders/fast-rounded-rectangle-shadows/>, <https://raphlinus.github.io/graphics/2020/04/21/blurred-rounded-rects.html> (not fetched).
- 2D distance functions: <https://iquilezles.org/articles/distfunctions2d/> (not fetched).
- Molnar et al. 1994, sort-first, sort-middle and sort-last *(unverified)*.
