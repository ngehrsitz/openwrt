#!/usr/bin/env python3
"""Record build-directory usage and sampled filesystem usage in bytes."""
import argparse
import datetime
import json
from pathlib import Path
import shutil
import signal
import subprocess
import threading

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=("snapshot", "monitor", "summary"))
parser.add_argument("output")
parser.add_argument("--phase", default="sample")
args = parser.parse_args()
output = Path(args.output)
output.mkdir(parents=True, exist_ok=True)


def allocated(path):
    path = Path(path)
    if not path.exists():
        return 0
    result = subprocess.run(["du", "-sx", "--block-size=1", str(path)],
                            text=True, capture_output=True, check=True)
    return int(result.stdout.split()[0])


def record(phase, directories=False):
    disk = shutil.disk_usage(Path.cwd())
    row = {
        "time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "phase": phase,
        "filesystem_total_bytes": disk.total,
        "filesystem_used_bytes": disk.used,
        "filesystem_free_bytes": disk.free,
    }
    if directories:
        row["workspace_allocated_bytes"] = allocated(Path.cwd())
        row["directories_allocated_bytes"] = {
            name: allocated(name) for name in
            (".git", "feeds", "dl", "build_dir", "staging_dir", "bin", "logs", ".hpe-download-cache")
        }
    # The main script and monitor write separate files to avoid concurrent writes.
    filename = "storage-phases.jsonl" if directories else "storage-samples.jsonl"
    with (output / filename).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, separators=(",", ":")) + "\n")


if args.mode == "snapshot":
    record(args.phase, directories=True)
elif args.mode == "monitor":
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    record("sample")
    while not stop.wait(5):
        record("sample")
    record("monitor-stop")
else:
    phases = [json.loads(line) for line in (output / "storage-phases.jsonl").read_text().splitlines()]
    sample_file = output / "storage-samples.jsonl"
    samples = [json.loads(line) for line in sample_file.read_text().splitlines()] if sample_file.exists() else []
    rows = phases + samples
    baseline = phases[0]
    maximum_used = max(row["filesystem_used_bytes"] for row in rows)
    summary = {
        "baseline": baseline,
        "final": phases[-1],
        "maximum_observed_workspace_allocated_bytes": max(row["workspace_allocated_bytes"] for row in phases),
        "maximum_observed_filesystem_used_bytes": maximum_used,
        "maximum_observed_filesystem_growth_bytes": max(0, maximum_used - baseline["filesystem_used_bytes"]),
        "minimum_observed_filesystem_free_bytes": min(row["filesystem_free_bytes"] for row in rows),
        "filesystem_sample_interval_seconds": 5,
        "limitations": [
            "Filesystem growth includes other activity on the runner; it is not exclusively build files.",
            "Workspace usage is measured at named phases, not continuously; short-lived peaks may be missed.",
        ],
    }
    (output / "storage-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    gib = 1024 ** 3
    print(f"Maximum measured workspace: {summary['maximum_observed_workspace_allocated_bytes'] / gib:.2f} GiB")
    print(f"Maximum observed filesystem growth: {summary['maximum_observed_filesystem_growth_bytes'] / gib:.2f} GiB")
    print(f"Minimum observed free space: {summary['minimum_observed_filesystem_free_bytes'] / gib:.2f} GiB")
