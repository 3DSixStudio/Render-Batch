**Render Batch v1.5.7** — Asset Render: glass stays transparent

- Materials that are really transparent now **keep their transparency** in the render (and in the 3D preview):
  - glass / visors with **Alpha below 1**;
  - textures with **see-through pixels** (cut-outs, decals) keep their alpha texture.
- Everything else still gets the standard look with Alpha 1 (a texture alpha that is fully opaque is still disconnected,
  so nothing becomes see-through by accident).
- The Log lists the transparent materials that were kept for each asset.
- With a transparent background, glass gives semi-transparent pixels in the PNG.
