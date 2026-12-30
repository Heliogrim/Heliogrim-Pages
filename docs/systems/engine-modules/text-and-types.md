# Text and Type Conventions

**Status**: <span class="hg-status accepted">implemented</span>. Some call sites still use the old forms, see [limits](#limits-and-known-issues).
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, whole page checked by reading the code; nothing was built or run.
**Modules**: `Engine.Common` (`String.hpp`, `String/Utf8String.hpp`, `String/Text.hpp`), `Engine.Filesystem` (`Path`), `Engine.Reflect` (`Cast`, metaclass concepts).
**Related**: [engine modules](index.md), [actors and components](../actors/index.md) (the largest user of metaclasses). PRs [#435](https://github.com/Heliogrim/Heliogrim-Engine/pull/435) (UTF-8 types), [#508](https://github.com/Heliogrim/Heliogrim-Engine/pull/508) (RTTI off), [#561](https://github.com/Heliogrim/Heliogrim-Engine/pull/561) (`dynamic_cast` replaced).

Two rules hold in every bundle: text that must be UTF-8 says so in its type, and runtime type checks use the engine's own metaclasses.

## Text and paths

| Type | Means | Use for |
|---|---|---|
| `Utf8String`, `Utf8StringView` (`std::u8string`, `std::u8string_view`) | valid UTF-8 | text that is shown, stored or turned into a path |
| `Text`, `TextView` | aliases of the two above | the same; include `String/Text.hpp` |
| `String`, `StringView` (`std::string`, `std::string_view`) | bytes, encoding unknown | identifiers, raw file content, library calls |
| `Path` | a path in the platform's own form | every path inside the engine |

The compiler does not convert between bytes and UTF-8. You convert at the border, and every conversion that can fail returns `Opt`.

| From | To | Function |
|---|---|---|
| bytes | UTF-8 | `fromByteString`, `None` if invalid |
| windows-1252 bytes | UTF-8 | `fromCp1252`, never fails |
| UTF-8 | bytes | `toByteString` |
| `std::filesystem::path` | UTF-8 | `toUtf8`, `None` if the name is not valid Unicode |
| UTF-8 | `std::filesystem::path` | `pathFromUtf8`, `None` if invalid |
| UTF-8 | `Path` | `Path::fromUtf8`, `None` if invalid |
| `Path` | UTF-8 | `toUtf8`, `name`, `parentName`; `toUtf8Bytes` for a byte string |

On Windows, `toUtf8` writes `/` as separator. The functions are in [`Utf8String.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Common/String/Utf8String.hpp) and [`Path.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Filesystem/Path.hpp).

Bytes from outside become a path in two steps. From [`IrSpirvGate.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/IrSpirvGate.hpp#L207-L214):

```cpp
const auto nameText = hg::fromByteString(name_);
const auto namePath = nameText.has_value() ? hg::pathFromUtf8(*nameText) : hg::None;
if (not namePath.has_value()) {
	return hg::None;
}
```

Pitfalls:

- **Do not call `.string()` on a path.** On Windows it converts to the active code page, so a name like `日本.png` is damaged or throws. Use `toUtf8`.
- **`Path` takes no narrow string.** Its constructors reject anything convertible to `StringView` or `Utf8StringView`; use `Path::fromUtf8`, which can report bad input.
- To walk through text by code point, use `decodeUtf8`, `nextUtf8Boundary` and `prevUtf8Boundary`. Invalid input gives U+FFFD and advances one byte.

## Type checks and casts

The engine is compiled without RTTI ([`CompileOptions.cmake`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/cmake/CompileOptions.cmake#L302)): `dynamic_cast`, `std::dynamic_pointer_cast` and `typeid` on objects are not available. Use `hg::Cast`, which asks the object for its metaclass. From [`EditorUI.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Main/EditorUI.cpp#L164):

```cpp
return Cast<engine::assets::FontAsset>(asset->get());
```

- `Cast<T>` accepts `ptr`, `ptr<const>`, `nmpt` and `sptr`, and returns the same kind. An `sptr` result shares ownership with the source.
- A null source or an object of another type gives null. A cast to a base class is a plain `static_cast`.
- The third template parameter `Secure_ = false` skips the check. Use it only where the type is already proven.

The target needs its **own** metaclass: derive with `InheritMeta<T, Base>`. A class that only inherits its base's metaclass reports itself as the base, so a check for it can never succeed. `HasOwnMetaClass` rejects such a target at compile time ([`Concept.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflect/Inherit/Concept.ccm#L49-L51)). From [`Engine.Reflect.Test/test.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflect.Test/test.cpp#L89-L95):

```cpp
static_assert(CastableFromBase01<TestDerived01, ptr<TestBase01>>);
static_assert(not CastableFromBase01<TestDerived01NoOwnMeta, ptr<TestBase01>>);
static_assert(CastableFromBase01<TestDerived01NoOwnMeta, ptr<TestBase01>, false>);
```

For a hierarchy without metaclasses, add a virtual function that answers the question.

## Limits and known issues

- **UTF-8 is not finished** ([#423](https://github.com/Heliogrim/Heliogrim-Engine/issues/423)). `.string()` on a path is still used in `Engine.Cell.Package/CellIo.cpp`, `Engine.Logging/Logger.cpp` and `Tool.Trace.Main/Tool.Trace.Main.cpp`. Drag and drop carries its paths as `string` (`DragDropEvent.hpp`, `DragDropSender.hpp`).
- `ShellLayout.cpp`, `ShellLayoutFile.cpp`, `ObservabilityModule.cpp` and `ApplyFix.cpp` convert by hand instead of calling the functions above.
- `Utf8String` is a plain `std::u8string`. Nothing checks bytes that are cast into it; the guarantee holds only if the text came through the functions above or a `u8""` literal.

## Changing it

Tests: [`Engine.Common.Test/Utf8String.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Common.Test/Utf8String.cpp) (conversions, malformed input, code point steps), [`Engine.Filesystem.Test/PathUrl.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Filesystem.Test/PathUrl.cpp) (`Utf8RoundTrip`, `FromInvalidUtf8IsNone`), `Heliogrim.Test/LoadBoundaryTest.cpp` (loading files written in windows-1252), and `Cast.*` in `Engine.Reflect.Test/test.cpp`.
