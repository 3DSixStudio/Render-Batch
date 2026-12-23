# -*- coding: utf-8 -*-
"""
Render Batch - Asset Render core (runs INSIDE Blender, background mode)
=======================================================================
For every FBX file: import into an empty studio scene, set up camera + lights,
fit the camera so the whole asset is inside the frame, render a PNG.

    blender --background --python asset_render_core.py --python-exit-code 1 -- \
        --jobs jobs.json --output D:/renders [--view three_quarter|front] [--gpu] ...

jobs.json = [{"key": "...", "path": "D:/assets/Boy-Loop-Idle.fbx", "name": "Boy",
              "turn": 0, "azimuth": -35.0, "elevation": 20.0}, ...]   (turn / azimuth / elevation optional)
Progress lines start with "@@SCS " (JSON), same protocol as scs_render_core.py.
"""

import bpy
import os
import sys
import json
import math
import time
import argparse
import functools
import traceback
from mathutils import Vector, Matrix

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

print = functools.partial(print, flush=True)

STUDIO_PREFIX = "RB_"
RENDERABLE = {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'CURVES', 'POINTCLOUD', 'VOLUME'}

# azimuth: degrees around Z, 0 = looking from the front (-Y) ; negative = camera on the left
VIEWS = {
    # props / blocks (eggs, items): seen a bit from above
    "object": {
        "three_quarter": {"azimuth": -35.0, "elevation": 20.0},
        "front": {"azimuth": 0.0, "elevation": 8.0},
    },
    # characters / skins: camera almost at eye level, gentle 3/4 turn
    "skin": {
        "three_quarter": {"azimuth": -22.0, "elevation": 6.0},
        "front": {"azimuth": 0.0, "elevation": 4.0},
    },
}

# (key, fill, rim, world) energies per asset kind
LIGHTS = {
    "object": {"Key": 2.6, "Fill": 0.55, "Rim": 1.4, "World": 0.45},
    "skin": {"Key": 2.2, "Fill": 0.9, "Rim": 0.9, "World": 0.6},
}


