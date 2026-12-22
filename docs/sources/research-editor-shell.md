# Editor Shell Prior Art

Research of 2026-11-24 for the [shell model](../topics/vector-ui-uikit/uikit-design.md#shell-model-w435-2026-11-24) (W43.5). Every claim is search-summary only (`[S]`): no page or source was opened in full. Decisions citing it rest on owner rulings, not on these claims.


Method: web searches only (no deep page fetches). Claims come from search-result summaries of the cited pages; nothing below was verified against source code. "Not found" = not found in this budget.

## Unreal Engine 5
1. Persistence: FTabManager builds a named FLayout; FLayoutSaveRestore::LoadFromConfig(GEditorLayoutIni, ...) then FGlobalTabmanager::RestoreFrom(layout, rootWindow). Save: FGlobalTabmanager::SaveAllVisualState -> FTabManager::SavePersistentLayout -> FLayoutSaveRestore::SaveToConfig; per-tab custom visual state also saved. UE 5.5 saves EditorLayout as Json plus ini. Layout names carry a version suffix (e.g. "..._Layout_v1") so a bump invalidates old saved layouts (convention). Per-user, in EditorLayout config (project Saved/Config or user dir; not pinned down).
   - https://forums.unrealengine.com/t/slate-tabs/98744
   - https://hyaniner.com/en/blog/config-ini-of-ue-5.5-20250218/
   - https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Slate/FGlobalTabmanager?lang=en-US
   - https://ikrima.dev/ue4guide/wip/unfinished/savingloading-layout-to-config/
2. Monitor change: no official fallback rule found. Forum: popups open off-screen with mixed-resolution multi-monitor; workarounds are OS Move command, Shift+Win+Arrow, temporarily changing resolution. https://forums.unrealengine.com/t/editor-popup-windows-appear-off-screen-when-using-different-resolution-screens/401997
3. Asset editor placement: Editor Preferences > General > Appearance > "Asset Editor Open Location" (Default / New Window / Main Window / Last Docked Window or Main Window). Not per asset type. https://forums.unrealengine.com/t/is-there-a-way-to-make-editors-open-in-a-new-tab-in-the-same-window/345051?page=2 (forum, not official docs). Asset editors have their own tab manager + layout: FAssetEditorToolkit::RestoreFromLayout (loads user-modified layout if present). https://dev.epicgames.com/documentation/unreal-engine/API/Editor/UnrealEd/FAssetEditorToolkit/RestoreFromLayout?lang=en-US ; workflow-centric apps restore a layout per "mode" via ActivateMode (same forum thread as above for code).
4. Named layouts: Window > Load Layout > Default Editor Layout etc.; users report reset failing in 5.2; old "Reset Layout" needed restart. https://forums.unrealengine.com/t/resetting-the-layout/276165 ; https://forums.unrealengine.com/t/unreal-editor-resets-layout/425540
5. Docking: tree (FTabManager::FArea/FSplitter/FStack), tabs can be torn into new windows. (Known from API; page: https://dq8iqaixvew1d.cloudfront.net/en-US/API/Runtime/Slate/Framework/Docking/FTabManager/index.html)
6. Modality: not researched.
7. Notifications: FSlateNotificationManager::AddNotification(FNotificationInfo); fields ExpireDuration, FadeIn/OutDuration, bFireAndForget, SetCompletionState (pending -> success/fail), hyperlink, throbber. Appears as a separate window fading in at bottom right (blog claim). History/Output Log link: not found. https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Slate/FNotificationInfo?lang=en-US ; https://notes.hzfishy.fr/Unreal-Engine/Editor-Only/Editor-Customization/Custom-editor-notifications
8. Focus/keyboard: not researched.

## Unity
1. Persistence: layouts as files; user layouts in %APPDATA%\Unity\Editor-5.x\Preferences\Layouts (per user); current layout in <Project>/Library/CurrentLayout-default.dwlt (per project, restored on open). Layout menu: Save Layout, Save to file, Load from file, Delete, Reset all Layouts. https://docs.unity3d.com/Manual/CustomizingYourWorkspace.html ; https://medium.com/@jeffsdevinfo/more-productive-editor-layout-in-unity-314aba7469e5 (paths, third party)
2. Monitor change: not found. Corrupt layout -> "Failed to load window layout" error, fix by resetting. https://vrcreators.net/docs/unity3d/unity-error-failed-to-load-window-layout
3. Asset-type placement: not found (Unity opens most inspectors/windows by EditorWindow type; each window class re-opens where last docked via layout, not per asset type).
4. Named layouts: built-ins Default, 2 by 3, 4 Split, Tall, Wide; scope = whole editor incl. floating windows. Manual above; https://learn.unity.com/tutorial/exploring-the-editor-layout-2019-3
5. Docking: tabs droppable into tab areas or dock zones; floating windows hold their own arrangements, no toolbar. https://docs.unity3d.com/560/Documentation/Manual/CustomizingYourWorkspace.html
6. Modality: EditorWindow.ShowModalUtility = floating modal, blocks editor, never hidden by Editor, cannot dock, always in front, hidden when user switches to another app. https://docs.unity3d.com/ScriptReference/EditorWindow.ShowModalUtility.html
7. Notifications: EditorWindow.ShowNotification(content, fadeoutWait) per window, RemoveNotification. No history. https://docs.unity.com/en-us/engine/7000.0/script-reference/unityeditor/editorwindow/shownotification
8. not researched.

## Godot 4
1. Persistence: editor_layouts.cfg in editor config dir (%APPDATA%\Godot), per user not per project; stores dock positions, floating docks (dock_floating key: position/size). Named layouts saved/loaded in Editor > Editor Layouts. https://docs.godotengine.org/en/latest/tutorials/editor/customizing_editor.html ; https://godotlab.org/en/tutorials/customizing-the-interface
2. Monitor: startup clamps window rect to usable screen area, but leaving fullscreen restores remembered rect without checking (offscreen bug #104493, 4.4). Make Floating in single-window mode could place docks unreachable (#44439). https://github.com/godotengine/godot/issues/104493 ; https://github.com/godotengine/godot/issues/44439
3. Not per asset type; scripts/scenes open as tabs in main screen. not found otherwise.
4. Layouts: named, user-saved; "Default" name overrides built-in; delete Default to restore. Loading layout changes floating docks too. Single Window Mode forces all into main window. Bugs: floating hidden docks load empty (#80748); `restore_windows_on_load` conflated startup restore with layout load (PR #99904); godot3/4 share file, versioning not handled (#95555). https://github.com/godotengine/godot/pull/99904 ; https://github.com/godotengine/godot/issues/80748 ; https://github.com/godotengine/godot/issues/95555
5. Docking: slots (left/right/bottom) with tab containers + split offsets; 4.6 moves bottom panel into dock system, most docks can float, EditorDock class; close floating window = redock. https://www.gdquest.com/library/godot_4_6_workflow_changes/ ; https://docs.godotengine.org/en/stable/classes/class_editordock.html
6-8: not researched.

## Blender
1. Persistence: workspaces (each with screen layout) saved in the .blend; "Load UI" option on open; startup file (File > Defaults > Save Startup File) holds default workspaces; Load Factory Settings resets. Multiple main windows: developer says multi-window positions are now saved (#69819). https://docs.blender.org/manual/en/latest/interface/window_system/topbar.html ; https://docs.blender.org/manual/en/2.80/interface/window_system/workspaces.html ; https://projects.blender.org/blender/blender/issues/69819
2. Monitor: not found.
3. Preferences > Interface > Temporary Editors: Render In / File Browser / Preferences each = Keep UI / Maximize Area / Image Editor / New Window (choice per editor kind, global setting, not remembered position). https://docs.blender.org/manual/en/latest/editors/preferences/interface.html
4. Workspaces: tabs in topbar, Ctrl+PgUp/PgDn cycle, rename/duplicate/delete/reorder; each main window can have its own workspace; scope = layout + mode per workspace; object mode is shared across windows. https://forum.blender.org/t/multi-monitor-multi-window-papercuts/10721 ; https://salivity.github.io/blender/article/how-to-open-multiple-main-windows-in-blender
5. Docking: areas = non-overlapping rectangles split/joined by drag, no tabs-in-area (editor type switch), Shift-drag / "Duplicate Area into New Window" gives floating window; "New Window" = single editor, "New Main Window" = full layout. Windows are parented so stay on top of parent on Windows. Same forum thread.
6-8: not researched.

## Houdini
1. Persistence: desktops = pane layout + shelf setup + radial menu, files like userDir/houdiniVersion/desktop/*.desk; per user. Floating panels open at save time are attached to the desktop and shown/hidden with it. https://www.sidefx.com/docs/houdini/basics/panes.html ; https://www.sidefx.com/docs/houdini/hom/hou/FloatingPanel.html ; https://learncreategame.com/techart/houdini-technical-desktop/
2. Monitor: not found.
3. Not per node type; pane tabs are user-placed; new floating panel contains network editor.
4. Desktops: switch via list at top; Save current / Save as / Save All / manager (rename, delete); "New Desktop" resets to single viewport; default "Build". Scope = whole window set incl. floating panels. Docs above.
5. Docking: panes (splits) containing tabs; drag tabs between panels and main window; tab -> floating window; "Keep Floating Windows on Top" toggle. Docs above.
6-8: not researched.

## Substance 3D Painter / Designer
1. Painter: Window > Save UI (per mode, since 8.2 per community answer), Reset UI, Hide UI. Designer: Windows > Reset layout, docks undock to floating windows (incl. other display) and Redock button. https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/interface/main-menu/window-menu ; https://helpx.adobe.com/substance-3d-designer/interface/customizing-your-workspace.html ; https://community.adobe.com/t5/substance-3d-painter-discussions/feature-request-saving-ui-layouts-or-remembering-latest-ui-layout/m-p/13709762
   Painter multi-monitor: only 2D/3D view undockable to second monitor since 7.4 (forum, users ask for general secondary window). https://community.adobe.com/t5/substance-3d-painter-discussions/substance-painter-layout-interface-dual-monitor/td-p/12595125
2-3, 6-8: not found.

## JetBrains
1. View modes per tool window: Dock Pinned, Dock Unpinned, Undock, Float, Window (separate OS window, can move to another monitor). "Remember size for each tool window" setting. Layouts: save current positions/sizes as named layout; Window > Layouts > Default (Shift+F12). Per-user (IDE config), not per project in docs found. https://www.jetbrains.com/help/idea/viewing-modes.html ; https://www.jetbrains.com/help/idea/manipulating-the-tool-windows.html
   Per-tool-window side/split/view-mode stored per window (plugin README listing the fields): https://github.com/dg583/digoso.JbWindowManager
2. Monitor: not found. Islands UI: not found.
3. Editors are tabs in editor area; "Open in new window" splits; not per file type: not found.
4. Layouts: named, saved from current state; default restore.
5. Tool window bars at edges (collapsed strips), side/bottom anchors; docs above.
6. Modality: not researched in detail.
7. Notifications: balloons bottom-right per event group (Balloon / Sticky / No popup / Tool window balloon); history in Notifications tool window (replaced Event Log), cleared on user request or project reopen. Background tasks progress in status bar: not found. https://www.jetbrains.com/help/clion/notifications.html ; https://plugins.jetbrains.com/docs/intellij/notification-balloons.html

## Dear ImGui docking branch
1. imgui.ini: dock tree + window->node mapping; viewport positions absolute desktop coordinates (multi-viewport; primary monitor origin). DockBuilder default only applied if node missing, i.e. ini wins. https://github.com/ocornut/imgui/wiki/Docking ; https://github.com/ocornut/imgui/wiki/Multi-Viewports ; https://github.com/ocornut/imgui/issues/7949
2. Monitor: no built-in clamp found; #8385 crash when saved ViewportPos is outside monitors; #8484 positions not restored across monitors; #9630 stuck window with DPI relayout. https://github.com/ocornut/imgui/issues/8385 ; https://github.com/ocornut/imgui/issues/8484 ; https://github.com/ocornut/imgui/issues/9630
4. Reset: rebuild via DockBuilderRemoveNode + flag. https://github.com/ocornut/imgui/issues/4899
5. Drop-target overlays exist; unfocused floating viewports can obscure drop targets (#8528). https://github.com/ocornut/imgui/issues/8528

Visual Studio: not researched.
