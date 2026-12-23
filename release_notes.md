**Render Batch v1.6.0** — rotate rings on the model + skin folders tick only -Loop-Idle

**3D preview: rotate gizmo**
- Rings on the model, Maya colours, following the model's own axes:
  - **green** — turn around the model's up axis (turntable);
  - **red** — tip the model towards / away from you;
  - **blue** — lean the model left / right;
  - **yellow outer ring** — tilt the whole picture (view axis).
- Drag a ring: the model turns around that axis only; the grabbed point follows the mouse.
  The ring under the mouse lights up before you click.
- Drag inside the rings (not on one): free rotation as before. Alt + drag, zoom, pan and F work as before.
- **Rings: on / off** button in the top-right corner of the 3D view.

**Asset Render: skin folders**
- When a scanned folder contains files named **-Loop-Idle** (Asset type Auto or Skin), only those are
  **ticked**; every other file (-Loop-Walk, -Once-Jump, …) is **unticked**. Asset type Object ticks everything as before.
- Ticks you change by hand are remembered for that folder.
- The -Loop-Idle file gets the plain image name (Boy-Loop-Idle → Boy.png), other files of the same character Boy_2…
- The count under the list shows how many -Loop-Idle files are ticked.
