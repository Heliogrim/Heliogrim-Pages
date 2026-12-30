# Module Map

<span class="hg-status summary">generated</span> from the CMake targets and the `#include` and `import` lines at commit `094d2f3bc 2026-12-26`. Do not edit by hand; run `python -I tools/gen_modules.py <engine checkout>`.

134 modules in 31 groups, plus 45 test targets. A group is the IDE folder a module is filed under in CMake. Pick a group to see its modules and what each one uses.

<div class="hg-modgrid">
<a class="hg-mod" href="#driver"><b>Driver</b><em>1</em><span><code>Driver.Vulkan</code> </span><small>uses Engine/Render, Engine/Utils, Engine/Graphics</small></a>
<a class="hg-mod" href="#editor"><b>Editor</b><em>16</em><span><code>Editor</code> <code>Action</code> <code>Assets.Actions</code> <code>Boot</code> <code>Core</code> <code>Graphics.Graphs</code> <i>+10 more</i></span><small>uses Engine/Utils, Engine/IO, Engine/UI</small></a>
<a class="hg-mod" href="#editorassets"><b>Editor/Assets</b><em>1</em><span><code>Assets.Default</code> </span><small>uses Engine/Assets, Engine/Core, Engine/Accel</small></a>
<a class="hg-mod" href="#editorevent"><b>Editor/Event</b><em>1</em><span><code>Graphics.Event</code> </span><small>uses Engine/Event</small></a>
<a class="hg-mod" href="#editorio"><b>Editor/IO</b><em>2</em><span><code>Graphics.IO</code> <code>Graphics.Loader</code> </span><small>uses Engine/IO, Engine/Utils, Engine/Core</small></a>
<a class="hg-mod" href="#editorimport"><b>Editor/Import</b><em>2</em><span><code>Import</code> <code>Import.Gltf</code> </span><small>uses Engine/IO, Engine/Utils, Engine/Crypto</small></a>
<a class="hg-mod" href="#engine"><b>Engine</b><em>3</em><span><code>Config</code> <code>Config.Providers</code> <code>Observability.Schedule</code> </span><small>uses Engine/Utils, Engine/Core</small></a>
<a class="hg-mod" href="#engineaccel"><b>Engine/Accel</b><em>1</em><span><code>Accel</code> </span><small>uses Engine/IO, Engine/Core</small></a>
<a class="hg-mod" href="#engineassets"><b>Engine/Assets</b><em>2</em><span><code>Assets</code> <code>Assets.Database</code> </span><small>uses Engine/IO, Engine/Core, Engine/Utils</small></a>
<a class="hg-mod" href="#engineaudio"><b>Engine/Audio</b><em>3</em><span><code>Audio</code> <code>Audio.Dsp</code> <code>Audio.Runtime</code> </span><small>uses Engine/Utils, Engine/Core, Engine/IO</small></a>
<a class="hg-mod" href="#enginecell"><b>Engine/Cell</b><em>2</em><span><code>Cell</code> <code>Cell.Package</code> </span><small>uses Engine/IO, Engine/Utils, Engine/Level</small></a>
<a class="hg-mod" href="#enginecore"><b>Engine/Core</b><em>2</em><span><code>Core</code> <code>Module</code> </span><small>uses Engine/Utils, Engine/Cell, Engine/Level</small></a>
<a class="hg-mod" href="#enginecrypto"><b>Engine/Crypto</b><em>1</em><span><code>Crypto</code> </span><small>uses Engine/Utils</small></a>
<a class="hg-mod" href="#engineevent"><b>Engine/Event</b><em>1</em><span><code>Event</code> </span><small>uses Engine/Schedule, Engine/Utils</small></a>
<a class="hg-mod" href="#enginegraphics"><b>Engine/Graphics</b><em>2</em><span><code>Graphics.Core</code> <code>Graphics.Types</code> </span><small>uses Engine/Render, Engine/IO, Engine/Scene</small></a>
<a class="hg-mod" href="#engineio"><b>Engine/IO</b><em>13</em><span><code>Accel.Loader</code> <code>Filesystem</code> <code>Graphics.IO</code> <code>Graphics.Loader</code> <code>Resource</code> <code>Resource.Archive</code> <i>+7 more</i></span><small>uses Engine/Utils, Engine/Render, Engine/Core</small></a>
<a class="hg-mod" href="#engineinput"><b>Engine/Input</b><em>1</em><span><code>Input</code> </span><small>uses Support, Platform, Engine/Schedule</small></a>
<a class="hg-mod" href="#enginelevel"><b>Engine/Level</b><em>1</em><span><code>Level</code> </span><small>uses Engine/IO, Engine/Utils, Engine/Scene</small></a>
<a class="hg-mod" href="#enginenetwork"><b>Engine/Network</b><em>1</em><span><code>Network</code> </span><small>uses Engine/Core</small></a>
<a class="hg-mod" href="#enginephysics"><b>Engine/Physics</b><em>6</em><span><code>Physics</code> <code>Physics.Components</code> <code>Physics.Jolt</code> <code>Physics.Scene</code> <code>Physics.Scene.Model</code> <code>Physics.Schedule</code> </span><small>uses Engine/Utils, Engine/Schedule, Engine/Core</small></a>
<a class="hg-mod" href="#enginerender"><b>Engine/Render</b><em>17</em><span><code>Graphics</code> <code>Graphics.Components</code> <code>Graphics.Geometry</code> <code>Graphics.Glow</code> <code>Graphics.Material</code> <code>Graphics.Render</code> <i>+11 more</i></span><small>uses Engine/Utils, Engine/IO, Engine/Graphics</small></a>
<a class="hg-mod" href="#enginescene"><b>Engine/Scene</b><em>1</em><span><code>Scene</code> </span><small>uses Engine/Utils</small></a>
<a class="hg-mod" href="#engineschedule"><b>Engine/Schedule</b><em>1</em><span><code>Scheduler</code> </span><small>uses Engine/Utils, Engine/Core, Engine</small></a>
<a class="hg-mod" href="#enginestorage"><b>Engine/Storage</b><em>7</em><span><code>Storage</code> <code>Storage.Action</code> <code>Storage.Boot</code> <code>Storage.Package</code> <code>Storage.Package.Support</code> <code>Storage.Registry</code> <i>+1 more</i></span><small>uses Engine/Utils, Engine/IO, Engine/Crypto</small></a>
<a class="hg-mod" href="#engineui"><b>Engine/UI</b><em>4</em><span><code>Reflow</code> <code>Reflow.Components</code> <code>Reflow.Schedule</code> <code>Reflow.Uikit</code> </span><small>uses Engine/Utils, Engine/Render, Engine/IO</small></a>
<a class="hg-mod" href="#engineutils"><b>Engine/Utils</b><em>11</em><span><code>Asserts</code> <code>Diagnostics</code> <code>Logging</code> <code>Memory</code> <code>Memory.Gate</code> <code>Observability</code> <i>+5 more</i></span><small>uses Engine/Schedule</small></a>
<a class="hg-mod" href="#heliogrim"><b>Heliogrim</b><em>1</em><span><code>Actors</code> </span><small>uses Engine/Physics, Engine/Render</small></a>
<a class="hg-mod" href="#platform"><b>Platform</b><em>2</em><span><code>Env</code> <code>Platform</code> </span><small>uses Engine/Core, Engine/Event, Engine/Utils</small></a>
<a class="hg-mod" href="#no-ide-folder"><b>No IDE folder</b><em>25</em><span><code>ACS</code> <code>ACS.Schedule</code> <code>Accel.Command</code> <code>Accel.Compile</code> <code>Accel.Effect</code> <code>Accel.Lang</code> <i>+19 more</i></span><small>uses Engine/Utils, Engine/Core, Engine/IO</small></a>
<a class="hg-mod" href="#support"><b>Support</b><em>2</em><span><code>Input.Win32</code> <code>Platform.Win32</code> </span><small>uses Engine/Utils, Platform, Engine/Schedule</small></a>
<a class="hg-mod" href="#tools"><b>Tools</b><em>1</em><span><code>Trace</code> </span><small>no other group</small></a>
</div>

