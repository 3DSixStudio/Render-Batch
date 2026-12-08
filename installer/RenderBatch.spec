# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Render Batch (onedir). Build:  pyinstaller installer/RenderBatch.spec --noconfirm
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas = [
    (os.path.join(ROOT, "scs_render_core.py"), "."),
    (os.path.join(ROOT, "asset_render_core.py"), "."),
    (os.path.join(ROOT, "asset_preview_export.py"), "."),
    (os.path.join(ROOT, "version.txt"), "."),
    (os.path.join(ROOT, "release_notes.md"), "."),
    (os.path.join(ROOT, "ui"), "ui"),
]

# Qt modules the app never uses - keeps the installer small
# (QtQml / QtQuick / QtQuick3D / QtOpenGL / QtNetwork are needed by the Asset Render 3D preview)
excludes = [
    "tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender",
    "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSensors", "PySide6.QtSerialPort",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
]

# Qt Quick 3D loads .glb files through the "assimp" asset-importer plugin: ship it explicitly
binaries = []
try:
    import PySide6
    _ai = os.path.join(os.path.dirname(PySide6.__file__), "plugins", "assetimporters")
    if os.path.isdir(_ai):
        binaries += [(os.path.join(_ai, f), os.path.join("PySide6", "plugins", "assetimporters"))
                     for f in os.listdir(_ai) if f.lower().endswith(".dll")]
    print("assetimporters:", binaries)
except Exception as _e:
    print("!!! assetimporters plugin not found:", _e)

a = Analysis(
    [os.path.join(ROOT, "scs_batch_render_app.py")],
    pathex=[ROOT],
    datas=datas,
    binaries=binaries,
    hiddenimports=["blender_finder", "updater", "PySide6.QtSvg", "PySide6.QtQml", "PySide6.QtQuick",
                   "PySide6.QtQuickWidgets", "PySide6.QtQuick3D"],
    excludes=excludes,
    noarchive=False,
)
# ---- prune: the QML hook ships every Qt Quick module (WebEngine alone is ~200 MB).
# Keep only what the 3D preview needs: QtQml, core QtQuick and QtQuick3D.
import re
_DROP = re.compile(r"WebEngine|WebView|WebChannel|WebSockets|Qt6Pdf|QtPdf|QuickControls2|QuickDialogs2|"
                   r"QuickTemplates2|Qt6Graphs|LabsStyleKit|Quick3DPhysics|Quick3DXr|SpatialAudio|Multimedia|"
                   r"Positioning|Location|Charts|DataVisualization|VirtualKeyboard|Sensors|Scxml|StateMachine|"
                   r"Qt6Test|QuickTest|RemoteObjects|Designer|Qt6Help|Qt6Sql|Bluetooth|Nfc|SerialPort|SerialBus|"
                   r"TextToSpeech|Qt63D|Qt3D|Quick3DPhysics|QtQuickEffectMaker|Qt6Lottie|LabsLottie", re.I)
_QML_KEEP_DIRS = ("QtQml/", "QtQuick3D/")
_QML_DROP_SUB = ("QtQuick3D/Physics", "QtQuick3D/Xr", "QtQuick3D/SpatialAudio", "QtQuick3D/Particles3D",
                 "QtQuick3D/ParticleEffects", "QtQuick3D/Effects", "QtQuick3D/Helpers")


def _keep(dest):
    d = dest.replace("\\", "/")
    if _DROP.search(os.path.basename(d)) or _DROP.search(d):
        return False
    i = d.find("PySide6/qml/")
    if i < 0:
        return True
    rest = d[i + len("PySide6/qml/"):]
    if "/" not in rest:
        return True
    if rest.startswith("QtQuick/"):
        return rest.count("/") == 1 or rest.startswith(("QtQuick/Window/", "QtQuick/Shapes/"))
    if rest.startswith(_QML_DROP_SUB):
        return False
    return rest.startswith(_QML_KEEP_DIRS)


_before = len(a.binaries) + len(a.datas)
a.binaries = [b for b in a.binaries if _keep(b[0])]
a.datas = [d for d in a.datas if _keep(d[0])]
print(f"pruned {_before - len(a.binaries) - len(a.datas)} Qt files")

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RenderBatch",
    icon=os.path.join(ROOT, "icon.ico"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="RenderBatch", upx=False)
