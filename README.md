# Eclipse Requiem Egg

A Roblox pet egg (Eclipse Egg) that hatches the **Eclipse Requiem Dragon**, with a jackpot-style hatch cinematic. Code is synced into Studio with [Rojo](https://rojo.space).

## Connect Roblox Studio with Rojo

You only do steps 1–3 once.

1. **Install the Rojo CLI (7.7.1)**, using one of these:
   - **VS Code (easiest):** install the *Rojo* extension by evaera. It installs the CLI and the Studio plugin for you. Then open this folder and run **Rojo: Open menu → Start server** from the command palette.
   - **Rokit:** install [Rokit](https://github.com/rojo-rbx/rokit), then run `rokit install` in this folder. It reads `rokit.toml` and installs the pinned Rojo.
   - **Manual:** download `rojo-7.7.1-<your-os>.zip` from the [Rojo releases](https://github.com/rojo-rbx/rojo/releases/tag/v7.7.1) and put `rojo` on your PATH.
2. **Install the Studio plugin:** run `rojo plugin install` with Studio closed, or install "Rojo" from the Creator Store. (Skip this if you used the VS Code extension.)
3. **Clone this repo and check out the working branch:**
   ```sh
   git clone https://github.com/OrdinaryVision67/pimddmsi.git
   cd pimddmsi
   git checkout hoplite/kalymna-131d01f6
   ```
4. **Start the server** in the repo folder:
   ```sh
   rojo serve
   ```
   It should print `Rojo server listening on port 34872`.
5. **Connect from Studio:** open your place, go to **Plugins → Rojo**, and click **Connect** (`localhost`, port `34872`). Accept the sync prompt.
6. **Check it worked:** press **Play**. The Output window should show:
   ```
   [EclipseEgg] server loaded via Rojo: Eclipse Requiem Egg v0.1.0
   [EclipseEgg] client loaded via Rojo: Eclipse Requiem Egg v0.1.0
   ```

To get later updates, run `git pull` while `rojo serve` is running and Studio updates live.

### What Rojo manages

| Studio location | Repo folder |
| --- | --- |
| `ReplicatedStorage.EclipseEgg` | `src/shared` |
| `ServerScriptService.EclipseEggServer` | `src/server` |
| `StarterPlayer.StarterPlayerScripts.EclipseEggClient` | `src/client` |

Rojo only touches these three folders. Everything else in your place (maps, other scripts) is left alone. Edits you make *inside* these folders in Studio get overwritten by the files, so change the files instead.

## Assets (Blender)

`tools/blender/build_assets.py` builds the egg and dragon, exports FBX, and renders concept shots:

```sh
blender -b --python tools/blender/build_assets.py -- .
```