A drawn layering diagram is not generated: a graph of every link was unreadable (tried 2026-11-05). It needs a curated diagram by someone who knows the intended layers.

## Groups

### Driver

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginerender">Engine/Render</a> <a href="#enginegraphics">Engine/Graphics</a> <a href="#enginecore">Engine/Core</a></p>

| Module | Uses |
|--------|------|
| `Engine.Driver.Vulkan` | `Accel.Command`, `Accel.Pass`, `Accel.Pipeline`, `Asserts`, `Async`, `Core`, `Graphics`, `Graphics.Core`, `Graphics.Render.Command`, `Graphics.RenderGraph`, `Graphics.Types`, `Logging`, `Reflect`, `Scheduler`, `Module` |

### Editor

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#engineio">Engine/IO</a> <a href="#engineui">Engine/UI</a> <a href="#enginerender">Engine/Render</a> <a href="#engineassets">Engine/Assets</a> <a href="#enginestorage">Engine/Storage</a> <a href="#enginecore">Engine/Core</a> <a href="#engine">Engine</a> <a href="#engineschedule">Engine/Schedule</a> <a href="#editorassets">Editor/Assets</a> <a href="#enginegraphics">Engine/Graphics</a> <a href="#enginelevel">Engine/Level</a> <a href="#heliogrim">Heliogrim</a> <a href="#platform">Platform</a> <a href="#enginephysics">Engine/Physics</a> <a href="#engineevent">Engine/Event</a> <a href="#engineinput">Engine/Input</a> <a href="#enginescene">Engine/Scene</a> <a href="#editorio">Editor/IO</a> <a href="#engineaccel">Engine/Accel</a> <a href="#engineaudio">Engine/Audio</a> <a href="#enginenetwork">Engine/Network</a> <a href="#support">Support</a> <a href="#enginecell">Engine/Cell</a></p>

