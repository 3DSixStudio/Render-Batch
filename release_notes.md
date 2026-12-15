**Render Batch v1.5.6** — Asset Render: one standard material look

- Every material of every asset is set to the same matte look before rendering (and in the 3D preview):
  - Metallic **0**, Roughness **0.8**, IOR **1.45**, Alpha **1**, Thin Wall **off**
  - Specular: **Multiscatter GGX**, IOR Level **0**, Tint **white**, Anisotropy **0**, Anisotropic Rotation **0**
- Base Color and textures are kept. If one of these inputs was driven by a texture or node, it is disconnected
  so the value really applies (so nothing is transparent any more).
- The Log shows how many materials were set for each asset. The FBX files are not changed.
