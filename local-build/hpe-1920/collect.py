#!/usr/bin/env python3
"""Collect compact diagnostics/firmware and a bounded, download-only cache."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

BOARDS = {
    "jg922a": ("rtl838x", "hpe_1920-8g-poe-180w"),
    "jg928a": ("rtl839x", "hpe_1920-48g-poe"),
}


def collect(board, output):
    subtarget, profile = BOARDS[board]
    output = Path(output)
    target = Path("bin/targets/realtek") / subtarget
    firmware = output / "firmware"
    firmware.mkdir(parents=True, exist_ok=True)
    for path in target.glob("*"):
        if not path.is_file():
            continue
        # Only this board's bootable images, manifests and target metadata.
        selected = profile in path.name and (
            "initramfs" in path.name or "sysupgrade" in path.name
            or path.name.endswith((".manifest", ".json"))
        )
        if selected or path.name in {"profiles.json", "version.buildinfo", "feeds.buildinfo", "config.buildinfo"}:
            shutil.copy2(path, firmware / path.name)
    logs = output / "logs"
    if Path("logs").exists():
        # Compress package build logs, never upload staging_dir/build_dir/SDK.
        shutil.make_archive(str(logs / "package-logs"), "gztar", "logs")
    cache = Path(".hpe-download-cache")
    cache.mkdir(exist_ok=True)
    for path in cache.iterdir():
        if path.is_file():
            path.unlink()
    used = 0
    count = 0
    downloads = [p for p in Path("dl").glob("*") if p.is_file() and not p.name.endswith((".hash", ".dl", ".tmp"))]
    for path in sorted(downloads, key=lambda p: p.stat().st_mtime, reverse=True):
        size = path.stat().st_size
        if used + size <= 2 * 1024**3:
            shutil.copy2(path, cache / path.name)
            used += size
            count += 1
    (output / "download-cache.json").write_text(json.dumps({"bytes": used, "files": count, "limit_bytes": 2 * 1024**3}) + "\n")
    write_checksums(output)


def write_checksums(output):
    output = Path(output)
    sums = []
    for path in sorted(output.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS" and path.name != "build.log":
            sums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(output).as_posix()}")
    (output / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    # Build log is still being written through tee; leave it out of checksums.


if __name__ == "__main__":
    if sys.argv[1] == "--checksums":
        write_checksums(sys.argv[2])
    else:
        collect(sys.argv[1], sys.argv[2])