| Module | Uses |
|--------|------|
| `Editor` (app) | `Action`, `Assets.Actions`, `Assets.Default`, `Boot`, `Core`, `Graphics.Event`, `Graphics.Graphs`, `Graphics.IO`, `Graphics.Loader`, `Scene`, `Scene.Actions`, `UI`, `UI.Init`, `UI.Main`, `UI.Panel`, `UI.Rx`, `UI.Service`, `UI.Theme`, `UI.View`, `Core`, `Diagnostics`, `Event`, `Graphics.Render.Passes`, `Graphics.RenderGraph`, `Graphics.RenderGraph.Device`, `Graphics.RenderGraph.Renderer`, `Logging`, `Observability.Schedule`, `Heliogrim` |
| `Editor.Action` | `ACS`, `Asserts`, `Assets`, `Assets.System`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Graphics`, `Logging`, `Pedantic.Resource`, `Reflect`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage`, `Storage.Action`, `Storage.Registry`, `Storage.System`, `Heliogrim` |
| `Editor.Assets.Actions` | `Action`, `Asserts`, `Assets`, `Async`, `Config`, `Core`, `Logging`, `Platform`, `Storage.Registry`, `Heliogrim` |
| `Editor.Boot` | `Action`, `Assets.Actions`, `Assets.Default`, `Core`, `Graphics.Event`, `Graphics.Graphs`, `Graphics.IO`, `Graphics.Loader`, `Scene`, `Scene.Actions`, `UI`, `UI.Init`, `UI.Main`, `UI.Panel`, `UI.Rx`, `UI.Service`, `UI.Theme`, `UI.View`, `ACS`, `Accel`, `Assets`, `Assets.Database`, `Assets.System`, `Assets.Type`, `Async`, `Config`, `Config.Providers`, `Core`, `Diagnostics`, `Filesystem`, `Graphics.Components`, `Graphics.Core`, `Graphics.Render.Passes`, `Graphics.RenderGraph.Renderer`, `IO.Dispatcher`, `Level`, `Logging`, `Reflect`, `Reflow`, `Resource`, `Resource.Archive`, `Resource.Package`, `Scheduler`, `Serialization`, `Serialization.Structures`, `Storage`, `Storage.Action`, `Storage.Package`, `Storage.Registry`, `Storage.System`, `Heliogrim`, `Actors` |
| `Editor.Core` | `Boot`, `Boot.Module`, `ACS`, `ACS.Schedule`, `Assets`, `Async`, `Audio`, `Cell`, `Cell.Schedule`, `Config`, `Config.Providers`, `Core`, `Core.Schedule`, `Event`, `Graphics.Core`, `Input`, `Logging`, `Network`, `Observability.Schedule`, `Physics`, `Platform`, `Resource`, `Scene.Schedule`, `Scheduler`, `Storage`, `Heliogrim`, `Platform.Win32` |
| `Editor.Graphics.Graphs` | `Asserts`, `Heliogrim` |
| `Editor.Scene` | `Scene`, `Scene.Game`, `Scene.Preview`, `Heliogrim` |
| `Editor.Scene.Actions` | `Action`, `Assets.Default`, `Core`, `UI.Main`, `UI.Rx`, `ACS`, `Assets`, `Assets.Database`, `Assets.System`, `Assets.Type`, `Core`, `Diagnostics`, `Graphics.Components`, `IO.Dispatcher`, `Level`, `Logging`, `Storage`, `Storage.Action`, `Storage.Package`, `Storage.System`, `Heliogrim`, `Actors` |
| `Editor.UI` | `Action`, `Assets.Default`, `Core`, `UI.Main`, `UI.Rx`, `UI.Service`, `ACS`, `Asserts`, `Assets`, `Assets.Database`, `Assets.System`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Event`, `Filesystem`, `Graphics`, `Graphics.Core`, `Graphics.Loader`, `Graphics.Render`, `Graphics.Scene`, `Logging`, `Reflect`, `Reflow`, `Reflow.Uikit`, `Render.Scene`, `Render.Scene.Model`, `Resource`, `Scene`, `Heliogrim`, `Actors` |
| `Editor.UI.Init` | `Core`, `UI`, `UI.Main`, `UI.Panel`, `UI.Rx`, `UI.Theme`, `UI.View`, `ACS`, `Assets`, `Assets.Type`, `Config`, `Core`, `Core.Schedule`, `Graphics`, `Graphics.Core`, `Graphics.Render`, `Reflow`, `Reflow.Components`, `Reflow.Uikit`, `Scheduler`, `Heliogrim` |
| `Editor.UI.Main` | `Assets.Default`, `Boot`, `Boot.Module`, `Core`, `UI`, `UI.Init`, `UI.Rx`, `UI.Service`, `UI.Theme`, `UI.View`, `ACS`, `Assets`, `Assets.System`, `Assets.Type`, `Async`, `Core`, `Graphics.Loader`, `Level`, `Reflow`, `Reflow.Uikit`, `Resource`, `Heliogrim` |
| `Editor.UI.Panel` | `Action`, `Assets.Actions`, `Assets.Default`, `Core`, `Scene.Actions`, `UI`, `UI.Main`, `UI.Rx`, `UI.Service`, `UI.Theme`, `ACS`, `Asserts`, `Assets`, `Assets.System`, `Assets.Type`, `Async`, `Cell`, `Core`, `Filesystem`, `Graphics`, `Graphics.Core`, `Graphics.Loader`, `Graphics.Render`, `Graphics.Scene`, `Level`, `Logging`, `Physics.Components`, `Reflow`, `Reflow.Uikit`, `Resource`, `Scheduler`, `Heliogrim`, `Actors` |
| `Editor.UI.Rx` | `Asserts`, `Heliogrim` |
| `Editor.UI.Service` | `Action`, `Core`, `Scene.Actions`, `UI`, `UI.Theme`, `ACS`, `Assets`, `Assets.Database`, `Assets.System`, `Assets.Type`, `Core`, `Diagnostics`, `Filesystem`, `Graphics.Components`, `Input`, `Level`, `Logging`, `Physics.Components`, `Reflect`, `Reflow`, `Reflow.Uikit`, `Heliogrim` |
| `Editor.UI.Theme` | `UI`, `UI.Main`, `UI.Rx`, `Core`, `Graphics`, `Reflow`, `Reflow.Uikit`, `Heliogrim` |
| `Editor.UI.View` | `Action`, `UI`, `UI.Main`, `UI.Panel`, `UI.Rx`, `Assets`, `Diagnostics`, `Platform`, `Reflow`, `Reflow.Uikit`, `External`, `Heliogrim` |

### Editor/Assets

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineaccel">Engine/Accel</a> <a href="#engineassets">Engine/Assets</a> <a href="#enginecore">Engine/Core</a> <a href="#enginerender">Engine/Render</a> <a href="#engineutils">Engine/Utils</a></p>

| Module | Uses |
|--------|------|
| `Editor.Assets.Default` | `Accel`, `Assets`, `Assets.System`, `Assets.Type`, `Core`, `Graphics.Render.Predefined`, `Reflect`, `Heliogrim` |

### Editor/Event

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineevent">Engine/Event</a></p>

| Module | Uses |
|--------|------|
| `Editor.Graphics.Event` | `Event`, `Heliogrim` |

### Editor/IO

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineio">Engine/IO</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginecore">Engine/Core</a> <a href="#enginerender">Engine/Render</a> <a href="#editorevent">Editor/Event</a> <a href="#engineevent">Engine/Event</a> <a href="#enginegraphics">Engine/Graphics</a> <a href="#engineassets">Engine/Assets</a> <a href="#enginestorage">Engine/Storage</a></p>

| Module | Uses |
|--------|------|
| `Editor.Graphics.IO` | `Graphics.Event`, `Graphics.Loader`, `Assets`, `Assets.Type`, `Async`, `Core`, `Event`, `Graphics`, `Graphics.Core`, `Resource`, `Heliogrim` |
| `Editor.Graphics.Loader` | `Asserts`, `Assets`, `Assets.System`, `Assets.Type`, `Async`, `Core`, `Graphics`, `Graphics.Loader`, `Logging`, `Reflect`, `Resource`, `Storage.Action`, `Storage.System`, `Heliogrim`, `Module` |

### Editor/Import

<p class="hg-uses">Reaches into: <a href="#engineio">Engine/IO</a> <a href="#engineutils">Engine/Utils</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#engineassets">Engine/Assets</a> <a href="#enginecrypto">Engine/Crypto</a></p>

| Module | Uses |
|--------|------|
| `Editor.Import` | `Graphics.Loader`, `Asserts`, `Assets`, `Assets.System`, `Assets.Type`, `Crypto`, `Diagnostics`, `Filesystem`, `Graphics.Loader`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.System`, `External` |
| `Editor.Import.Gltf` | `Import`, `Asserts`, `Diagnostics`, `Filesystem`, `External` |

### Engine

<p class="hg-uses">Reaches into: <a href="#engineutils">Engine/Utils</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#enginecore">Engine/Core</a></p>

| Module | Uses |
|--------|------|
| `Engine.Config` | `Asserts`, `Reflect` |
| `Engine.Config.Providers` | `Asserts`, `Config` |
| `Engine.Observability.Schedule` | `Core`, `Diagnostics`, `Logging`, `Observability` |

### Engine/Accel

<p class="hg-uses">Reaches into: <a href="#engineio">Engine/IO</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#enginecore">Engine/Core</a></p>

| Module | Uses |
|--------|------|
| `Engine.Accel` | `Accel.Compile`, `Accel.Lang`, `Accel.Loader`, `Accel.Storage`, `Assets`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Filesystem`, `Graphics.RenderGraph`, `Reflect`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.Registry` |

### Engine/Assets

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineio">Engine/IO</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginecore">Engine/Core</a> <a href="#enginestorage">Engine/Storage</a></p>

| Module | Uses |
|--------|------|
| `Engine.Assets` | `Asserts`, `Assets.System`, `Assets.Type`, `Core`, `Filesystem`, `Reflect`, `Resource.Archive`, `Serialization`, `Storage.Registry` |
| `Engine.Assets.Database` | `Asserts`, `Assets`, `Assets.System`, `Assets.Type`, `Core`, `Serialization` |

### Engine/Audio

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginecore">Engine/Core</a> <a href="#engineio">Engine/IO</a></p>

