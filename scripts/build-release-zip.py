#!/usr/bin/env python3
"""Build a clean, reproducible release ZIP archive for Universal Swift Runtime (USR)."""

from __future__ import annotations

import hashlib
import json
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "dist-release"
OUT_ZIP = OUT_DIR / "usr-release-v1.0.0.zip"

EXCLUDE_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "dist-release",
    ".build",
    ".usr",
    ".playwright-cli",
    "__pycache__",
    ".pytest_cache",
    ".aistudio",
}
EXCLUDE_FILES = {".DS_Store"}


def should_include(rel_path: Path) -> bool:
    for part in rel_path.parts:
        if part in EXCLUDE_DIRS:
            return False
    if rel_path.name in EXCLUDE_FILES or rel_path.suffix in {".pyc", ".bc", ".o"}:
        return False
    # Exclude ephemeral test projects under projects/ and pasted chat attachments
    if len(rel_path.parts) >= 2 and rel_path.parts[0] == "projects":
        return False
    if len(rel_path.parts) >= 3 and rel_path.parts[:3] == ("public", "assets", "aistudio"):
        return False
    return True


def build_release_zip() -> dict[str, object]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    files_added: list[str] = []

    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if not should_include(rel):
                continue
            arcname = f"usr-v1.0.0/{rel.as_posix()}"
            # Deterministic timestamp for reproducible ZIP builds
            info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = os.stat(path).st_mode & 0o777
            info.external_attr = mode << 16
            zf.writestr(info, path.read_bytes())
            files_added.append(arcname)

    sha256 = hashlib.sha256(OUT_ZIP.read_bytes()).hexdigest()
    sha256_file = OUT_DIR / "usr-release-v1.0.0.zip.sha256"
    sha256_file.write_text(f"{sha256}  {OUT_ZIP.name}\n", encoding="utf-8")
    manifest = {
        "release": "usr-release-v1.0.0.zip",
        "path": str(OUT_ZIP),
        "checksum_file": str(sha256_file),
        "file_count": len(files_added),
        "size_bytes": OUT_ZIP.stat().st_size,
        "sha256": sha256,
    }
    (OUT_DIR / "usr-release-v1.0.0.sha256.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))
    return manifest


if __name__ == "__main__":
    build_release_zip()
