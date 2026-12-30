# Compiler Cache

**Status**: <span class="hg-status accepted">implemented</span> for C and C++ under clang-cl.
**Checked against**: engine `master` [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/commit/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), 2026-12-26, by reading [`cmake/CompileOptions.cmake`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/cmake/CompileOptions.cmake#L217-L280). Nothing was built for this page; the measurements come from the linked PRs.

The build runs the compiler through [sccache](https://github.com/mozilla/sccache). An object that was compiled before, in this checkout or in another worktree, is restored instead of compiled again. This includes C++ named modules: the module file (BMI, `.pcm`) is cached together with the object.

!!! warning "Needs a patched sccache"
    A stock sccache breaks the build of large module targets on Windows with `os error 206`. The patch is not in a release (latest checked: 0.23.0) and is not published yet. See [The patch](#the-patch).

## Set it up

| You have | Configure with |
|---|---|
| The patched sccache on `PATH` | Nothing. `HELIOGRIM_USE_COMPILER_CACHE` is `ON` by default. |
| The patched sccache elsewhere | `-DSCCACHE_PROGRAM=<path to sccache.exe>` |
| Only a stock sccache | `-DHELIOGRIM_USE_COMPILER_CACHE=OFF` |
| No sccache | Nothing. Configuring prints a warning and builds without a cache. |

- CMake stores `SCCACHE_PROGRAM` in the build directory. A directory that was configured with a stock sccache keeps using it until you set the variable again.
- sccache runs as a server. After changing the binary, stop the old server with `sccache --stop-server`.
- `sccache --show-stats` shows hits and misses.

## What is cached

| Compiler | C | C++ |
|---|---|---|
| clang-cl | yes | yes, modules included |
| MSVC `cl` | yes | no: sccache passes its module compiles through uncached |
| clang with the GNU driver | yes | no: not verified |

Linking is never cached.

## What the CMake setup does, and why

| Setting | Reason |
|---|---|
| Debug info is embedded in the object (`/Z7`) | sccache cannot cache objects that share one PDB. |
| `SCCACHE_BASEDIRS` is the checkout root, set per compile | The root is left out of the hash, so worktrees share entries. It is set per compile because all worktrees share one server. |
| `SCCACHE_DIRECT=false` | Direct mode returned a stale object when a new header shadowed an included one. The preprocessor therefore runs on every compile, also on a hit. |
| `-ffile-prefix-map` and `/pdbsourcepath` | `__FILE__` and debug info must not name the worktree that built the object. The linker puts the current root back into the PDB. |
| `-fms-compatibility-version`, read from clang-cl when configuring | clang-cl writes the installed MSVC version into every BMI, but sccache does not hash it. Without the pin, a toolset update serves BMIs that the compiler rejects. |
| `-fmodules-embed-all-files` | A BMI refers to its sources by absolute path. Without embedding them, a BMI cached from a deleted worktree fails with "cannot open file". |

### Targets that contain a checkout path

The shared cache ignores the checkout root. A target that compiles an absolute path into its objects, for example a fixture directory passed as a definition, would get an object that points into another worktree. Such a target must opt out of sharing:

```cmake
cache_per_checkout(${__target})
```

The snippet is from [`Heliogrim.Fuzz/CMakeLists.txt`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Heliogrim.Fuzz/CMakeLists.txt). `Heliogrim.Test`, `Engine.Accel.Compile.Test` and `Engine.Graphics.Gpu.Test` use it too. No test catches a missing call.

## The patch

CMake passes the module map of a source file to the compiler as a response file (`@*.modmap`). sccache expands it to read the arguments, then starts the compiler with everything on one command line. Windows allows 32,767 characters. 165 of 2,006 module compiles need more, the longest 60,900 ([#508](https://github.com/Heliogrim/Heliogrim-Engine/pull/508)).

The patch is one commit on top of sccache 0.23.0, "msvc: spawn a long command line through a response file". If the line is too long, sccache writes the arguments to a temporary response file and passes that instead. The file is UTF-16 with a byte order mark, because `cl` and clang-cl read a file without one in different encodings. It applies to the preprocessor and the compiler.

To drop the patch, wait for an sccache release that does this, then remove the `shortcut:` comment in `CompileOptions.cmake`.

## Measured

| Case | Without hits | With hits | Source |
|---|---|---|---|
| Full Debug build with tests and editor, first against second worktree | 949 s | 440 s, 2,333 of 2,423 compiles hit | [#585](https://github.com/Heliogrim/Heliogrim-Engine/pull/585) |
| Switching to a branch and back, one test target | 85 s | 26 s, 90 of 90 | [#507](https://github.com/Heliogrim/Heliogrim-Engine/pull/507) |

The times are from the PRs. #585 states one run each, on a machine that was not reserved for it.

## Known problems

- **An object restored from the cache can lose its header dependencies**, so a later header change does not rebuild it ([#584](https://github.com/Heliogrim/Heliogrim-Engine/issues/584)). It shows as crashes from mixed class layouts. Repair: delete every object that `ninja -t deps` lists with `#deps 0`, then build with `SCCACHE_RECACHE=1`.
- **Module files whose path reaches 260 characters cannot be restored** ([#574](https://github.com/Heliogrim/Heliogrim-Engine/issues/574)). Use a shorter checkout path.
- Paths inside a BMI are not remapped, so a debugger can open another worktree's copy of inline module code.
- The compiler command line recorded in an object still names the worktree that built it.

## What changed

| Before | Now |
|---|---|
| C only; C++ was not cached | C and C++ under clang-cl ([#507](https://github.com/Heliogrim/Heliogrim-Engine/pull/507), 2026-12-20) |
| A stock sccache was enough | Needs the patched sccache ([#508](https://github.com/Heliogrim/Heliogrim-Engine/pull/508), 2026-12-24) |
| Every worktree compiled everything itself | Worktrees share entries ([#585](https://github.com/Heliogrim/Heliogrim-Engine/pull/585), 2026-12-25) |
| `cl` and clang-cl wrote to the same output directory | `amd64-windows-msvc` and `amd64-windows-clang` ([#560](https://github.com/Heliogrim/Heliogrim-Engine/pull/560), 2026-12-24) |

ccache is not an alternative: 4.14.4 does not support C++20 named modules and rejects clang-cl's `/clang:` options ([#508](https://github.com/Heliogrim/Heliogrim-Engine/pull/508)).
