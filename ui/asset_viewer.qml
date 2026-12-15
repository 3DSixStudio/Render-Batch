// Render Batch - Asset Render 3D preview
// Camera rig: a quaternion (qw, qx, qy, qz) orienting the camera around the asset (glTF / Y-up space).
// Mouse tumble turns it around the SCREEN axes (trackball): sideways drag spins the asset around the
// screen's vertical axis, up/down drag around the screen's horizontal axis - whatever way the asset lies.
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
                DirectionalLight { eulerRotation: Qt.vector3d(-38, 35, 0); brightness: 1.55 }
                DirectionalLight { eulerRotation: Qt.vector3d(-12, -60, 0); brightness: 0.55 }
                DirectionalLight { eulerRotation: Qt.vector3d(-45, 165, 0); brightness: 0.8 }
                DirectionalLight { eulerRotation: Qt.vector3d(50, 0, 0); brightness: 0.35 }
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
        text: "Alt+drag: rotate · Alt+Right / wheel: zoom · Middle: pan · F: frame"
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
        hoverEnabled: false
        preventStealing: true
        property real lx: 0
        property real ly: 0
        property int mode: 0            // 1 tumble, 2 dolly, 3 pan
        // tumble is locked to the direction of the first few pixels of the drag:
        // sideways -> only horizontal angle, up/down -> only height. Release to switch.
        property int axis: 0            // 0 not decided yet, 1 horizontal, 2 vertical
        property real sx: 0
        property real sy: 0
        cursorShape: mode === 1 ? Qt.ClosedHandCursor : (mode === 2 ? Qt.SizeVerCursor
                     : (mode === 3 ? Qt.SizeAllCursor : Qt.OpenHandCursor))
        onPressed: function(m) {
            root.forceActiveFocus();
            lx = m.x; ly = m.y;
            sx = m.x; sy = m.y;
            axis = 0;
            if (m.button === Qt.MiddleButton) mode = 3;
            else if (m.button === Qt.RightButton) mode = (m.modifiers & Qt.AltModifier) ? 2 : 0;
            else mode = 1;
            root.dragging = mode === 1;
        }
        onPositionChanged: function(m) {
            var dx = m.x - lx, dy = m.y - ly;
            lx = m.x; ly = m.y;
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
            if (was === 1)
                bridge.view(root.qw, root.qx, root.qy, root.qz);     // re-fit the render frame once, at the end
        }
        onCanceled: { mode = 0; root.dragging = false; bridge.view(root.qw, root.qx, root.qy, root.qz) }
        onWheel: function(w) {
            root.zoom = Math.max(0.15, Math.min(6.0, root.zoom * (w.angleDelta.y > 0 ? 0.88 : 1.0 / 0.88)));
        }
        onDoubleClicked: root.frameAll()
    }
}
