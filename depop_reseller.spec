# -*- mode: python ; coding: utf-8 -*-
# PyInstaller — one-folder build. From project root:
#   pyinstaller depop_reseller.spec
#
# Resolve project root: SPECPATH may point at a temp copy of this spec, so prefer cwd when valid.
import os
from pathlib import Path

block_cipher = None


def _project_root() -> Path:
    cwd = Path.cwd().resolve()
    if (cwd / "depop_reseller" / "__main__.py").is_file():
        return cwd
    spec_parent = Path(SPECPATH).resolve().parent
    if (spec_parent / "depop_reseller" / "__main__.py").is_file():
        return spec_parent
    raise RuntimeError(
        "Cannot locate depop_reseller package. Run pyinstaller from the repo root "
        f'(folder that contains the "depop_reseller" package). cwd={cwd!s} SPECPATH={SPECPATH!s}'
    )


ROOT = str(_project_root())
PKG = os.path.join(ROOT, "depop_reseller")

a = Analysis(
    [os.path.join(PKG, "__main__.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        (os.path.join(PKG, "storage", "schema.sql"), "depop_reseller/storage"),
        (os.path.join(PKG, "brands", "brand_multipliers.json"), "depop_reseller/brands"),
    ],
    hiddenimports=[
        "playwright",
        "playwright.async_api",
        "plyer.platforms.win.notification",
        "tomli",
        "yaml",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="depop_reseller",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="depop_reseller",
)
