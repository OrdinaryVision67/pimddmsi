# Eclipse Requiem Egg

A Roblox pet egg (Eclipse Egg) that hatches the **Eclipse Requiem Dragon**, with a jackpot-style "Requiem" hatch cinematic. The models are made in Blender and imported into Studio; the code is synced with [Rojo](https://rojo.space).

## Connect Roblox Studio with Rojo

### Windows + VS Code (step by step)

Ignore the extension's "Install Rojo" button. Its Aftman installer often fails on Windows (`spawn C:\Windows\system32\cmd.exe ENOENT`). Use Rokit instead:

1. **Install Rokit once.** Open **PowerShell** from the Start menu and paste:
   ```powershell
   Invoke-RestMethod https://raw.githubusercontent.com/rojo-rbx/rokit/main/scripts/install.ps1 | Invoke-Expression
   ```
   Then **close VS Code completely and reopen it**, so it picks up the new PATH.
2. **Open the terminal inside VS Code** with **Terminal → New Terminal** (or <kbd>Ctrl</kbd>+<kbd>`</kbd>). It opens in this repo folder. Run:
   ```powershell
   rokit install        # installs Rojo 7.7.1 from rokit.toml; answer "y" if it asks to trust rojo-rbx/rojo
   rojo --version       # should print: Rojo 7.7.1
   ```
3. **Install the Studio plugin once.** Close Studio, then run:
   ```powershell
   rojo plugin install
   ```
4. **Start the server.** Run this in the VS Code terminal and leave the terminal open while you work:
   ```powershell
   rojo serve
   ```
   It prints `Rojo server listening on port 34872`.
5. **In Studio:** open your place, go to **Plugins** tab → **Rojo** → **Connect** (`localhost` / `34872`), and accept the sync.

**If Rokit won't install either:** download `rojo-7.7.1-windows-x86_64.zip` from the [Rojo 7.7.1 release](https://github.com/rojo-rbx/rojo/releases/tag/v7.7.1). Put the `rojo.exe` from it into this repo folder (git ignores it), then run `.\rojo.exe plugin install` and `.\rojo.exe serve` in the VS Code terminal.

### Other setups

1. **Install the Rojo CLI (7.7.1)**, using one of these:
   - **Rokit (recommended):** install [Rokit](https://github.com/rojo-rbx/rokit), then run `rokit install` in this folder. It reads `rokit.toml` and installs the pinned Rojo.
   - **Manual:** download `rojo-7.7.1-<your-os>.zip` from the [Rojo releases](https://github.com/rojo-rbx/rojo/releases/tag/v7.7.1) and put `rojo` on your PATH.
2. **Install the Studio plugin:** with Studio closed, run `rojo plugin install`, or install "Rojo" from the Creator Store.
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

## The models (made in Blender)

`assets/models/` holds real models you import into Studio:

| File | What it is |
| --- | --- |
| `EclipseRequiemDragon.fbx` | The pet: a white voxel dragon (cubes of 0.125 studs at import scale), 23 named parts on one 29-bone skeleton, about 21k triangles, one small palette texture embedded |
| `EclipseEgg.fbx` | The egg, also voxels: painted shell, gold filigree, black-sun emblem, glowing fractures, talon cradle, about 12k triangles |
| `*.blend` | The Blender source files. Open them, tweak them, re-export |
| `textures/` | The palette textures: one colour swatch per voxel colour (already embedded in the FBX files) |
| `renders/` | Lit preview renders |

`assets/storyboard/storyboard.png` is the beat-by-beat design of the hatch, rendered with these models.

### Import them into Studio (once)

1. **Avatar tab → Import 3D**, or **File → Import 3D**. Select `assets/models/EclipseRequiemDragon.fbx`.
2. In the import window, keep the defaults. **Rig Type** should say **Custom**: the dragon has a skeleton and the game animates it. Click **Import**. A Model named `EclipseRequiemDragon` appears in Workspace.
3. Do the same for `assets/models/EclipseEgg.fbx`.
4. **Optional:** drag both Models into a Folder named `EclipseEggAssets` in **ReplicatedStorage**. If you leave them in Workspace, the game moves them there automatically when you press Play.

Don't rename the parts or bones inside the models. The game finds them by name (`Head_Skull`, `WingL_Membrane`, `Tail3`, `WingArm_L`...) and colours parts from `Config.PartStyles` (`Glow` parts become Neon; textured parts keep their imported textures).

### Animation

The dragon is animated in code: `src/shared/Rig.luau` writes `Bone.Transform` every frame from the clips in `src/shared/PetMotion.json`. **Idle** has wing beats, a swishing tail wave, breathing, and head and jaw motion; it speeds up and leans forward while following a running player. **Roar** plays in the hatch reveal. Tune the motion by editing amplitudes, speeds and phases in that file. `tools/blender/anim_preview.py` renders the same motion to a video. If the model is imported without its skeleton, the game falls back to swinging the head, jaw, wings and halo as whole parts.

Until the models are imported, Output prints a warning and the stand shows a placeholder.

## Try the hatch in Studio

1. **Import the models** as described above.
2. **Hatch sound (recommended):** import `assets/audio/HatchRequiem.ogg` with **Asset Manager → Import**. Copy its id into `Config.Sounds.HatchTrack` in `src/shared/Config.luau` (for example `"rbxassetid://123"`). Until you do, a few public library sounds play on the same beats.
3. **Play:** an Eclipse Egg stand appears 18 studs in front of your SpawnLocation. To place it yourself, add a Part named `EclipseEggStand` to Workspace. Hold **E** at the egg. Studio gives you 1,000,000 test Coins and never saves them.

If anything in the hatch fails, Output shows a line starting with `[EclipseEgg] hatch ... failed:`. Send that line over.

### How it fits together

| File | What it does |
| --- | --- |
| `src/shared/Config.luau` | Price, pet pool and weights, part colours and materials, sounds, starting coins |
| `src/shared/HatchTimeline.json` | Beat times of the hatch. The cinematic and the audio mix both read this file |
| `src/shared/Assets.luau` | Finds the imported models, orients and sizes them, applies the part styles |
| `src/shared/Rig.luau` + `Rigs/` | Poses the dragon's head, jaw, wings and halo (idle, roar) from the Blender joint data |
| `src/server/Main.server.luau` | Egg stand, purchase checks, weighted roll, equips the pet after the reveal |
| `src/server/PlayerData.luau` | Coins leaderstat, owned pets, DataStore saving (live servers only) |
| `src/client/HatchCinematic.luau` | The Requiem hatch: camera, VFX, lighting, UI |
| `src/client/UiText.luau` | Outlined UI text (the outline sits behind the letters, never over them) |
| `src/client/PetFollow.luau` | Equipped pets float behind their owners for everyone |

## Rebuilding assets

These steps need Blender 5.3, plus [earshot](https://github.com/Leonxlnx/earshot) for audio.

```sh
# Models: sculpts both models, voxelizes and colours them, rigs the dragon, exports FBX + .blend, writes src/shared/Rigs/*
blender -b --python tools/blender/eclipse_models.py -- . --preview
# Motion preview video of PetMotion.json on the rigged dragon
blender -b --python tools/blender/anim_preview.py -- . 8 24 640
# Lit renders (uses your GPU if Cycles has one configured)
blender -b --python tools/blender/render_beauty.py -- . 128 1600
# Storyboard frames (needs Pillow for the text overlay step)
blender -b --python tools/blender/storyboard.py -- . 64 1280
# Audio: renders stems with earshot and mixes them onto HatchTimeline.json
python tools/audio/build_audio.py --earshot "$(command -v earshot)"
```

After rebuilding the models, re-import the FBX files: delete the old Models from `EclipseEggAssets` first. If you change a beat time in `HatchTimeline.json`, re-run the audio build and upload the new track so the sound stays in sync.