def mark(event, **data):
    data["ev"] = event
    print("@@SCS " + json.dumps(data, ensure_ascii=True))


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser(description="Render Batch - Asset Render")
    p.add_argument("--jobs", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--view", default="three_quarter", choices=["three_quarter", "front"])
    p.add_argument("--kind", default="auto", choices=["auto", "object", "skin"],
                   help="auto: skin if the FBX has an armature or '-Loop' in its name")
    p.add_argument("--elevation", type=float, default=None, help="override camera elevation (deg)")
    p.add_argument("--margin", type=float, default=6.0, help="empty border around the asset, % of frame")
    p.add_argument("--width", type=int, default=2048)
    p.add_argument("--height", type=int, default=2048)
    p.add_argument("--focal", type=float, default=50.0)
    p.add_argument("--engine", default="cycles", choices=["cycles", "eevee"])
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--light", type=float, default=1.0, help="overall light multiplier")
    p.add_argument("--opaque", action="store_true", help="white background instead of transparent")
    p.add_argument("--smooth-textures", action="store_true", help="keep linear texture filtering")
    p.add_argument("--gpu", action="store_true")
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# Scene / studio
# ---------------------------------------------------------------------------
def engine_id(name):
    items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    if name == "cycles":
        return "CYCLES"
    for cand in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if cand in items:
            return cand
    return "CYCLES"


def enable_gpu(scene):
    if scene.render.engine != 'CYCLES':
        return
    addon = bpy.context.preferences.addons.get("cycles")
    if not addon:
        print("!!! Cycles add-on preferences not found -> GPU option skipped.")
        return
    cp = addon.preferences
    for backend in ["OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"]:
        try:
            cp.compute_device_type = backend
            cp.get_devices()
            if any(d.type == backend for d in cp.devices):
                for d in cp.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = 'GPU'
                print(f"=== GPU rendering: ON ({backend}) ===")
                return
        except Exception:
            continue
    print("!!! No usable GPU found -> rendering on CPU.")


def setup_scene(args):
    scene = bpy.context.scene
    r = scene.render
    r.engine = engine_id(args.engine)
    r.resolution_x = args.width
    r.resolution_y = args.height
    r.resolution_percentage = 100
    r.film_transparent = not args.opaque
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGBA' if not args.opaque else 'RGB'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 15

    # Colour management: Standard, same as the Icon / SCS renders
    try:
        scene.display_settings.display_device = 'sRGB'
    except Exception:
        pass
    try:
        scene.view_settings.view_transform = 'Standard'
    except Exception as e:
        print(f"!!! Could not set view transform to Standard: {e}")
    try:
        scene.view_settings.look = 'None'
    except Exception:
        pass
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    print(f"=== Color management: view {scene.view_settings.view_transform} | look {scene.view_settings.look} | "
          f"display {scene.display_settings.display_device} ===")

    if r.engine == 'CYCLES':
        c = scene.cycles
        c.samples = max(1, args.samples)
        try:
            c.use_adaptive_sampling = True
            c.adaptive_threshold = 0.03
            c.use_denoising = True
        except Exception:
            pass
        c.max_bounces = 6
        c.diffuse_bounces = 3
        c.glossy_bounces = 2
        c.transmission_bounces = 4
        c.transparent_max_bounces = 8
        c.caustics_reflective = False
        c.caustics_refractive = False
        try:
            r.use_persistent_data = True
        except Exception:
            pass
        if args.gpu:
            enable_gpu(scene)
    else:
        e = scene.eevee
        try:
            e.taa_render_samples = max(1, args.samples)
        except Exception:
            pass
        for attr, val in (("use_shadows", True), ("use_raytracing", True), ("use_gtao", True)):
            try:
                setattr(e, attr, val)
            except Exception:
                pass

    # World = soft ambient fill (invisible with transparent film)
    world = bpy.data.worlds.get(STUDIO_PREFIX + "World") or bpy.data.worlds.new(STUDIO_PREFIX + "World")
    if not world.node_tree:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs[1].default_value = 0.45 * args.light
    scene.world = world

    # Camera
    cam_data = bpy.data.cameras.get(STUDIO_PREFIX + "Camera") or bpy.data.cameras.new(STUDIO_PREFIX + "Camera")
    cam_data.lens = args.focal
    cam_data.sensor_fit = 'AUTO'
    cam = bpy.data.objects.get(STUDIO_PREFIX + "Camera") or bpy.data.objects.new(STUDIO_PREFIX + "Camera", cam_data)
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam

    # Lights: key (top front-right of the camera), fill (left), rim (back top)
    lights = {}
    for name, energy, angle in (("Key", 2.6, 12.0), ("Fill", 0.55, 30.0), ("Rim", 1.4, 10.0)):
        ld = bpy.data.lights.get(STUDIO_PREFIX + name) or bpy.data.lights.new(STUDIO_PREFIX + name, 'SUN')
        ld.energy = energy * args.light
        ld.angle = math.radians(angle)
        ob = bpy.data.objects.get(STUDIO_PREFIX + name) or bpy.data.objects.new(STUDIO_PREFIX + name, ld)
        if ob.name not in scene.collection.objects:
            scene.collection.objects.link(ob)
        lights[name] = ob
    return cam, lights


def direction(azimuth_deg, elevation_deg):
    """Unit vector from the target TOWARDS the camera/light position."""
    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    # azimuth 0 -> -Y (front); positive azimuth -> +X side
    return Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()


def camera_basis(azimuth_deg, elevation_deg, roll_deg=0.0):
    """(right, up, back) of the camera. back = target -> camera. Roll turns the camera around
    its view axis (picked in the app's 3D preview for assets that lie on their side)."""
    back = direction(azimuth_deg, elevation_deg)
    fwd = -back
    right = fwd.cross(Vector((0, 0, 1)))
    if right.length < 1e-6:
        right = Vector((1, 0, 0))
    right.normalize()
    up = right.cross(fwd).normalized()
    if roll_deg:
        r = math.radians(roll_deg)
        right, up = (right * math.cos(r) + up * math.sin(r)).normalized(), \
                    (up * math.cos(r) - right * math.sin(r)).normalized()
    return right, up, back


def aim_sun(obj, from_dir):
    # A sun shines along its local -Z. from_dir points from the target to the light.
    obj.rotation_euler = from_dir.to_track_quat('Z', 'Y').to_euler()


def place_lights(lights, cam_az, cam_el, kind="object", mult=1.0, roll=0.0):
    if roll:
        # camera is rolled: keep the same studio set-up but relative to the camera
        # (as if the camera were straight at elevation 0), like the app's 3D preview
        right, up, back = camera_basis(cam_az, cam_el, roll)
        place_lights(lights, 0.0, 0.0, kind, mult)
        for name in ("Key", "Fill", "Rim"):
            # canonical light dir for a camera at az 0 / el 0 (right=X, up=Z, back=-Y)
            q = lights[name].rotation_euler.to_quaternion()
            v = q @ Vector((0, 0, 1))
            aim_sun(lights[name], (right * v.x + up * v.z - back * v.y).normalized())
        return
    if kind == "skin":
        # soft, mostly frontal light like a studio portrait
        aim_sun(lights["Key"], direction(cam_az + 30.0, 40.0))
        aim_sun(lights["Fill"], direction(cam_az - 55.0, 12.0))
        aim_sun(lights["Rim"], direction(cam_az + 170.0, 45.0))
    else:
        aim_sun(lights["Key"], direction(cam_az + 40.0, max(cam_el + 35.0, 45.0)))
        aim_sun(lights["Fill"], direction(cam_az - 70.0, 15.0))
        aim_sun(lights["Rim"], direction(cam_az + 160.0, 50.0))
    e = LIGHTS[kind]
    for name in ("Key", "Fill", "Rim"):
        lights[name].data.energy = e[name] * mult
    world = bpy.context.scene.world
    if world and world.node_tree:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[1].default_value = e["World"] * mult


def detect_kind(path, objects, forced):
    if forced in ("object", "skin"):
        return forced
    if "-loop" in os.path.basename(path).lower():
        return "skin"
    if any(o.type == 'ARMATURE' for o in objects):
        return "skin"
    return "object"


# ---------------------------------------------------------------------------
# Asset handling
# ---------------------------------------------------------------------------
def clean_scene():
    scene = bpy.context.scene
    for ob in list(bpy.data.objects):
        if not ob.name.startswith(STUDIO_PREFIX):
            bpy.data.objects.remove(ob, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.actions, bpy.data.armatures,
                 bpy.data.textures, bpy.data.curves, bpy.data.node_groups, bpy.data.cameras, bpy.data.lights):
        for block in list(coll):
            if block.users == 0 and not block.name.startswith(STUDIO_PREFIX):
                try:
                    coll.remove(block)
                except Exception:
                    pass
    try:
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    except Exception:
        pass
    scene.frame_set(1)


def import_fbx(path):
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.fbx(filepath=path, use_anim=True)
    except AttributeError:
        bpy.ops.wm.fbx_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    # Remove cameras / lights that came with the file: the studio provides them
    for o in list(new):
        if o.type in {'CAMERA', 'LIGHT', 'LIGHT_PROBE'}:
            new.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)
    return new


