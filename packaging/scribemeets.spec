# -*- mode: python ; coding: utf-8 -*-
"""Spec de PyInstaller para ScribeMeets (build onedir).

faster-whisper y sus dependencias nativas (av, ctranslate2, onnxruntime,
tokenizers, hf_xet) pierden binarios con la autodeteccion default de
PyInstaller -> se usa collect_all explicito para cada una. Si el build
falla con un modulo faltante, agregalo a COLLECT_ALL_PACKAGES.
"""
import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

# Icono: fuente unica de verdad es icon.png (en la raiz del repo); se genera
# packaging/icon.ico como artefacto de build (gitignored) para el .exe y,
# despues, para el instalador de Inno Setup.
ICON_PNG = os.path.join(ROOT, "icon.png")
ICON_ICO = os.path.join(SPECPATH, "icon.ico")
if os.path.exists(ICON_PNG):
    from PIL import Image
    img = Image.open(ICON_PNG).convert("RGBA")
    img.save(ICON_ICO, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
ICON = ICON_ICO if os.path.exists(ICON_ICO) else None

COLLECT_ALL_PACKAGES = (
    "av",
    "ctranslate2",
    "onnxruntime",
    "faster_whisper",
    "tokenizers",
    "huggingface_hub",
    "hf_xet",
)

datas = []
binaries = []
hiddenimports = []
for pkg in COLLECT_ALL_PACKAGES:
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

block_cipher = None

a = Analysis(
    [os.path.join(ROOT, "widget.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ScribeMeets",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="ScribeMeets",
)
