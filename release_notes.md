**Render Batch v1.5.2** — 3D preview fixes

- Fixed: dragging the mouse did not rotate the 3D preview (the picture never refreshed).
  The Preview card no longer uses a drop shadow, which stopped the 3D view from redrawing.
- Fixed: some assets looked see-through in the 3D preview. Transparent-style materials are shown solid
  (cut-outs are kept) and back faces are drawn, so models with flipped faces stay solid.
  Previews made by v1.5.0 / v1.5.1 are rebuilt automatically. The final render is not changed.
