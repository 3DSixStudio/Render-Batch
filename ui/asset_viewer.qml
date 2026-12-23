// Render Batch - Asset Render 3D preview
// Camera rig: a quaternion (qw, qx, qy, qz) orienting the camera around the asset (glTF / Y-up space).
// Mouse tumble turns it around the SCREEN axes (trackball): sideways drag spins the asset around the
// screen's vertical axis, up/down drag around the screen's horizontal axis - whatever way the asset lies.
// Rotate gizmo: rings on the model (red X, green up, blue front-back, yellow = view axis); dragging a
// ring turns the model around that axis only.
// The app converts it to azimuth / elevation / roll for asset_render_core.py.
// The app computes target + dist with the renderer's camera-fit maths and sets them here,
// so the dashed frame shows what the final image will contain (at zoom 1).
import QtQuick
import QtQuick3D
import QtQuick3D.AssetUtils

Rectangle {
    id: root
    color: "#f3f5fa"
    clip: true

    property real qw: 1
    property real qx: 0
    property real qy: 0
    property real qz: 0
    // shown in the corner; the app keeps them in sync (computed from the quaternion)
    property real yaw: angles()[0]
    property real pitch: angles()[1]
    property real roll: angles()[2]

    // ================= rotate gizmo (rings on the model, Maya colours / object axes)
    //   0 red   = turn around the model's X (left-right) axis
    //   1 green = turn around the model's up axis (turntable)
    //   2 blue  = turn around the model's front-back axis
    //   3 yellow outer ring = turn around the view axis (tilt the picture)
    property bool showGizmo: true
    property int hoverRing: -1
    property int activeRing: -1
    readonly property real gizmoPx: Math.max(40, Math.min(fw, fh) * 0.34)
    readonly property real viewRingPx: gizmoPx * 1.16
    property var ringFront: [[0, 0], [0, 0], [0, 0]]      // for the self-test
    property var gizmoCenter: [0, 0]
    readonly property var ringColors: ["#e5484d", "#30a46c", "#3e63dd", "#d4a106"]
    readonly property var gizmoKey: [qw, qx, qy, qz, target, dist, zoom, panX, panY, width, height,
                                     fh, tanV, hoverRing, activeRing, showGizmo, view.visible]
    onGizmoKeyChanged: gizmoCanvas.requestPaint()

    function vdot(a, b) { return a[0]*b[0] + a[1]*b[1] + a[2]*b[2] }
    function camBasis() {
        var q = [qw, qx, qy, qz];
        return { r: qrot(q, [1, 0, 0]), u: qrot(q, [0, 1, 0]), b: qrot(q, [0, 0, 1]) };
    }
    function center3() { return [target.x, target.y, target.z] }
    // world point (glTF space) -> [screen x, screen y, depth sign]
    function project(p, B) {
        var c = center3(), k = dist * zoom;
        var cp = [c[0] + B.r[0]*panX + B.u[0]*panY + B.b[0]*k,
                  c[1] + B.r[1]*panX + B.u[1]*panY + B.b[1]*k,
                  c[2] + B.r[2]*panX + B.u[2]*panY + B.b[2]*k];
        var rel = [p[0] - cp[0], p[1] - cp[1], p[2] - cp[2]];
        var x = vdot(rel, B.r), y = vdot(rel, B.u), z = vdot(rel, B.b);
        var d = Math.max(1e-6, -z), f = fh / (2 * tanV);
        return [view.width / 2 + x / d * f, view.height / 2 - y / d * f];
    }
    function ringAxes(i) {          // e1 x e2 = axis, so +t turns positively around the axis
        if (i === 0) return [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
        if (i === 1) return [[0, 1, 0], [0, 0, 1], [1, 0, 0]];
        return [[0, 0, 1], [1, 0, 0], [0, 1, 0]];
    }
    function ringPoint(i, t) {
        var A = ringAxes(i), c = center3(), R = gizmoPx * upp;
        var ct = Math.cos(t), st = Math.sin(t);
        return [c[0] + R*(ct*A[1][0] + st*A[2][0]), c[1] + R*(ct*A[1][1] + st*A[2][1]),
                c[2] + R*(ct*A[1][2] + st*A[2][2])];
    }
    function isFront(p, B) {
        var c = center3();
        return vdot([p[0] - c[0], p[1] - c[1], p[2] - c[2]], B.b) >= -gizmoPx * upp * 0.02;
    }
    function segDist(px, py, a, b) {
        var vx = b[0] - a[0], vy = b[1] - a[1];
        var l2 = vx*vx + vy*vy;
        var t = l2 > 0 ? Math.max(0, Math.min(1, ((px - a[0])*vx + (py - a[1])*vy) / l2)) : 0;
        var dx = a[0] + t*vx - px, dy = a[1] + t*vy - py;
        return Math.sqrt(dx*dx + dy*dy);
    }
    // -> {ring: -1..3, t: ring parameter of the grabbed point}
    function hitTest(mx, my) {
        if (!showGizmo || !view.visible) return { ring: -1, t: 0 };
        var B = camBasis(), N = 72, best = 9, res = { ring: -1, t: 0 };
        for (var i = 0; i < 3; i++) {
            var prev = null, prevFront = false;
            for (var k = 0; k <= N; k++) {
                var t = k / N * 2 * Math.PI, p = ringPoint(i, t), front = isFront(p, B), s = project(p, B);
                if (prev && front && prevFront) {
                    var d = segDist(mx, my, prev, s);
                    if (d < best) { best = d; res = { ring: i, t: t }; }
                }
                prev = s; prevFront = front;
            }
        }
        if (res.ring >= 0) return res;
        var c = project(center3(), B);
        var r = Math.sqrt((mx - c[0])*(mx - c[0]) + (my - c[1])*(my - c[1]));
        if (Math.abs(r - viewRingPx) < 8) return { ring: 3, t: 0 };
        return res;
    }
    // turn the camera around a WORLD axis through the pivot (the model appears turned by +deg)
    function turnWorld(axis, deg) {
        var h = -deg * Math.PI / 360, s = Math.sin(h);
        var q = qmul([Math.cos(h), axis[0]*s, axis[1]*s, axis[2]*s], [qw, qx, qy, qz]);
        var n = Math.sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3]);
        qw = q[0] / n; qx = q[1] / n; qy = q[2] / n; qz = q[3] / n;
    }

    function qmul(a, b) {      // [w, x, y, z]
        return [a[0]*b[0] - a[1]*b[1] - a[2]*b[2] - a[3]*b[3],
                a[0]*b[1] + a[1]*b[0] + a[2]*b[3] - a[3]*b[2],
                a[0]*b[2] - a[1]*b[3] + a[2]*b[0] + a[3]*b[1],
                a[0]*b[3] + a[1]*b[2] - a[2]*b[1] + a[3]*b[0]];
    }
    function qrot(q, v) {      // rotate vector v by quaternion q
        var p = qmul(qmul(q, [0, v[0], v[1], v[2]]), [q[0], -q[1], -q[2], -q[3]]);
        return [p[1], p[2], p[3]];
    }
    // turn the camera around its own axis (local X or Y) by deg degrees
    function turnLocal(ax, ay, az, deg) {
        var h = deg * Math.PI / 360;
        var s = Math.sin(h);
        var q = qmul([qw, qx, qy, qz], [Math.cos(h), ax * s, ay * s, az * s]);
        var n = Math.sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3]);
        qw = q[0] / n; qx = q[1] / n; qy = q[2] / n; qz = q[3] / n;
    }
    // azimuth / elevation / roll exactly like the app (Blender space: x, -z_gl, y_gl)
    function angles() {
        var q = [qw, qx, qy, qz];
        var b = qrot(q, [0, 0, 1]), u = qrot(q, [0, 1, 0]);
        var d = [b[0], -b[2], b[1]], up = [u[0], -u[2], u[1]];
        var el = Math.asin(Math.max(-1, Math.min(1, d[2]))) * 180 / Math.PI;
        var az = Math.atan2(d[0], -d[1]) * 180 / Math.PI;
        var f = [-d[0], -d[1], -d[2]];
        var r0 = [f[1], -f[0], 0];
        var ln = Math.sqrt(r0[0]*r0[0] + r0[1]*r0[1]);
        if (ln < 1e-6) r0 = [1, 0, 0]; else r0 = [r0[0] / ln, r0[1] / ln, 0];
        var u0 = [r0[1]*f[2] - r0[2]*f[1], r0[2]*f[0] - r0[0]*f[2], r0[0]*f[1] - r0[1]*f[0]];
        var roll = Math.atan2(-(up[0]*r0[0] + up[1]*r0[1] + up[2]*r0[2]),
                              up[0]*u0[0] + up[1]*u0[1] + up[2]*u0[2]) * 180 / Math.PI;
        return [az, el, roll];
    }
    property real dist: 5
    property vector3d target: Qt.vector3d(0, 0, 0)
    property real zoom: 1.0
    property real lightMult: 1.0      // "Light strength" of the Render Options
    property real panX: 0.0           // view-only pan (world units, camera space)
    property real panY: 0.0
    property bool dragging: false
    // world units per screen pixel at the pivot (for pan / frame offset)
    readonly property real upp: 2 * dist * zoom * tanV / Math.max(1, fh)
    focus: true
    Keys.onPressed: function(e) {
        if (e.key === Qt.Key_F || e.key === Qt.Key_A || e.key === Qt.Key_Home) { root.frameAll(); e.accepted = true }
    }
    function frameAll() { zoom = 1.0; panX = 0; panY = 0 }
    // target / distance are re-fitted after each rotation: glide there instead of jumping
    Behavior on dist { enabled: !root.dragging; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    Behavior on target { enabled: !root.dragging; Vector3dAnimation { duration: 220; easing.type: Easing.OutCubic } }
    property real tanV: 0.36          // tan(half vertical fov) of the render camera (full frame)
    property real frameAspect: 1.0    // image width / height
    property url source: ""
    property string message: "Select an FBX file in the list to preview it in 3D"
    property bool busy: false
    property int loadStatus: model.status

    readonly property real pad: 14
    readonly property real bottomBar: 24
    readonly property real fw: Math.max(10, Math.min(width - 2 * pad, (height - 2 * pad - bottomBar) * frameAspect))
    readonly property real fh: fw / frameAspect
    readonly property real frameScale: 1.0 / zoom

    View3D {
        id: view
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: parent.height - root.bottomBar
        visible: root.source != "" && model.status === RuntimeLoader.Success
        environment: SceneEnvironment {
            backgroundMode: SceneEnvironment.Transparent
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
        }

        Node {
            id: rig
            position: root.target
            rotation: Qt.quaternion(root.qw, root.qx, root.qy, root.qz)
            Node {
                id: pitchNode
                PerspectiveCamera {
                    id: cam
                    x: root.panX
                    y: root.panY
                    z: root.dist * root.zoom
                    fieldOfViewOrientation: PerspectiveCamera.Vertical
                    fieldOfView: 2 * Math.atan(root.tanV * view.height / Math.max(1, root.fh)) * 180 / Math.PI
                    clipNear: Math.max(root.dist * 0.002, 0.0001)
                    clipFar: root.dist * 40 + 10
                }
                // lights follow the camera like the renderer's key / fill / rim
                DirectionalLight { eulerRotation: Qt.vector3d(-38, 35, 0); brightness: 1.55 * root.lightMult }
                DirectionalLight { eulerRotation: Qt.vector3d(-12, -60, 0); brightness: 0.55 * root.lightMult }
                DirectionalLight { eulerRotation: Qt.vector3d(-45, 165, 0); brightness: 0.8 * root.lightMult }
                DirectionalLight { eulerRotation: Qt.vector3d(50, 0, 0); brightness: 0.35 * root.lightMult }
            }
        }

        RuntimeLoader {
            id: model
            source: root.source
        }
    }

    // ---- render frame (dashed border + dimmed outside)
    Item {
        id: frameBox
        visible: view.visible
        width: root.fw * root.frameScale
        height: root.fh * root.frameScale
        anchors.centerIn: parent
        anchors.horizontalCenterOffset: -root.panX / root.upp
        anchors.verticalCenterOffset: -root.bottomBar / 2 + root.panY / root.upp
    }
    Rectangle { visible: view.visible; color: "#1f121a2c"; x: 0; y: 0; width: root.width; height: Math.max(0, frameBox.y) }
    Rectangle { visible: view.visible; color: "#1f121a2c"; x: 0; y: frameBox.y + frameBox.height; width: root.width; height: Math.max(0, view.height - y) }
    Rectangle { visible: view.visible; color: "#1f121a2c"; x: 0; y: Math.max(0, frameBox.y); width: Math.max(0, frameBox.x); height: Math.min(root.height, frameBox.height) }
    Rectangle { visible: view.visible; color: "#1f121a2c"; x: frameBox.x + frameBox.width; y: Math.max(0, frameBox.y); width: Math.max(0, root.width - x); height: Math.min(root.height, frameBox.height) }
    Canvas {
        id: dash
        visible: view.visible
        x: frameBox.x - 1; y: frameBox.y - 1
        width: frameBox.width + 2; height: frameBox.height + 2
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var c = getContext("2d");
            c.reset();
            c.strokeStyle = "#5b8def";
            c.lineWidth = 1.5;
            c.setLineDash([6, 4]);
            c.strokeRect(1, 1, width - 2, height - 2);
        }
    }

    // ---- messages
    Text {
        anchors.centerIn: parent
        width: parent.width - 40
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        visible: !view.visible || root.busy
        color: "#7a8399"
        font.pixelSize: 13
        text: root.busy ? "Loading 3D preview…"
              : (root.source != "" && model.status === RuntimeLoader.Error
                 ? "Could not open the preview: " + model.errorString : root.message)
    }

    Text {
        id: angleText
        anchors.left: parent.left; anchors.bottom: parent.bottom; anchors.margins: 8
        visible: view.visible
        color: "#4a5368"
        font.pixelSize: 12
        text: "Horizontal " + Math.round(root.yaw) + "°  ·  Height " + Math.round(root.pitch) + "°"
              + (Math.abs(root.roll) >= 0.5 ? "  ·  Tilt " + Math.round(root.roll) + "°" : "")
              + ((Math.abs(root.zoom - 1) > 0.01 || root.panX !== 0 || root.panY !== 0) ? "  ·  F = frame" : "")
    }
    Text {
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 8
        anchors.left: angleText.right; anchors.leftMargin: 16
        horizontalAlignment: Text.AlignRight
        elide: Text.ElideRight
        visible: view.visible
        color: "#9aa2b4"
        font.pixelSize: 11
        text: "Drag a ring: turn on that axis · Alt+drag: rotate · Alt+Right / wheel: zoom · Middle: pan · F: frame"
    }

    // ---- rotate gizmo drawing
    Canvas {
        id: gizmoCanvas
        anchors.fill: parent
        visible: view.visible && root.showGizmo
        renderStrategy: Canvas.Cooperative
        onPaint: {
            var g = getContext("2d");
            g.reset();
            if (!visible) return;
            var B = root.camBasis(), N = 96;
            var c = root.project(root.center3(), B);
            var fronts = [];
            // soft sphere outline
            g.lineWidth = 1;
            g.strokeStyle = "rgba(40,48,64,0.35)";
            g.beginPath(); g.arc(c[0], c[1], root.gizmoPx, 0, 2 * Math.PI); g.stroke();
            // view ring
            var vr = root.hoverRing === 3 || root.activeRing === 3;
            g.lineWidth = vr ? 3 : 1.6;
            g.strokeStyle = root.ringColors[3];
            g.globalAlpha = vr ? 1.0 : 0.85;
            g.beginPath(); g.arc(c[0], c[1], root.viewRingPx, 0, 2 * Math.PI); g.stroke();
            for (var i = 0; i < 3; i++) {
                var hot = root.hoverRing === i || root.activeRing === i;
                var pts = [], front = [];
                var bestZ = -1e9, bestP = [0, 0];
                for (var k = 0; k <= N; k++) {
                    var p = root.ringPoint(i, k / N * 2 * Math.PI);
                    pts.push(root.project(p, B));
                    front.push(root.isFront(p, B));
                    var cc = root.center3();
                    var z = root.vdot([p[0] - cc[0], p[1] - cc[1], p[2] - cc[2]], B.b);
                    if (z > bestZ) { bestZ = z; bestP = pts[pts.length - 1]; }
                }
                fronts.push(bestP);
                g.strokeStyle = root.ringColors[i];
                for (var pass = 0; pass < 2; pass++) {       // back half faint, front half solid
                    g.globalAlpha = pass === 0 ? 0.22 : (hot ? 1.0 : 0.9);
                    g.lineWidth = pass === 0 ? 1.2 : (hot ? 3.5 : 2.2);
                    g.beginPath();
                    var open = false;
                    for (var j = 1; j < pts.length; j++) {
                        var f = front[j] && front[j - 1];
                        if ((pass === 1) === f) {
                            if (!open) { g.moveTo(pts[j - 1][0], pts[j - 1][1]); open = true; }
                            g.lineTo(pts[j][0], pts[j][1]);
                        } else open = false;
                    }
                    g.stroke();
                }
            }
            g.globalAlpha = 1.0;
            root.ringFront = fronts;
            root.gizmoCenter = c;
        }
    }

    // Maya-style navigation:
    //   Alt + left drag (or plain left drag)  -> tumble around the asset
    //   Alt + right drag / mouse wheel        -> dolly (view only)
    //   Alt + middle drag / middle drag       -> track / pan (view only)
    //   F, A, Home or double-click            -> frame the render again
    MouseArea {
        anchors.fill: parent
        enabled: view.visible
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        hoverEnabled: true
        preventStealing: true
        property real lx: 0
        property real ly: 0
        property int mode: 0            // 1 tumble, 2 dolly, 3 pan, 4 gizmo axis ring, 5 gizmo view ring
        property real ringT: 0          // gizmo: ring parameter of the grabbed point (follows the model)
        property real lastAng: 0
        // tumble is locked to the direction of the first few pixels of the drag:
        // sideways -> only horizontal angle, up/down -> only height. Release to switch.
        property int axis: 0            // 0 not decided yet, 1 horizontal, 2 vertical
        property real sx: 0
        property real sy: 0
        cursorShape: mode === 1 || mode >= 4 ? Qt.ClosedHandCursor : (mode === 2 ? Qt.SizeVerCursor
                     : (mode === 3 ? Qt.SizeAllCursor : (root.hoverRing >= 0 ? Qt.PointingHandCursor : Qt.OpenHandCursor)))
        onPressed: function(m) {
            root.forceActiveFocus();
            lx = m.x; ly = m.y;
            sx = m.x; sy = m.y;
            axis = 0;
            var hit = (m.button === Qt.LeftButton && !(m.modifiers & Qt.AltModifier)) ? root.hitTest(m.x, m.y)
                                                                                        : { ring: -1, t: 0 };
            if (m.button === Qt.MiddleButton) mode = 3;
            else if (m.button === Qt.RightButton) mode = (m.modifiers & Qt.AltModifier) ? 2 : 0;
            else if (hit.ring >= 0 && hit.ring < 3) { mode = 4; ringT = hit.t; root.activeRing = hit.ring }
            else if (hit.ring === 3) {
                mode = 5; root.activeRing = 3;
                var c = root.project(root.center3(), root.camBasis());
                lastAng = Math.atan2(-(m.y - c[1]), m.x - c[0]);
            }
            else mode = 1;
            root.dragging = mode === 1 || mode >= 4;
        }
        onPositionChanged: function(m) {
            if (!pressed) {                         // hover: light up the ring under the mouse
                var h = root.hitTest(m.x, m.y).ring;
                if (h !== root.hoverRing) root.hoverRing = h;
                return;
            }
            var dx = m.x - lx, dy = m.y - ly;
            lx = m.x; ly = m.y;
            if (mode === 4) {
                // drag along the ring: the grabbed point follows the mouse
                var B = root.camBasis(), eps = 0.01;
                var a = root.project(root.ringPoint(root.activeRing, ringT), B);
                var b = root.project(root.ringPoint(root.activeRing, ringT + eps), B);
                var T = [(b[0] - a[0]) / eps, (b[1] - a[1]) / eps];          // pixels per radian
                var l2 = Math.max(T[0]*T[0] + T[1]*T[1], Math.pow(root.gizmoPx * 0.3, 2));
                var dth = (dx * T[0] + dy * T[1]) / l2;
                root.turnWorld(root.ringAxes(root.activeRing)[0], dth * 180 / Math.PI);
                ringT += dth;
                return;
            }
            if (mode === 5) {
                var c = root.project(root.center3(), root.camBasis());
                var ang = Math.atan2(-(m.y - c[1]), m.x - c[0]);
                var d = ang - lastAng;
                while (d > Math.PI) d -= 2 * Math.PI;
                while (d < -Math.PI) d += 2 * Math.PI;
                lastAng = ang;
                root.turnWorld(root.camBasis().b, d * 180 / Math.PI);
                return;
            }
            if (mode === 1) {
                if (axis === 0) {
                    var tx = m.x - sx, ty = m.y - sy;
                    if (Math.abs(tx) < 6 && Math.abs(ty) < 6)
                        return;                     // not sure yet which way the drag goes
                    axis = Math.abs(tx) >= Math.abs(ty) ? 1 : 2;
                    dx = axis === 1 ? tx : 0;       // apply the movement made so far
                    dy = axis === 2 ? ty : 0;
                }
                // 0.5 degree per pixel, around the screen axes
                if (axis === 1)
                    root.turnLocal(0, 1, 0, -dx * 0.5);     // spin around the screen's vertical
                else
                    root.turnLocal(1, 0, 0, -dy * 0.5);     // tip around the screen's horizontal
            } else if (mode === 2) {
                root.zoom = Math.max(0.15, Math.min(6.0, root.zoom * Math.exp((dy - dx) * 0.006)));
            } else if (mode === 3) {
                root.panX -= dx * root.upp;
                root.panY += dy * root.upp;
            }
        }
        onReleased: function(m) {
            var was = mode;
            mode = 0;
            root.dragging = false;
            root.activeRing = -1;
            if (was === 1 || was >= 4)
                bridge.view(root.qw, root.qx, root.qy, root.qz);     // re-fit the render frame once, at the end
        }
        onExited: root.hoverRing = -1
        onCanceled: { mode = 0; root.dragging = false; root.activeRing = -1; bridge.view(root.qw, root.qx, root.qy, root.qz) }
        onWheel: function(w) {
            root.zoom = Math.max(0.15, Math.min(6.0, root.zoom * (w.angleDelta.y > 0 ? 0.88 : 1.0 / 0.88)));
        }
        onDoubleClicked: root.frameAll()
    }

    // gizmo on / off
    Rectangle {
        visible: view.visible
        anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 8
        width: gzText.implicitWidth + 16; height: 22; radius: 11
        color: root.showGizmo ? "#e8eefc" : "#ffffff"
        border.color: root.showGizmo ? "#5b8def" : "#cfd5e2"
        Text {
            id: gzText
            anchors.centerIn: parent
            font.pixelSize: 11
            color: root.showGizmo ? "#2f5bd3" : "#7a8399"
            text: root.showGizmo ? "Rings: on" : "Rings: off"
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: { root.showGizmo = !root.showGizmo; root.hoverRing = -1 }
        }
    }
}