| Module | Uses |
|--------|------|
| `Engine.Audio` | `Assets`, `Assets.Type`, `Async`, `Core`, `Filesystem`, `Logging`, `Reflect`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.Registry` |
| `Engine.Audio.Dsp` | `Asserts`, `Memory` |
| `Engine.Audio.Runtime` | `Asserts`, `Audio.Dsp` |

### Engine/Cell

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineio">Engine/IO</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginecore">Engine/Core</a> <a href="#enginelevel">Engine/Level</a> <a href="#enginescene">Engine/Scene</a> <a href="#engineassets">Engine/Assets</a> <a href="#engineschedule">Engine/Schedule</a> <a href="#enginestorage">Engine/Storage</a></p>

| Module | Uses |
|--------|------|
| `Engine.Cell` | `ACS`, `ACS.Module`, `Assets.Module`, `Async`, `Core`, `Core.Module`, `Diagnostics`, `Filesystem.Module`, `Level`, `Level.Module`, `Logging`, `Reflect`, `Resource.Archive`, `Scene`, `Scene.Module`, `Scheduler`, `Serialization`, `Serialization.Module`, `Serialization.Structures.Module`, `Storage.Registry.Module` |
| `Engine.Cell.Package` | `ACS`, `ACS.Module`, `Assets`, `Assets.Module`, `Async`, `Cell`, `Cell.Module`, `Core`, `Diagnostics`, `IO.Dispatcher`, `Level`, `Level.Module`, `Resource.Archive`, `Resource.Blob`, `Resource.Blob.Module`, `Resource.Package`, `Resource.Package.Module`, `Scheduler`, `Serialization`, `Serialization.Module`, `Serialization.Structures`, `Serialization.Structures.Module`, `Storage.Package`, `Storage.Package.Module`, `Storage.Registry.Module` |

### Engine/Core

<p class="hg-uses">Reaches into: <a href="#engineutils">Engine/Utils</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#enginecell">Engine/Cell</a> <a href="#engine">Engine</a> <a href="#engineevent">Engine/Event</a> <a href="#enginelevel">Engine/Level</a> <a href="#enginescene">Engine/Scene</a></p>

| Module | Uses |
|--------|------|
| `Engine.Core` | `ACS`, `Asserts`, `Cell`, `Config`, `Event`, `Level`, `Logging`, `Module`, `Reflect`, `Resource.Archive`, `Scene` |
| `Engine.Module` | `Asserts`, `Reflect` |

### Engine/Crypto

<p class="hg-uses">Reaches into: <a href="#engineutils">Engine/Utils</a> <a href="#no-ide-folder">No IDE folder</a></p>

| Module | Uses |
|--------|------|
| `Engine.Crypto` | `Asserts` |

### Engine/Event

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#engineschedule">Engine/Schedule</a></p>

| Module | Uses |
|--------|------|
| `Engine.Event` | `Asserts`, `Async`, `Scheduler` |

### Engine/Graphics

<p class="hg-uses">Reaches into: <a href="#enginerender">Engine/Render</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#engineio">Engine/IO</a> <a href="#enginecore">Engine/Core</a> <a href="#engineevent">Engine/Event</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginescene">Engine/Scene</a> <a href="#engineschedule">Engine/Schedule</a></p>

| Module | Uses |
|--------|------|
| `Engine.Graphics.Core` | `Asserts`, `Assets`, `Assets.Database`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Event`, `Filesystem`, `Graphics`, `Graphics.IO`, `Graphics.IO.Module`, `Graphics.Loader.Module`, `Graphics.Render`, `Graphics.Scene`, `Graphics.Schedule`, `Graphics.Types`, `Logging`, `Pedantic.Resource`, `Platform`, `Reflect`, `Render.Scene`, `Resource`, `Resource.Archive`, `Resource.Package`, `Scene`, `Scheduler`, `Serialization`, `Storage.Registry`, `Module` |
| `Engine.Graphics.Types` | `Graphics` |

### Engine/IO

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginerender">Engine/Render</a> <a href="#enginecore">Engine/Core</a> <a href="#enginestorage">Engine/Storage</a> <a href="#engineassets">Engine/Assets</a> <a href="#engineevent">Engine/Event</a> <a href="#enginegraphics">Engine/Graphics</a> <a href="#engineui">Engine/UI</a> <a href="#engineschedule">Engine/Schedule</a></p>

