# PyInstaller spec for Windows x64
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

hidden = collect_submodules("sounddevice")
datas = collect_data_files("sounddevice")

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="AwaveSQ",
    debug=False, bootloader_ignore_signals=False, strip=False,
    upx=True, console=False, disable_windowed_traceback=False,
    argv_emulation=False, target_arch=None, codesign_identity=None,
    entitlements_file=None, icon="assets/AwaveSQ.ico",
)
coll = COLLECT(
    exe, a.binaries, a.datas, strip=False, upx=True,
    upx_exclude=[], name="AwaveSQ",
)
