**Render Batch v1.5.5** — 3D preview rotates with the screen (works for assets lying on their side)

- **Alt + left drag** now turns the asset around the **screen** axes:
  - drag **sideways** → the asset spins left / right around the screen's vertical axis;
  - drag **up / down** → it tips towards / away from you around the screen's horizontal axis.
  - It works the same whatever way the asset lies in the FBX (no more "pendulum" swing when an asset lies down).
  - The drag is still locked to the direction you start in; release and drag again to switch.
- The camera can now be **tilted** (roll). The angle in the corner shows *Tilt* when it is used, and the
  Angle column shows it as a third number (e.g. *-61° / -80° / 35°*). The render uses the same tilt,
  so the image matches the 3D preview. Lights follow the camera when it is tilted.
- Angles saved before keep working (tilt 0).