def pose_frame(objects):
    """First frame of the imported animation (e.g. *-Loop-Idle), else 1."""
    starts = []
    for o in objects:
        ad = o.animation_data
        if ad and ad.action:
            try:
                starts.append(int(ad.action.frame_range[0]))
            except Exception:
                pass
    return min(starts) if starts else 1


def pixel_textures(objects, smooth):
    if smooth:
        return
    seen = set()
    for o in objects:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if not m or m.name in seen or not m.node_tree:
                continue
            seen.add(m.name)
            for n in m.node_tree.nodes:
                if n.type == 'TEX_IMAGE':
                    n.interpolation = 'Closest'


# Every Principled BSDF of the asset gets the same matte look before rendering
# (Base Color / textures are kept; transparent materials keep their Alpha). Input names differ a little between Blender versions.
MATERIAL_LOOK = [
    (("Metallic",), 0.0),
    (("Roughness",), 0.8),
    (("IOR",), 1.45),
    (("Alpha",), 1.0),
    (("Thin Wall", "Thin Walled"), False),
    (("Specular IOR Level", "Specular"), 0.0),
    (("Specular Tint",), (1.0, 1.0, 1.0, 1.0)),
    (("Anisotropic", "Anisotropy"), 0.0),
    (("Anisotropic Rotation",), 0.0),
]