| Module | Uses |
|--------|------|
| `Engine.Accel.Loader` | `Accel.Effect`, `Accel.Lang`, `Accel.Storage`, `Assets`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Filesystem`, `Graphics.Render.Predefined`, `Graphics.RenderGraph`, `Pedantic.Resource`, `Reflect`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.Registry` |
| `Engine.Filesystem` | `Reflect`, `Resource.Archive`, `Serialization` |
| `Engine.Graphics.IO` | `Assets`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Event`, `Filesystem`, `Graphics`, `Graphics.Core`, `Graphics.Loader`, `Graphics.Types`, `Pedantic.Resource`, `Reflect`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.Registry`, `Module` |
| `Engine.Graphics.Loader` | `Accel.Lang`, `Accel.Loader`, `Accel.Pipeline`, `Asserts`, `Assets`, `Assets.System`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Graphics`, `Graphics.Material`, `Graphics.Render.Predefined`, `Graphics.RenderGraph`, `Logging`, `Pedantic.Resource`, `Reflect`, `Reflect.Utils`, `Reflow`, `Reflow.Module`, `Resource`, `Resource.Archive`, `Scheduler`, `Storage.Action`, `Storage.Registry`, `Storage.System`, `Module` |
| `Engine.Resource` | `Asserts`, `Assets`, `Assets.System`, `Assets.Type`, `Async`, `Core`, `Filesystem`, `Graphics.Types`, `IO.Dispatcher`, `Logging`, `Pedantic.Resource`, `Reflect`, `Resource.Archive`, `Resource.Blob`, `Serialization`, `Serialization.Layouts`, `Storage`, `Storage.Registry` |
| `Engine.Resource.Archive` | `Asserts`, `Reflect`, `Resource.Blob`, `Resource.Blob.Module`, `Resource.Package`, `Resource.Package.Module` |
| `Engine.Resource.Blob` | `Asserts`, `Async`, `Filesystem`, `IO.Dispatcher`, `Logging`, `Reflect`, `Scheduler` |
| `Engine.Resource.Load` | - |
| `Engine.Resource.Package` | `Asserts`, `Reflect`, `Resource.Archive`, `Resource.Blob` |
| `Engine.Resource.Save` | - |
| `Engine.Serialization` | `ACS`, `Asserts`, `Core`, `Diagnostics`, `Logging`, `Reflect`, `Resource.Archive`, `Serialization.Structures` |
| `Engine.Serialization.Layouts` | `Reflect`, `Resource.Archive`, `Serialization` |
| `Engine.Serialization.Structures` | `Reflect`, `Resource.Archive`, `Serialization` |

### Engine/Input

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#support">Support</a> <a href="#enginecore">Engine/Core</a> <a href="#engineevent">Engine/Event</a> <a href="#platform">Platform</a> <a href="#engineschedule">Engine/Schedule</a></p>

| Module | Uses |
|--------|------|
| `Engine.Input` | `Async`, `Core`, `Event`, `Input.Schedule`, `Input.Schedule.Module`, `Platform`, `Reflect`, `Scheduler`, `Input.Win32`, `Platform.Win32` |

### Engine/Level

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#engineio">Engine/IO</a> <a href="#engineassets">Engine/Assets</a> <a href="#enginecore">Engine/Core</a> <a href="#enginescene">Engine/Scene</a></p>

| Module | Uses |
|--------|------|
| `Engine.Level` | `ACS`, `ACS.Module`, `Assets`, `Assets.Module`, `Assets.Type`, `Async`, `Core`, `Core.Module`, `Diagnostics`, `Filesystem.Module`, `Logging`, `Reflect`, `Resource.Archive`, `Scene`, `Scene.Module`, `Scheduler`, `Serialization`, `Serialization.Module`, `Serialization.Structures`, `Serialization.Structures.Module`, `Storage.Registry.Module` |

### Engine/Network

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#enginecore">Engine/Core</a></p>

| Module | Uses |
|--------|------|
| `Engine.Network` | `Core` |

### Engine/Physics

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginecore">Engine/Core</a> <a href="#engineschedule">Engine/Schedule</a> <a href="#enginescene">Engine/Scene</a> <a href="#engine">Engine</a> <a href="#engineio">Engine/IO</a></p>

| Module | Uses |
|--------|------|
| `Engine.Physics` | `Asserts`, `Config`, `Core`, `Logging`, `Physics.Jolt`, `Physics.Jolt.Module`, `Physics.Schedule`, `Physics.Schedule.Module`, `Reflect`, `Scheduler` |
| `Engine.Physics.Components` | `ACS`, `Reflect`, `Serialization` |
| `Engine.Physics.Jolt` | `Asserts`, `Async`, `Logging`, `Physics`, `Scheduler` |
| `Engine.Physics.Scene` | `ACS`, `Core`, `Physics`, `Physics.Components`, `Physics.Jolt`, `Physics.Scene.Model`, `Physics.Scene.Model.Module`, `Reflect`, `Scene`, `Scene.Support` |
| `Engine.Physics.Scene.Model` | `ACS`, `Asserts`, `Logging`, `Physics`, `Physics.Components`, `Physics.Jolt`, `Physics.Scene`, `Reflect`, `Scene.Support` |
| `Engine.Physics.Schedule` | `Core`, `Core.Schedule`, `Physics`, `Physics.Jolt`, `Physics.Scene`, `Reflect`, `Scene`, `Scene.Schedule`, `Scene.Schedule.Module`, `Scene.Support`, `Scheduler`, `Serialization` |

### Engine/Render

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#engineio">Engine/IO</a> <a href="#enginegraphics">Engine/Graphics</a> <a href="#enginecore">Engine/Core</a> <a href="#engineassets">Engine/Assets</a> <a href="#engineschedule">Engine/Schedule</a> <a href="#enginestorage">Engine/Storage</a> <a href="#driver">Driver</a> <a href="#engineui">Engine/UI</a> <a href="#enginescene">Engine/Scene</a> <a href="#platform">Platform</a> <a href="#support">Support</a> <a href="#engine">Engine</a></p>

| Module | Uses |
|--------|------|
| `Engine.Graphics` | `Asserts`, `Assets`, `Assets.Database`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Event`, `Filesystem`, `Graphics.Core`, `Graphics.Core.Module`, `Graphics.Types`, `Logging`, `Observability`, `Pedantic.Resource`, `Platform`, `Reflect`, `Resource`, `Resource.Archive`, `Resource.Package`, `Scheduler`, `Serialization`, `Storage.Registry`, `Platform.Win32`, `Module` |
| `Engine.Graphics.Components` | `ACS`, `Asserts`, `Assets`, `Assets.Database`, `Assets.Type`, `Graphics`, `Reflect`, `Resource.Archive`, `Serialization`, `Serialization.Structures` |
| `Engine.Graphics.Geometry` | `Graphics`, `Graphics.RenderGraph`, `Graphics.Types`, `Reflect` |
| `Engine.Graphics.Glow` | `Async`, `Graphics`, `Graphics.Types`, `Reflect`, `Scheduler`, `Module` |
| `Engine.Graphics.Material` | `Accel.Effect`, `Accel.Lang`, `Assets`, `Assets.Type`, `Diagnostics`, `Filesystem`, `Graphics`, `Graphics.Render.Predefined`, `Graphics.RenderGraph`, `Graphics.Types`, `Reflect`, `Resource`, `Resource.Archive`, `Serialization`, `Storage.Registry` |
| `Engine.Graphics.Render` | `Assets`, `Assets.Type`, `Async`, `Config`, `Core`, `Diagnostics`, `Filesystem`, `Graphics`, `Graphics.Render.Predefined`, `Graphics.RenderGraph`, `Graphics.Scene`, `Graphics.Types`, `IO.Dispatcher`, `Input`, `Logging`, `Pedantic.Resource`, `Reflect`, `Reflect.Utils`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage`, `Storage.Action`, `Module` |
| `Engine.Graphics.Render.Command` | `Accel.Command`, `Accel.Compile`, `Accel.Effect`, `Accel.Lang`, `Accel.Pass`, `Accel.Pipeline`, `Accel.Storage`, `Asserts`, `Assets`, `Assets.Type`, `Async`, `Diagnostics`, `Filesystem`, `Graphics`, `Graphics.Geometry`, `Graphics.RenderGraph`, `Graphics.Types`, `Memory`, `Reflect`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.Registry`, `Module` |
| `Engine.Graphics.Render.Passes` | `Accel.Command`, `Accel.Effect`, `Accel.Lang`, `Accel.Pipeline`, `Asserts`, `Core`, `Diagnostics`, `Driver.Vulkan`, `Graphics`, `Graphics.Loader`, `Graphics.Render.Command`, `Graphics.RenderGraph`, `Graphics.RenderGraph.Device`, `Graphics.RenderGraph.Renderer`, `Graphics.Scene`, `Graphics.Scene.Model`, `Logging`, `Reflect`, `Reflow`, `Render.Scene`, `Resource`, `Module` |
| `Engine.Graphics.Render.Predefined` | `Accel.Effect`, `Accel.Lang`, `Accel.Pipeline`, `Asserts`, `Async`, `Config`, `Core`, `Diagnostics`, `Filesystem`, `Graphics`, `Graphics.RenderGraph`, `Graphics.Types`, `IO.Dispatcher`, `Input`, `Logging`, `Pedantic.Resource`, `Reflect`, `Reflect.Utils`, `Scheduler`, `Serialization`, `Storage`, `Storage.Action`, `Storage.System`, `Module` |
| `Engine.Graphics.RenderGraph` | `Accel.Effect`, `Accel.Lang`, `Asserts`, `Assets`, `Assets.Type`, `Async`, `Diagnostics`, `Filesystem`, `Graphics`, `Graphics.Types`, `Logging`, `Observability`, `Reflect`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.Registry`, `Module` |
| `Engine.Graphics.RenderGraph.Device` | `Accel.Command`, `Accel.Effect`, `Accel.Pipeline`, `Asserts`, `Async`, `Driver.Vulkan`, `Graphics`, `Graphics.Render.Command`, `Graphics.RenderGraph`, `Logging`, `Memory`, `Observability`, `Scheduler`, `Module` |
| `Engine.Graphics.RenderGraph.Renderer` | `Accel.Compile`, `Accel.Effect`, `Accel.Lang`, `Accel.Pipeline`, `Accel.Storage`, `Asserts`, `Async`, `Diagnostics`, `Driver.Vulkan`, `Graphics`, `Graphics.Render`, `Graphics.RenderGraph`, `Graphics.RenderGraph.Device`, `Logging`, `Scheduler`, `Module` |
| `Engine.Graphics.Scene` | `Accel.Effect`, `Accel.Lang`, `Assets`, `Assets.Database`, `Assets.Type`, `Diagnostics`, `Event`, `Filesystem`, `Graphics`, `Graphics.Components`, `Graphics.Material.Module`, `Graphics.Render`, `Graphics.Render.Module`, `Graphics.Render.Predefined`, `Graphics.Scene.Model`, `Graphics.Scene.Model.Module`, `Graphics.Types`, `Input`, `Platform`, `Reflect`, `Reflow`, `Reflow.Components`, `Reflow.Components.Module`, `Reflow.Module`, `Render.Scene`, `Render.Scene.Model`, `Render.Scene.Model.Module`, `Resource`, `Resource.Archive`, `Scene`, `Serialization`, `Storage.Registry`, `Utils`, `Module` |
| `Engine.Graphics.Scene.Gpu` | `Asserts`, `Async`, `Graphics`, `Logging` |
| `Engine.Graphics.Scene.Model` | `ACS`, `Accel.Lang`, `Assets`, `Assets.Type`, `Async`, `Core`, `Diagnostics`, `Graphics`, `Graphics.Components`, `Graphics.Loader`, `Graphics.RenderGraph`, `Graphics.Scene.Gpu`, `Pedantic.Resource`, `Reflect`, `Render.Scene`, `Resource`, `Resource.Archive`, `Scheduler`, `Module` |
| `Engine.Graphics.Schedule` | `Core`, `Core.Schedule`, `Graphics`, `Graphics.Core`, `Graphics.Core.Module`, `Graphics.Render`, `Graphics.RenderGraph`, `Graphics.Scene`, `Graphics.Types`, `Logging`, `Reflect`, `Scene.Schedule`, `Scheduler`, `Module` |
| `Engine.Render.Scene.Model` | `ACS`, `Graphics.Components`, `Graphics.Scene`, `Reflect`, `Render.Scene`, `Scene` |

### Engine/Scene

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a></p>

| Module | Uses |
|--------|------|
| `Engine.Scene` | `ACS`, `Reflect` |

### Engine/Schedule

<p class="hg-uses">Reaches into: <a href="#engineutils">Engine/Utils</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#engine">Engine</a> <a href="#enginecore">Engine/Core</a></p>

| Module | Uses |
|--------|------|
| `Engine.Scheduler` | `Asserts`, `Config`, `Logging`, `Module`, `Reflect` |

### Engine/Storage

<p class="hg-uses">Reaches into: <a href="#engineutils">Engine/Utils</a> <a href="#engineio">Engine/IO</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#engine">Engine</a> <a href="#enginecrypto">Engine/Crypto</a> <a href="#enginecore">Engine/Core</a> <a href="#platform">Platform</a></p>

| Module | Uses |
|--------|------|
| `Engine.Storage` | `Config`, `Core`, `Filesystem`, `IO.Dispatcher`, `Pedantic.Resource`, `Reflect.Utils`, `Storage.Action`, `Storage.Boot`, `Storage.Registry`, `Storage.System` |
| `Engine.Storage.Action` | `Asserts`, `Async`, `IO.Dispatcher`, `Pedantic.Resource`, `Reflect`, `Reflect.Utils`, `Storage.Registry` |
| `Engine.Storage.Boot` | `Asserts`, `Async`, `Core`, `Filesystem`, `IO.Dispatcher`, `Logging`, `Pedantic.Resource`, `Reflect`, `Reflect.Utils`, `Resource.Archive`, `Resource.Blob`, `Resource.Package`, `Scheduler`, `Storage.Action`, `Storage.Package`, `Storage.Registry`, `Storage.System` |
| `Engine.Storage.Package` | `Asserts`, `Crypto`, `Diagnostics`, `Filesystem`, `IO.Dispatcher`, `Reflect`, `Resource.Archive`, `Resource.Blob`, `Resource.Package`, `Serialization`, `Storage.Registry` |
| `Engine.Storage.Package.Support` | `Crypto`, `Diagnostics`, `IO.Dispatcher`, `Reflect`, `Resource.Archive`, `Resource.Blob`, `Resource.Package`, `Storage.Package` |
| `Engine.Storage.Registry` | `Asserts`, `Config`, `Env`, `Filesystem`, `Logging`, `Reflect`, `Resource.Archive`, `Utils` |
| `Engine.Storage.System` | `Async`, `Core`, `Diagnostics`, `Filesystem`, `IO.Dispatcher`, `Pedantic.Resource`, `Reflect`, `Reflect.Utils`, `Resource.Archive`, `Resource.Blob`, `Resource.Package`, `Scheduler`, `Serialization`, `Storage.Action`, `Storage.Package`, `Storage.Registry` |

### Engine/UI

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginerender">Engine/Render</a> <a href="#enginecore">Engine/Core</a> <a href="#engineio">Engine/IO</a> <a href="#engineinput">Engine/Input</a> <a href="#platform">Platform</a> <a href="#engineschedule">Engine/Schedule</a> <a href="#engineevent">Engine/Event</a> <a href="#enginegraphics">Engine/Graphics</a> <a href="#enginescene">Engine/Scene</a> <a href="#engineassets">Engine/Assets</a></p>

| Module | Uses |
|--------|------|
| `Engine.Reflow` | `ACS`, `Asserts`, `Assets.Type`, `Async`, `Core`, `Core.Schedule`, `Event`, `Graphics`, `Graphics.Core`, `Graphics.Loader`, `Graphics.Render`, `Graphics.Scene`, `Input`, `Logging`, `Platform`, `Reflect`, `Reflow.Components`, `Reflow.Components.Module`, `Reflow.Schedule`, `Render.Scene`, `Resource.Archive`, `Scene`, `Scheduler`, `Storage.Registry`, `Module` |
| `Engine.Reflow.Components` | `ACS`, `Reflect`, `Reflow` |
| `Engine.Reflow.Schedule` | `Assets.Type`, `Core`, `Core.Schedule`, `Event`, `Filesystem`, `Graphics.Schedule`, `Input`, `Logging`, `Platform`, `Reflect`, `Reflow`, `Reflow.Module`, `Resource.Archive`, `Scene.Schedule`, `Scheduler`, `Serialization`, `Storage.Registry` |
| `Engine.Reflow.Uikit` | `Assets`, `Assets.System`, `Assets.Type`, `Async`, `Core`, `Event`, `Filesystem`, `Graphics`, `Graphics.Loader`, `Input`, `Logging`, `Pedantic.Resource`, `Platform`, `Reflect`, `Reflow`, `Resource`, `Resource.Archive`, `Scheduler`, `Serialization`, `Storage.Registry` |

### Engine/Utils

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineschedule">Engine/Schedule</a></p>

| Module | Uses |
|--------|------|
| `Engine.Asserts` | - |
| `Engine.Diagnostics` | `Asserts` |
| `Engine.Logging` | `Diagnostics` |
| `Engine.Memory` | `Asserts` |
| `Engine.Memory.Gate` | `Scheduler` |
| `Engine.Observability` | `Asserts`, `Diagnostics`, `Logging`, `Memory`, `Scheduler` |
| `Engine.Observability.Tool` | `Asserts`, `Diagnostics`, `Observability` |
| `Engine.Pedantic.Resource` | `Asserts`, `Async` |
| `Engine.Reflect` | `Asserts` |
| `Engine.Reflect.Utils` | `Reflect` |
| `Engine.Utils` | - |

### Heliogrim

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#enginerender">Engine/Render</a> <a href="#enginephysics">Engine/Physics</a></p>

| Module | Uses |
|--------|------|
| `Heliogrim.Actors` | `ACS`, `Assets`, `Assets.Database`, `Assets.Type`, `Graphics.Components`, `Physics.Components`, `Reflect`, `Resource.Archive`, `Serialization`, `Serialization.Structures` |

### Platform

<p class="hg-uses">Reaches into: <a href="#no-ide-folder">No IDE folder</a> <a href="#engineutils">Engine/Utils</a> <a href="#enginecore">Engine/Core</a> <a href="#engineevent">Engine/Event</a></p>

| Module | Uses |
|--------|------|
| `Engine.Env` | `Asserts` |
| `Engine.Platform` | `Async`, `Core`, `Event` |

### No IDE folder

<p class="hg-uses">Reaches into: <a href="#engineutils">Engine/Utils</a> <a href="#enginecore">Engine/Core</a> <a href="#enginerender">Engine/Render</a> <a href="#enginegraphics">Engine/Graphics</a> <a href="#engineio">Engine/IO</a> <a href="#engineschedule">Engine/Schedule</a> <a href="#enginescene">Engine/Scene</a> <a href="#engineassets">Engine/Assets</a> <a href="#enginelevel">Engine/Level</a> <a href="#enginephysics">Engine/Physics</a> <a href="#engine">Engine</a> <a href="#engineevent">Engine/Event</a> <a href="#engineinput">Engine/Input</a> <a href="#enginecell">Engine/Cell</a> <a href="#engineaudio">Engine/Audio</a> <a href="#enginenetwork">Engine/Network</a> <a href="#platform">Platform</a> <a href="#enginestorage">Engine/Storage</a> <a href="#support">Support</a></p>

| Module | Uses |
|--------|------|
| `Engine.ACS` | `Asserts`, `Assets`, `Async`, `Core`, `Level`, `Logging`, `Reflect`, `Scene`, `Scheduler`, `Serialization`, `Serialization.Structures`, `Heliogrim` |
| `Engine.ACS.Schedule` | `ACS`, `Async`, `Core`, `Core.Schedule`, `Input.Schedule`, `Level`, `Observability`, `Physics.Schedule`, `Reflect`, `Resource.Archive`, `Scene`, `Scene.Schedule`, `Scene.Schedule.Module`, `Scheduler`, `Serialization` |
| `Engine.Accel.Command` | `Accel.Lang`, `Accel.Pass`, `Accel.Pipeline`, `Asserts`, `Async`, `Graphics`, `Reflect`, `Scheduler`, `Module` |
| `Engine.Accel.Compile` | `Accel.Effect`, `Accel.Lang`, `Accel.Pass`, `Accel.Pipeline`, `Asserts`, `Async`, `Core`, `Diagnostics`, `Env`, `Graphics`, `Graphics.Core`, `Graphics.RenderGraph`, `Graphics.Types`, `Logging`, `Reflect`, `Scheduler`, `Module` |
| `Engine.Accel.Effect` | `Accel.Lang`, `Diagnostics`, `Graphics.Types`, `Reflect` |
| `Engine.Accel.Lang` | `Asserts`, `Async`, `Diagnostics`, `Graphics`, `Reflect`, `External` |
| `Engine.Accel.Pass` | `Accel.Lang`, `Accel.Pipeline`, `Core`, `Graphics`, `Graphics.Core`, `Graphics.RenderGraph`, `Graphics.Types`, `Reflect`, `Module` |
| `Engine.Accel.Pipeline` | `Accel.Effect`, `Accel.Lang`, `Diagnostics`, `Graphics`, `Graphics.Types`, `Reflect`, `Module` |
| `Engine.Accel.Storage` | `Accel.Compile`, `Accel.Effect`, `Accel.Lang`, `Accel.Pipeline`, `Asserts`, `Async`, `Diagnostics`, `Filesystem`, `Graphics.RenderGraph`, `Graphics.Types`, `Logging`, `Reflect`, `Scheduler` |
| `Engine.Assets.System` | `Asserts`, `Assets`, `Assets.Module`, `Assets.Type`, `Assets.Type.Module`, `Filesystem`, `Reflect`, `Resource.Archive`, `Serialization`, `Storage.Registry`, `Utils` |
| `Engine.Assets.Type` | `Asserts`, `Assets`, `Async`, `Core`, `Diagnostics`, `Filesystem`, `Graphics.Types`, `Level`, `Reflect`, `Resource.Archive`, `Scheduler`, `Serialization`, `Serialization.Structures`, `Storage.Registry` |
| `Engine.Async` | `Asserts`, `Logging`, `Module`, `Scheduler` |
| `Engine.Cell.Schedule` | `ACS`, `ACS.Schedule`, `Cell`, `Core`, `Level`, `Observability`, `Scene`, `Scene.Schedule`, `Scheduler` |
| `Engine.Common` | `Asserts`, `Serialization`, `Module` |
| `Engine.Core.Game` | `ACS`, `ACS.Schedule`, `Assets`, `Assets.Type`, `Audio`, `Cell`, `Cell.Schedule`, `Config`, `Core`, `Core.Schedule`, `Event`, `Graphics.Core`, `Input`, `Network`, `Observability.Schedule`, `Physics`, `Platform`, `Resource`, `Scene.Schedule`, `Scheduler`, `Storage`, `Platform.Win32` |
| `Engine.Core.Schedule` | `ACS.Schedule`, `ACS.Schedule.Module`, `Core`, `Observability`, `Reflect`, `Scene.Schedule`, `Scene.Schedule.Module`, `Scheduler` |
| `Engine.IO.Dispatcher` | `Asserts`, `Async`, `Logging` |
| `Engine.Input.Schedule` | `Core`, `Core.Schedule`, `Event`, `Input`, `Platform`, `Reflect`, `Scheduler` |
| `Engine.Render.Scene` | `ACS`, `Async`, `Core`, `Graphics`, `Graphics.Core`, `Graphics.Core.Module`, `Graphics.Scene.Gpu`, `Graphics.Types`, `Reflect`, `Scene`, `Scheduler`, `Module` |
| `Engine.Scene.Game` | `ACS`, `Asserts`, `Async`, `Physics.Scene`, `Reflect`, `Render.Scene`, `Scene`, `Scene.Support` |
| `Engine.Scene.Preview` | `ACS`, `Asserts`, `Reflect`, `Render.Scene`, `Scene` |
| `Engine.Scene.Schedule` | `ACS.Schedule`, `Core`, `Core.Schedule`, `Input.Schedule`, `Observability`, `Physics.Schedule`, `Reflect`, `Scene`, `Scheduler`, `Serialization` |
| `Engine.Scene.Support` | `ACS`, `Reflect` |
| `Heliogrim` | `ACS`, `ACS.Schedule`, `Accel`, `Accel.Command`, `Accel.Compile`, `Accel.Effect`, `Accel.Lang`, `Accel.Loader`, `Accel.Pass`, `Accel.Pipeline`, `Accel.Storage`, `Asserts`, `Assets`, `Assets.Database`, `Assets.System`, `Assets.Type`, `Async`, `Audio`, `Cell`, `Cell.Package`, `Cell.Schedule`, `Config`, `Config.Providers`, `Core`, `Core.Schedule`, `Crypto`, `Diagnostics`, `Driver.Vulkan`, `Env`, `Event`, `Filesystem`, `Graphics`, `Graphics.Components`, `Graphics.Core`, `Graphics.Geometry`, `Graphics.Glow`, `Graphics.IO`, `Graphics.Loader`, `Graphics.Material`, `Graphics.Render`, `Graphics.Render.Command`, `Graphics.Render.Predefined`, `Graphics.RenderGraph`, `Graphics.Scene`, `Graphics.Scene.Gpu`, `Graphics.Scene.Model`, `Graphics.Schedule`, `Graphics.Types`, `IO.Dispatcher`, `Input`, `Input.Schedule`, `Level`, `Logging`, `Memory`, `Network`, `Pedantic`, `Pedantic.Resource`, `Physics`, `Physics.Components`, `Physics.Jolt`, `Physics.Scene`, `Physics.Scene.Model`, `Physics.Schedule`, `Platform`, `Reflect`, `Reflow`, `Reflow.Attributes`, `Reflow.Components`, `Reflow.Schedule`, `Reflow.Theming`, `Reflow.Uikit`, `Render.Scene`, `Render.Scene.Model`, `Resource`, `Resource.Archive`, `Resource.Blob`, `Resource.Load`, `Resource.Package`, `Scene`, `Scene.Game`, `Scene.Preview`, `Scene.Schedule`, `Scheduler`, `Serialization`, `Serialization.Layouts`, `Serialization.Structures`, `Storage`, `Storage.Action`, `Storage.Boot`, `Storage.Package`, `Storage.Registry`, `Storage.System`, `Utils`, `Actors` |
| `Heliogrim.Main` | `Core`, `Core.Game`, `Event`, `Heliogrim` |

### Support

<p class="hg-uses">Reaches into: <a href="#engineutils">Engine/Utils</a> <a href="#no-ide-folder">No IDE folder</a> <a href="#enginecore">Engine/Core</a> <a href="#engineinput">Engine/Input</a> <a href="#platform">Platform</a> <a href="#engineschedule">Engine/Schedule</a> <a href="#engineevent">Engine/Event</a></p>

| Module | Uses |
|--------|------|
| `Support.Input.Win32` | `Asserts`, `Async`, `Core`, `Input`, `Logging`, `Platform`, `Reflect`, `Scheduler` |
| `Support.Platform.Win32` | `Asserts`, `Async`, `Core`, `Event`, `Graphics.Types`, `Input`, `Logging`, `Platform`, `Scheduler`, `Module` |

### Tools

<p class="hg-uses">Reaches into: no other group</p>

| Module | Uses |
|--------|------|
| `Tool.Trace` (app) | `Asserts`, `Config`, `Diagnostics`, `Logging`, `Observability`, `Observability.Tool`, `Pedantic`, `Scheduler` |

## Notes

- *Uses* merges what the sources include or import with what CMake declares; the two disagree in places because CMake under-declares.
- `Common` is used by nearly everything and is not repeated.
- Test targets: `Editor.Action.Test`, `Editor.Import.Gltf.Test`, `Editor.Import.Test`, `Editor.UI.Rx.Test`, `Editor.UI.Service.Test`, `Editor.UI.Test`, `Engine.ACS.Test`, `Engine.Accel.Compile.Test`, `Engine.Accel.Lang.Test`, `Engine.Assets.System.Test`, `Engine.Assets.Test`, `Engine.Async.Test`, `Engine.Audio.Dsp.Test`, `Engine.Audio.Runtime.Test`, `Engine.Cell.Package.Test`, `Engine.Cell.Test`, `Engine.Common.Test`, `Engine.Config.Test`, `Engine.Core.Test`, `Engine.Crypto.Test`, `Engine.DiagnosticCodes.Test`, `Engine.Diagnostics.Test`, `Engine.Event.Test`, `Engine.Filesystem.Test`, `Engine.Graphics.Gpu.Test`, `Engine.Graphics.RenderGraph.Test`, `Engine.Graphics.Test`, `Engine.IO.Dispatcher.Test`, `Engine.Math.Test`, `Engine.Memory.Test`, `Engine.Module.Test`, `Engine.Observability.Test`, `Engine.Pedantic.Resource.Test`, `Engine.Physics.Test`, `Engine.Reflect.Test`, `Engine.Reflow.Test`, `Engine.Resource.Archive.Test`, `Engine.Resource.Test`, `Engine.Scene.Test`, `Engine.Scheduler.Test`, `Engine.Serialization.Test`, `Engine.Storage.Package.Test`, `Engine.Storage.Test`, `Heliogrim.Test`, `Performance.Test`.

