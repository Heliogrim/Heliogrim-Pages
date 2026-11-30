# Uikit: Review of the Editor Widget Work

**Status**: <span class="hg-status exploration">exploration</span> done 2026-11-20. Output of [W43.0](../plan/work/vector-ui-uikit.md). Read against `feat/wip` `d1bd944e` and the local editor bench changes tracked as [#209](https://github.com/Heliogrim/Heliogrim-Engine/issues/209). Every recommendation below is a proposal from the review, not an owner decision.

## What changed since the chunk was written

The chunk (2026-11-08) named uncommitted `Editor.UI/Widget/Input/*` and `MainEditorView` files. By 2026-11-20:

- `Editor.UI/Widget/Input/*` and `Editor.UI/Widget/InputBindingProvider.*` are **committed** on `feat/wip`.
- `MainEditorView` and the `SaveUniverse` action no longer exist, neither committed nor in the working tree.
- The only uncommitted editor work is three files on `fix/editor-init-default-ui` (#209): `Editor.UI.Init/EditorInit.cpp`, `Editor.UI/Widget/Viewport/EditorSceneViewport.cpp`, `Editor.Assets.Default/Fonts/Default.hpp`.

So this review covers the committed input widgets plus those three files.

## Findings

- **The input widgets are uikit components in all but location.** `InputText`, `InputFloat`, `InputIntegral`, `InputToggle`, `InputSelect` and `InputVec` derive from `engine::reflow::Input<T>` and `uikit::Atom<…>`. They are built only from uikit atoms (`Text`, `Stack`, `Paint`, `Button`).
- **Their "editor" dependencies are reflow types in an editor folder.** `Editor.UI/Attributes/InputDataAttributes.hpp` declares `hg::engine::reflow::attr::InputData`. `Editor.UI/Event/InputChangeEvent.hpp` declares `hg::engine::reflow::InputChangeEvent`. Both are already in the reflow namespace. The only true editor coupling is `EditorUiEventNames` (three string constants) and an unused `#include <Editor.UI.Main/EditorUI.hpp>` in `InputSelect.cpp`.
- **Marking is still by hand.** Each input file calls `markAsPending(true, true)` several times (8 to 9 hits per file). This is the `shortcut:` that [uikit design](uikit-design.md) migration step 2 removes with bindings.
- **`InputAsset` is editor-specific.** It reaches into `IAssetRegistry`, `ResourceManager`, `LoaderManager` and `AssetBrowserHelper`. Its test is `GTEST_SKIP` ("unsupported stub").
- **`InputBindingProvider` is shortcut routing, not a widget.** It resolves `InputBindingList` from `Editor.UI.Service` and calls `Editor.Action/ActionManager` on key down. It overlaps with input contexts ([W39.1](../plan/work/input.md)) and the action registry (uikit design step 2).
- **Tests:** `Editor.UI.Test/InputTest.cpp` holds 9 empty-layout tests for the input widgets (one skipped).
- **`EditorInit.cpp` (uncommitted)** carries the missing `initDefaultUi`: theme on the window, `InputBindingProvider` at the root, a vertical layout holding the scene editor view. It also carries a context-menu prototype (`renderContextMenu`, `initContextMenu`, never called) and a `header` layout that is built and never attached, plus includes that only the prototype needs.
- **`EditorSceneViewport.cpp` (uncommitted)**: key `n` spawns 15 test actors along the axes. **`Fonts/Default.hpp`**: the default font GUID points at a different asset, probably one that only exists in the local asset database.

## Recommendation per file

| File(s) | Recommendation | Lands in |
|---|---|---|
| `InputText`, `InputFloat`, `InputIntegral`, `InputToggle`, `InputSelect`, `InputVec` | **Move to `Engine.Reflow.Uikit`** (molecules, namespace `engine::reflow::uikit`). Drop the unused `EditorUI.hpp` include. Keep the hand marks until step 2 bindings exist. Components draw only through atoms, so the canvas (W42.2) can swap drawing underneath without touching them. | W43.2 inputs (#27 to #36) |
| `Editor.UI/Attributes/InputDataAttributes.hpp`, `Editor.UI/Event/{InputChangeEvent,SelectMenuEvent}.*` | **Move to `Engine.Reflow`** next to the other attributes and events; the namespace already matches. | W43.2, same change as above |
| `EditorUiEventNames.hpp` | Split: `InputChangeEvent` and `SelectMenuEvent` names move with the inputs into reflow; `ContextMenuEvent` stays editor. | W43.2 |
| `Editor.UI.Test/InputTest.cpp` | Move the eight input cases to `Engine.Reflow.Test` (or a new uikit test target); the `InputAsset` case stays. | W43.2 |
| `InputAsset` | **Stays editor.** Recompose it from the moved uikit inputs once they land; its registry and loader access belong to an editor asset service. | Later, with the asset browser (W46) |
| `InputBindingProvider` | **Stays editor for now.** Replace it with an input context plus the action registry rather than moving it. | W39.1 and uikit design step 2 |
| `EditorInit.cpp`: `initDefaultUi` | **Commit a minimal version** for #209 (theme, binding provider, scene editor view). Drop the dead `header` layout and the prototype-only includes. | #209 |
| `EditorInit.cpp`: context-menu prototype | **Do not commit to `master`.** Keep it as a reference for the menu molecule (context menu v4 in the [editor UI exploration](editor-ui-exploration.md)); it already composes `Card`, `Button`, `Paint` and `Text`, which is the right shape. | W43.3 menus |
| `EditorSceneViewport.cpp`: `n` spawns 15 actors | Bench tool, not uikit. Keep it local, or later expose it as an editor action ("spawn test grid") once actions v2 exists. | Local, later W45 |
| `Fonts/Default.hpp`: font GUID | Asset data, not uikit. Commit only if the new font asset is in the shared editor assets; otherwise keep it local. | #209, owner check |

## Consequences for other chunks

- **W43.2 inputs** becomes mainly a move: about 1,900 lines of widget code change bundles, plus two headers and one test file. It is not a rewrite. The step 2 bindings stay the larger part.
- **W43.1** already happened (accepted 2026-11-16). This review agrees with its migration order and gives no reason to reopen it.
- **#209** should carry only the minimal `initDefaultUi`. The other bench tweaks are an owner call.
