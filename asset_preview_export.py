# -*- coding: utf-8 -*-
"""
Render Batch - Asset 3D preview export (runs INSIDE Blender, background mode)
=============================================================================
Imports ONE FBX exactly like asset_render_core.py does (same pose frame, same texture
filtering), bakes the posed geometry and writes:

    <out>.glb   the asset for the app's 3D preview (Y-up glTF, textures embedded)
    <out>.json  {"ok": true, "kind": "object|skin", "frame": N, "points": [[x,y,z], ...]}

"points" are Blender world-space points (Z-up) on the outside of the asset: the extreme
point in 256 directions + an even sample. The app runs the same camera-fit maths as the
renderer on them, so the 3D preview frames the asset like the final render.

    blender --background --factory-startup --python asset_preview_export.py -- \
        --fbx D:/assets/Bag.fbx --out C:/Temp/RenderBatch_preview/abc123 [--kind auto] [--smooth-textures]
"""

import os
import sys
import json
import math
import argparse
import traceback

import importlib.util

# This script lives next to the Render Batch app's own Python files (_ctypes.pyd, python311.dll ...).
# Blender must never import those: its Python can be another version (Blender 5.x = Python 3.13).
# So the app folder is taken OFF sys.path and asset_render_core.py is loaded by file path.
_HERE = os.path.dirname(os.path.abspath(__file__))


def _same(a, b):
    try:
        return os.path.normcase(os.path.abspath(a or os.getcwd())) == os.path.normcase(os.path.abspath(b))
    except Exception:
        return False


sys.path[:] = [p for p in sys.path if not _same(p, _HERE)]

import bpy  # noqa: E402

_spec = importlib.util.spec_from_file_location("rb_asset_render_core", os.path.join(_HERE, "asset_render_core.py"))
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--fbx", required=True)
    p.add_argument("--out", required=True, help="output path without extension")
    p.add_argument("--kind", default="auto", choices=["auto", "object", "skin"])
    p.add_argument("--smooth-textures", action="store_true")
    return p.parse_args(argv)


def outline_points(pts, n_dirs=256, n_sample=1500):
    """Extreme points in many directions (keeps the silhouette) + an even sample."""
    if len(pts) <= n_dirs + n_sample:
        return [tuple(p) for p in pts]
    keep = set()
    try:
        import numpy as np
        arr = np.array([tuple(p) for p in pts], dtype=np.float64)
        i = np.arange(n_dirs) + 0.5
        phi = np.arccos(1 - 2 * i / n_dirs)
        theta = math.pi * (1 + 5 ** 0.5) * i
        dirs = np.stack([np.cos(theta) * np.sin(phi), np.sin(theta) * np.sin(phi), np.cos(phi)], axis=1)
        for start in range(0, len(arr), 50000):
            chunk = arr[start:start + 50000]
            dots = chunk @ dirs.T
            for idx in np.argmax(dots, axis=0):
                keep.add(int(idx) + start)
        # the per-chunk maxima are a superset of the true extremes -> reduce once more
        cand = sorted(keep)
        sub = arr[cand]
        keep = {cand[int(j)] for j in np.argmax(sub @ dirs.T, axis=0)}
    except Exception:
        # no numpy: axis extremes only
        for axis in range(3):
            keep.add(min(range(len(pts)), key=lambda k: pts[k][axis]))
            keep.add(max(range(len(pts)), key=lambda k: pts[k][axis]))
    step = max(1, len(pts) // n_sample)
    keep.update(range(0, len(pts), step))
    return [tuple(pts[k]) for k in sorted(keep)]


def bake_posed(objects):
    """Replace every renderable object by a plain mesh of its evaluated (posed) shape."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    scene = bpy.context.scene
    baked = []
    for o in objects:
        if o.type not in core.RENDERABLE or o.hide_render:
            continue
        ev = o.evaluated_get(depsgraph)
        try:
            me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=depsgraph)
        except Exception as e:
            print(f"!!! could not bake {o.name}: {e}")
            continue
        nob = bpy.data.objects.new("RBP_" + o.name, me)
        nob.matrix_world = ev.matrix_world.copy()
        scene.collection.objects.link(nob)
        baked.append(nob)
    for o in objects:
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass
    return baked


def export_glb(path):
    kw = dict(filepath=path, export_format='GLB', use_selection=False, export_apply=True,
              export_animations=False, export_yup=True, export_cameras=False, export_lights=False)
    for drop in ([], ["export_lights"], ["export_lights", "export_cameras"],
                 ["export_lights", "export_cameras", "export_animations"]):
        args = {k: v for k, v in kw.items() if k not in drop}
        try:
            bpy.ops.export_scene.gltf(**args)
            return
        except TypeError:
            continue
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB')


def fix_glb_materials(path):
    """Preview only: no accidental see-through. Blended materials with a texture alpha become
    alpha-masked (keeps cut-outs, writes depth); glass with a constant alpha < 1 stays blended.
    Every material is double-sided (FBX with flipped faces stays solid)."""
    import struct
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, _ = struct.unpack_from("<III", data, 0)
    clen, ctype = struct.unpack_from("<II", data, 12)
    js = json.loads(data[20:20 + clen].decode("utf-8"))
    rest = data[20 + clen:]
    n = 0
    for m in js.get("materials", []):
        if m.get("alphaMode") == "BLEND":
            factor = (m.get("pbrMetallicRoughness", {}).get("baseColorFactor") or [1, 1, 1, 1])[3]
            # real glass (alpha < 1 for the whole material) stays see-through; texture alpha -> cut-out
            if factor >= 0.99:
                m["alphaMode"] = "MASK"
                m.setdefault("alphaCutoff", 0.5)
        m["doubleSided"] = True
        n += 1
    nj = json.dumps(js, separators=(",", ":")).encode("utf-8")
    nj += b" " * ((4 - len(nj) % 4) % 4)
    out = struct.pack("<III", magic, ver, 12 + 8 + len(nj) + len(rest)) + struct.pack("<II", len(nj), ctype) + nj + rest
    with open(path, "wb") as f:
        f.write(out)
    return n


def main():
    args = parse_args()
    glb = args.out + ".glb"
    meta = args.out + ".json"
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    result = {"ok": False}
    try:
        core.clean_scene()
        objs = core.import_fbx(args.fbx)
        if not objs:
            raise RuntimeError("Nothing was imported from this FBX.")
        kind = core.detect_kind(args.fbx, objs, args.kind)
        frame = core.pose_frame(objs)
        bpy.context.scene.frame_set(frame)
        core.pixel_textures(objs, args.smooth_textures or kind == "skin")
        core.standard_materials(objs)
        pts = core.world_points(objs)
        if not pts:
            raise RuntimeError("The FBX has no renderable geometry.")
        points = outline_points(pts)
        baked = bake_posed(objs)
        if not baked:
            raise RuntimeError("Nothing to preview after baking the pose.")
        export_glb(glb)
        try:
            fix_glb_materials(glb)
        except Exception as e:
            print("!!! could not adjust preview materials:", e)
        result = {"ok": True, "kind": kind, "frame": frame,
                  "points": [[round(c, 5) for c in p] for p in points]}
        print(f"=== preview: {os.path.basename(args.fbx)} | {kind} | frame {frame} | "
              f"{len(points)} fit points -> {glb}")
    except Exception as e:
        traceback.print_exc()
        result = {"ok": False, "error": str(e)}
    with open(meta, "w", encoding="utf-8") as f:
        json.dump(result, f)
    if not result.get("ok"):
        sys.exit(2)


if __name__ == "__main__":
    main()
