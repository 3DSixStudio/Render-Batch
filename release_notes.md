**Render Batch v1.5.0** — Asset Render: 3D preview to pick the camera angle

- The **Preview** card of Asset Render now shows the selected FBX in **3D** before you render.
  - Drag to rotate, mouse wheel to zoom (zoom is only for looking, the render keeps its automatic framing).
  - The dashed frame shows exactly what the image will contain: it uses the same camera-fit as the renderer (size, margin).
  - The first time a file is shown takes a few seconds (Blender prepares it in the background); after that it opens instantly.
- Buttons under the 3D view:
  - **Use for this file** — save the current angle for the selected file(s).
  - **Apply to ticked** — save the current angle for every ticked file.
  - **Reset view** — back to the angle saved for this file. **Default** — remove the saved angle.
- The **Angle** column (was Turn) shows *Default*, *Turn 180°* or the saved angle (e.g. *145° / 20°*).
  - Clicking the cell still flips the asset 180°; right-click for ±90°, back to default, or "use the 3D preview angle".
  - Angles are remembered per file, per folder. Turns saved with v1.4.1 are kept.
- **3D view / Last image** buttons switch the Preview card; during a render it shows the rendered images as before.
