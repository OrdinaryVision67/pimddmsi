"""Renders the procedural pet animation (src/shared/PetMotion.json) on the rigged dragon to an MP4,
so motion can be reviewed without Studio. Uses exactly the maths of src/shared/Rig.luau.

Usage: blender -b --python tools/blender/anim_preview.py -- <repo_root> [seconds=8] [fps=24] [res=640]
Timeline: idle, blend into the roar at 3.5 s, hold, blend back to idle. Two camera angles side by side.
Output: assets/models/previews/dragon_motion.mp4
"""
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import motion as MO

args = sys.argv[sys.argv.index("--") + 1:]
ROOT = os.path.abspath(args[0])
SECONDS = float(args[1]) if len(args) > 1 else 8.0
FPS = int(args[2]) if len(args) > 2 else 24
RES = int(args[3]) if len(args) > 3 else 640
MOTION = MO.load(ROOT)
FRAMES = os.path.join(ROOT, "assets", "models", "previews", "motion_frames")
OUT = os.path.join(ROOT, "assets", "models", "previews", "dragon_motion.mp4")
VIEWS = [((-8.5, -10.5, 4.6), (0.3, 0.0, 2.2), 38),   # front three-quarter
         ((10.5, 5.5, 8.5), (0.3, 0.6, 1.8), 36)]     # high rear three-quarter: tail + both wings


def roar_weight(t):
    def ramp(a, b, x):
        return min(1.0, max(0.0, (x - a) / (b - a)))
    return ramp(3.5, 3.75, t) * (1 - ramp(5.6, 6.4, t))


bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "assets", "models", "EclipseRequiemDragon.blend"))
sc = bpy.context.scene
arm = bpy.data.objects["EclipseRig"]
height = max((o.matrix_world @ v.co).z for o in sc.objects if o.type == "MESH" for v in o.data.vertices)

sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light, sh.color_type = "STUDIO", "TEXTURE"
sh.show_cavity = True
sh.show_shadows = True
sc.render.resolution_x, sc.render.resolution_y = RES, RES * 3 // 4
sc.world = sc.world or bpy.data.worlds.new("W")
sc.world.color = (0.09, 0.1, 0.14)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera = cam
tgt = bpy.data.objects.new("T", None)
sc.collection.objects.link(tgt)
cam.constraints.new("TRACK_TO").target = tgt
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.35))

shutil.rmtree(FRAMES, ignore_errors=True)
os.makedirs(FRAMES)
n = int(SECONDS * FPS)
for f in range(n):
    t = f / FPS
    pose = MO.blend(MO.sample(MOTION, "Idle", t), MO.sample(MOTION, "Roar", t), roar_weight(t))
    MO.apply(arm, pose, height)
    for v, (loc, look, lens) in enumerate(VIEWS):
        cam.location, tgt.location, cam.data.lens = loc, look, lens
        sc.render.filepath = os.path.join(FRAMES, f"v{v}_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(FRAMES, "v0_%04d.png"),
                "-framerate", str(FPS), "-i", os.path.join(FRAMES, "v1_%04d.png"), "-filter_complex", "hstack=inputs=2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", OUT], check=True)
print("VIDEO", OUT, n, "frames")
