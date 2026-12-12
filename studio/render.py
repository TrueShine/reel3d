"""Blender batch entry point. Runs only in a fresh --background process."""

import json
import sys
import os
import time
from pathlib import Path
import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import bell, kitchen, tabby, night, neon, cups, signs  # noqa: E402
from studio.geometry import add, col  # noqa: E402
from studio.motion import smooth  # noqa: E402


def configure(r, gpu):
    r.render.engine = "CYCLES"
    c = r.cycles
    c.device = "CPU"
    if gpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
            except TypeError:
                continue
            prefs.refresh_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                c.device = "GPU"
                print("Accelerator", backend, flush=True)
                break
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_use_gpu = c.device == "GPU"
    c.use_adaptive_sampling = False
    c.max_bounces = 5
    c.transmission_bounces = 3
    c.glossy_bounces = 2
    c.diffuse_bounces = 2
    c.sample_clamp_indirect = 3
    c.sample_clamp_direct = 12
    c.use_animated_seed = False
    c.caustics_reflective = c.caustics_refractive = False
    r.render.use_persistent_data = True
    r.render.resolution_percentage = 100
    r.render.image_settings.file_format = "PNG"
    r.render.image_settings.compression = 15
    r.render.image_settings.color_mode = "RGB"
    r.view_settings.view_transform = "AgX"
    r.view_settings.look = "AgX - Medium High Contrast"
    r.view_settings.exposure = -0.095
    r.world = bpy.data.worlds.new("Hazy sky")
    r.world.use_nodes = True
    bg = r.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = col("fdecdc")
    bg.inputs["Strength"].default_value = 0.264


def camera_at(cam, script, t):
    shots = script["shots"]
    i = max(i for i, shot in enumerate(shots) if shot["at"] <= t)
    shot = shots[i]
    end = shots[i + 1]["at"] if i + 1 < len(shots) else script["duration"]
    u = smooth(shot["at"], end, t)

    def point(prop):
        start = Vector(shot[prop])
        return start.lerp(Vector(shot.get("to", {}).get(prop, start)), u)

    width = shot["width"] * (
        1 + u * (shot.get("to", {}).get("width", shot["width"]) / shot["width"] - 1)
    )
    cam.location = point("eye")
    d = point("aim") - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = cam.data.sensor_width * d.length / width
    cam.data.dof.focus_distance = (point("focus") - cam.location).dot(d.normalized())
    cam.data.dof.aperture_fstop = shot["fstop"]


def main(job):
    if not bpy.app.background:
        raise RuntimeError("Run with Blender --background.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    r = bpy.context.scene
    configure(r, job.get("gpu", True))
    script = job["script"]
    r.cycles.samples = job["samples"]
    r.render.resolution_x = job["width"]
    r.render.resolution_y = job["height"]
    r.render.fps = job["fps"]
    if script.get("style", "neon") == "neon":
        atmosphere = night.setup()
        actor = neon.build(script.get("palette", {}))
    else:
        kitchen.setup()
        actor = tabby.build()
        atmosphere = None
    update = {"bell": bell, "cups": cups, "signs": signs}[script["scene"]].build(
        script, actor
    )
    cam = add("Portrait", bpy.data.cameras.new("Cinema"))
    r.camera = cam
    cam.data.dof.use_dof = True
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 20.25
    dest = Path(job["frames"])
    dest.mkdir(parents=True, exist_ok=True)
    for i in job["indices"]:
        t = i / job["fps"]
        start = time.monotonic()
        if atmosphere:
            atmosphere(t)
        update(t)
        camera_at(cam, script, t)
        png = dest / f"{i:05d}.png"
        part = png.with_suffix(f".{os.getpid()}.part.png")
        r.render.filepath = str(part)
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("렌더가 중단됐습니다. 완료한 프레임은 보존됩니다.")
        part.replace(png)
        print(f"Frame {i:05d} · {time.monotonic() - start:.2f}s", flush=True)


if __name__ == "__main__":
    main(
        json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    )