def _image_has_transparency(img, max_px=4_000_000):
    """True if the image really has see-through pixels (alpha < ~0.98 somewhere)."""
    try:
        if img is None or img.channels < 4:
            return False
        w, h = img.size
        if w * h == 0 or w * h > max_px:
            return w * h > max_px            # too big to scan: trust the alpha channel
        import numpy as np
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        return bool((px[3::4] < 0.98).any())
    except Exception:
        return True                           # can't tell: keep the transparency


def _alpha_source(sock):
    """What drives the Alpha input: ('value', v) | ('texture', None) | ('none', None)."""
    if not sock.is_linked:
        v = float(sock.default_value)
        return ("value", v) if v < 0.999 else ("none", None)
    link = sock.links[0]
    node = link.from_node
    # follow simple pass-through nodes (reroute / math) back to an image
    for _ in range(4):
        if node.type == 'TEX_IMAGE':
            if link.from_socket.name == "Alpha" and _image_has_transparency(node.image):
                return ("texture", None)
            return ("none", None)
        ins = [i for i in node.inputs if i.is_linked]
        if not ins:
            break
        link = ins[0].links[0]
        node = link.from_node
    return ("texture", None)                  # some other node set-up: keep it


def standard_materials(objects):
    """Metallic 0, Roughness 0.8, IOR 1.45, Thin Wall off, Multiscatter GGX,
    Specular IOR Level 0, Specular Tint white, Anisotropy 0, Anisotropic Rotation 0.
    Inputs driven by a texture/node are disconnected first so the value really applies.
    Alpha: materials that are really transparent (glass, visor: Alpha < 1, or a texture with
    see-through pixels) KEEP their transparency; everything else gets Alpha 1."""
    seen = set()
    n_bsdf = 0
    transparent = []
    for o in objects:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if not m or m.name in seen or not m.node_tree:
                continue
            seen.add(m.name)
            tree = m.node_tree
            is_clear = False
            for node in tree.nodes:
                if node.type != 'BSDF_PRINCIPLED':
                    continue
                n_bsdf += 1
                try:
                    node.distribution = 'MULTI_GGX'
                except Exception:
                    pass
                keep_alpha = False
                if "Alpha" in node.inputs:
                    keep_alpha = _alpha_source(node.inputs["Alpha"])[0] != "none"
                is_clear = is_clear or keep_alpha
                for names, value in MATERIAL_LOOK:
                    sock = next((node.inputs[nm] for nm in names if nm in node.inputs), None)
                    if sock is None or (keep_alpha and sock.name == "Alpha"):
                        continue
                    for link in list(sock.links):
                        tree.links.remove(link)
                    try:
                        if isinstance(value, tuple):
                            n = len(sock.default_value)
                            sock.default_value = value[:n]
                        else:
                            sock.default_value = value
                    except Exception as e:
                        print(f"!!! {m.name}: could not set {sock.name}: {e}")
            if is_clear:
                transparent.append(m.name)
                opts = (("surface_render_method", 'BLENDED'), ("blend_method", 'BLEND'))
            else:
                opts = (("surface_render_method", 'DITHERED'), ("blend_method", 'OPAQUE'))
            for attr, val in opts:
                try:
                    setattr(m, attr, val)
                    break
                except Exception:
                    continue
            if is_clear:
                for attr, val in (("use_backface_culling", False), ("show_transparent_back", True)):
                    try:
                        setattr(m, attr, val)
                    except Exception:
                        pass
    if transparent:
        print("    transparent material(s) kept: " + ", ".join(transparent[:8])
              + (" ..." if len(transparent) > 8 else ""))
    return len(seen), n_bsdf


