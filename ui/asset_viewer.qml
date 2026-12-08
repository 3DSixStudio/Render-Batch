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
        anchors.verticalCenterOffset: -root.bottomBar / 2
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
              + (Math.abs(root.zoom - 1) > 0.01 ? "  ·  zoom (view only)" : "")
    }
    Text {
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 8
        visible: view.visible
        color: "#9aa2b4"
        font.pixelSize: 11
        text: "Drag to rotate · wheel to zoom"
    }

    MouseArea {
        anchors.fill: parent
        enabled: view.visible
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        property real lx: 0
        property real ly: 0
        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        onPressed: function(m) { lx = m.x; ly = m.y }
        onPositionChanged: function(m) {
            var y = root.yaw - (m.x - lx) * 0.45;
            while (y > 180) y -= 360;
            while (y < -180) y += 360;
            root.yaw = y;
            root.pitch = Math.max(-80, Math.min(89, root.pitch + (m.y - ly) * 0.35));
            lx = m.x; ly = m.y;
            bridge.angle(root.yaw, root.pitch);
        }
        onWheel: function(w) {
            root.zoom = Math.max(0.2, Math.min(5.0, root.zoom * (w.angleDelta.y > 0 ? 0.9 : 1.1)));
        }
        onDoubleClicked: root.zoom = 1.0
    }
}
