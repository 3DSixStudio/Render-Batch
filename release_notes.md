**Render Batch v1.5.1** — fix 3D preview with Blender 5.x

- Fixed: the Asset Render 3D preview failed with *"Module use of python311.dll conflicts with this version of Python"* on Blender 5.x.
  Blender was loading the app's own Python files; the preview now keeps Blender's Python separate from the app.
- When a preview fails, the Preview shows only a short message; the full details go to the Log card.