def world_points(objects):
    """World-space vertices of everything that renders (with modifiers / armature pose)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objects:
        if o.type not in RENDERABLE or o.hide_render:
            continue
        ev = o.evaluated_get(depsgraph)
        mw = ev.matrix_world
        try:
            me = ev.to_mesh()
        except Exception:
            me = None
        if me is not None and len(me.vertices):
            verts = me.vertices
            step = max(1, len(verts) // 20000)
            for i in range(0, len(verts), step):
                pts.append(mw @ verts[i].co)
            ev.to_mesh_clear()
        else:
            for c in ev.bound_box:
                pts.append(mw @ Vector(c))
    return pts


def fit_camera(cam, pts, view, margin_pct, aspect):
    """Place the camera along the view direction so every point is inside the frame."""
    right, up, d_dir = camera_basis(view["azimuth"], view["elevation"], view.get("roll", 0.0))
    fwd = -d_dir                                               # camera looks along fwd

    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (lo + hi) / 2
    size = max((hi - lo).length, 1e-4)

    data = cam.data
    sensor = data.sensor_width
    # with sensor_fit AUTO the sensor covers the larger image side
    fov_big = 2 * math.atan(sensor / (2 * data.lens))
    if aspect >= 1:
        tan_h = math.tan(fov_big / 2)
        tan_v = tan_h / aspect
    else:
        tan_v = math.tan(fov_big / 2)
        tan_h = tan_v * aspect
    k = max(0.05, 1.0 - 2 * margin_pct / 100.0)
    tan_h *= k
    tan_v *= k

    target = center.copy()
    dist = size
    for _ in range(4):
        rel = [p - target for p in pts]
        need = 0.0
        for v in rel:
            x, y, z = v.dot(right), v.dot(up), v.dot(fwd)
            need = max(need, abs(x) / tan_h - z, abs(y) / tan_v - z)
        dist = max(need, size * 0.05)
        # re-centre the projected bounds
        xs, ys = [], []
        for v in rel:
            depth = dist + v.dot(fwd)
            if depth <= 1e-6:
                continue
            xs.append(v.dot(right) / depth)
            ys.append(v.dot(up) / depth)
        if not xs:
            break
        cx = (min(xs) + max(xs)) / 2
        cy = (min(ys) + max(ys)) / 2
        if abs(cx) < 1e-4 and abs(cy) < 1e-4:
            break
        target = target + right * (cx * dist) + up * (cy * dist)

    cam.location = target + d_dir * dist
    if view.get("roll", 0.0):
        cam.rotation_euler = Matrix((right, up, d_dir)).transposed().to_euler()
    else:
        cam.rotation_euler = fwd.to_track_quat('-Z', 'Y').to_euler()
    data.clip_start = max(dist * 0.001, 1e-4)
    data.clip_end = dist + size * 4
    return dist


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
# "Light strength" is how bright the IMAGE looks, not raw light energy: the screen shows brightness
# on a curve (sRGB), so 1.5x energy only looks ~1.2x brighter. energy = strength ** 2.2 makes
# 72 % look about 72 % as bright and 150 % about 1.5x as bright; 100 % is unchanged.
LIGHT_CURVE = 2.2


def light_energy(strength):
    return max(0.0, float(strength)) ** LIGHT_CURVE


def main():
    args = parse_args()
    args.light_strength = args.light
    args.light = light_energy(args.light)
    with open(args.jobs, "r", encoding="utf-8") as f:
        jobs = json.load(f)
    out_dir = os.path.abspath(args.output)
    os.makedirs(out_dir, exist_ok=True)

    clean_scene()
    cam, lights = setup_scene(args)
    scene = bpy.context.scene
    aspect = args.width / float(args.height)

    total = len(jobs)
    print(f"=== Asset Render: {total} file(s) | view {args.view} | type {args.kind} | "
          f"{args.width}x{args.height} | engine {scene.render.engine} ===")
    mark("total", total=total)

    ok = fail = 0
    t0 = time.time()
    for i, job in enumerate(jobs, 1):
        out_path = os.path.join(out_dir, job["name"] + ".png")
        mark("item", i=i, total=total, key=job["key"], label=job["name"],
             collection=os.path.basename(job["path"]), res=[args.width, args.height], frame=1, path=out_path)
        start = time.time()
        try:
            clean_scene()
            print(f"\n--- [{i}/{total}] {os.path.basename(job['path'])} -> {job['name']}.png")
            objs = import_fbx(job["path"])
            if not objs:
                raise RuntimeError("Nothing was imported from this FBX.")
            kind = detect_kind(job["path"], objs, args.kind)
            view = dict(VIEWS[kind][args.view])
            if args.elevation is not None:
                view["elevation"] = args.elevation
            # "turn": the asset faces the wrong way in its FBX (e.g. a backpack showing its straps).
            # Turning the asset by T around Z == moving camera + lights by -T, so the rig/animation
            # in the file is never touched.
            # an angle picked in the app's 3D preview replaces the preset for this file
            if job.get("azimuth") is not None and job.get("elevation") is not None:
                view["azimuth"] = float(job["azimuth"])
                view["elevation"] = float(job["elevation"])
                view["roll"] = float(job.get("roll", 0.0) or 0.0)
            turn = int(job.get("turn", 0) or 0) % 360
            if turn:
                view["azimuth"] = view["azimuth"] - turn
            place_lights(lights, view["azimuth"], view["elevation"], kind, args.light, view.get("roll", 0.0))
            frame = pose_frame(objs)
            scene.frame_set(frame)
            # skins use smooth (linear) textures; sharp pixels are for voxel props
            pixel_textures(objs, args.smooth_textures or kind == "skin")
            n_mat, n_bsdf = standard_materials(objs)
            pts = world_points(objs)
            if not pts:
                raise RuntimeError("The FBX has no renderable geometry.")
            dist = fit_camera(cam, pts, view, args.margin, aspect)
            n_mesh = sum(1 for o in objs if o.type in RENDERABLE)
            turn_txt = f", turned {turn}°" if turn else ""
            print(f"    {kind}: {len(objs)} object(s), {n_mesh} renderable, frame {frame}, "
                  f"camera {view['azimuth']:.0f}°/{view['elevation']:.0f}°"
                  f"{'/roll %.0f°' % view['roll'] if view.get('roll') else ''}{turn_txt}, distance {dist:.3f}, "
                  f"{n_mat} material(s) set to the standard look")
            scene.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            sec = time.time() - start
            ok += 1
            print(f"    [DONE] {sec:.1f}s -> {out_path}")
            mark("done", i=i, key=job["key"], path=out_path, sec=round(sec, 1))
        except Exception as e:
            fail += 1
            print(f"!!! ERROR on {job['path']}: {e}")
            traceback.print_exc()
            mark("error", i=i, key=job["key"], msg=str(e))

    sec = time.time() - t0
    m, s = divmod(sec, 60)
    print(f"\n=== FINISHED | {ok} OK, {fail} failed | Total: {int(m)} min {s:.1f} s ===")
    mark("finish", ok=ok, fail=fail, total=total, sec=round(sec, 1))
    if fail:
        sys.exit(2)


if __name__ == "__main__":
    main()
