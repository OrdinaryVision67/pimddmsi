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

## Try the hatch in Studio

1. **Allow mesh APIs:** in **Game Settings → Security**, turn on **Allow Mesh / Image APIs**. The egg and dragon meshes are built at runtime with EditableMesh, so you don't import any meshes. If this setting is off, Output warns and shows placeholder shapes.
2. **Hatch sound (recommended):** import `assets/audio/HatchRequiem.ogg` with **Asset Manager → Import**. Copy its id into `Config.Sounds.HatchTrack` in `src/shared/Config.luau` (for example `"rbxassetid://123"`). Until you do, a few public library sounds are played on the same beats.
3. **Play:** an Eclipse Egg stand appears 18 studs in front of your SpawnLocation. To place it yourself, add a Part named `EclipseEggStand` to Workspace. Hold **E** at the egg; Studio gives you 1,000,000 test Coins and never saves them.

### How it fits together

| File | What it does |
| --- | --- |
| `src/shared/Config.luau` | Price, pet pool and weights, colours and materials, sounds, starting coins |
| `src/shared/HatchTimeline.json` | Beat times of the hatch. The cinematic and the audio mix both read this file |
| `src/shared/Meshes/*.luau` | Mesh data generated from Blender. Don't edit it by hand |
| `src/shared/MeshBuilder.luau` | Turns mesh data into Models on each client (EditableMesh) |
| `src/server/Main.server.luau` | Egg stand, purchase checks, weighted roll, equips the pet after the reveal |
| `src/server/PlayerData.luau` | Coins leaderstat, owned pets, DataStore saving (live servers only) |
| `src/client/HatchCinematic.luau` | The Requiem hatch: VFX, camera, lighting, GUI |
| `src/client/PetFollow.luau` | Equipped pets float behind their owners for everyone |

## Rebuilding assets

These steps need Blender 5.3, plus [earshot](https://github.com/Leonxlnx/earshot) for audio.

```sh
# Meshes: regenerates src/shared/Meshes/*.luau, FBX exports and concept renders
blender -b --python tools/blender/build_assets.py -- .            # add --no-render to skip renders
# Audio: renders stems with earshot and mixes them onto HatchTimeline.json
python tools/audio/build_audio.py --earshot "$(command -v earshot)"
# Offline check of the mesh data (decode, bounds, winding), using the Luau CLI
luau tools/tests/mesh_data_test.luau
```

If you change a beat time in `HatchTimeline.json`, re-run the audio build and upload the new track so the sound stays in sync.
