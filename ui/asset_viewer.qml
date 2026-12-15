// Render Batch - Asset Render 3D preview
// Camera rig = same angles as asset_render_core.py:
//   yaw   (azimuth)   0 = looking at the front of the asset, negative = camera on its left
//   pitch (elevation) degrees above the asset
// The app computes target + dist with the renderer's camera-fit maths and sets them here,
// so the dashed frame shows what the final image will contain (at zoom 1).
import QtQuick
import QtQuick3D
import QtQuick3D.AssetUtils

Rectangle {
    id: root
    color: "#f3f5fa"
    clip: true

    property real yaw: -35
    property real pitch: 20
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
            eulerRotation.y: root.yaw
            Node {
                id: pitchNode
                eulerRotation.x: -root.pitch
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
        anchors.left: parent.left; anchors.bottom: parent.bottom; anchors.margins: 8
        visible: view.visible
        color: "#4a5368"
        font.pixelSize: 12
        text: "Horizontal " + Math.round(root.yaw) + "°  ·  Height " + Math.round(root.pitch) + "°"
              + ((Math.abs(root.zoom - 1) > 0.01 || root.panX !== 0 || root.panY !== 0) ? "  ·  F = frame" : "")
    }
    Text {
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 8
        visible: view.visible
        color: "#9aa2b4"
        font.pixelSize: 11
        text: "Alt+Left drag: rotate (sideways or up/down) · Alt+Right / wheel: zoom · Middle: pan · F: frame"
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
                // 0.5 degree per pixel, like Maya's tumble
                if (axis === 1) {
                    var y = root.yaw - dx * 0.5;
                    while (y > 180) y -= 360;
                    while (y < -180) y += 360;
                    root.yaw = y;
                } else {
                    root.pitch = Math.max(-80, Math.min(89, root.pitch + dy * 0.5));
                }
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
                bridge.angle(root.yaw, root.pitch);     // re-fit the render frame once, at the end
        }
        onCanceled: { mode = 0; root.dragging = false; bridge.angle(root.yaw, root.pitch) }
        onWheel: function(w) {
            root.zoom = Math.max(0.15, Math.min(6.0, root.zoom * (w.angleDelta.y > 0 ? 0.88 : 1.0 / 0.88)));
        }
        onDoubleClicked: root.frameAll()
    }
}
