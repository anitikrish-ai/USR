"""Benchmark Engine: measures genuine build duration, binary size, startup latency, and peak RSS memory."""

from __future__ import annotations

import os
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from usr_core.config import append_benchmark_history
from usr_core.optimization_engine import OPTIMIZATION_PROFILES
from usr_core.project_manager import build_project


def _measure_single_run(binary_path: Path, cwd: Path, timeout: float = 15.0) -> dict[str, Any]:
    """Run a native binary and measure real wall-clock latency (ms) and peak RSS memory (KB) via os.wait4."""
    start = time.perf_counter()
    proc = subprocess.Popen(
        [str(binary_path)],
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
    )
    peak_rss_kb: float | None = None
    try:
        # On Linux/POSIX, wait4 captures real rusage for this specific child process
        if hasattr(os, "wait4"):
            _, status, rusage = os.wait4(proc.pid, 0)
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
            exit_code = os.waitstatus_to_exitcode(status)
            # Linux reports ru_maxrss in kilobytes; macOS reports bytes
            raw_rss = rusage.ru_maxrss
            peak_rss_kb = round(raw_rss / 1024.0, 1) if os.uname().sysname == "Darwin" else float(raw_rss)
            proc.stdout.read() if proc.stdout else None
            proc.stderr.read() if proc.stderr else None
        else:
            proc.communicate(timeout=timeout)
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
            exit_code = proc.returncode or 0
    finally:
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()

    return {
        "exit_code": exit_code,
        "duration_ms": elapsed_ms,
        "peak_rss_kb": peak_rss_kb,
    }


def benchmark_project(
    project_path: Path,
    profiles: list[str] | None = None,
    runs: int = 5,
    target: str = "linux",
) -> dict[str, Any]:
    """Compile and benchmark a Swift project across genuine optimization profiles."""
    selected = profiles or ["dev", "release", "size", "perf"]
    valid_profiles = [p for p in selected if p in OPTIMIZATION_PROFILES]
    if not valid_profiles:
        raise ValueError(f"No valid optimization profiles selected. Choose from: {list(OPTIMIZATION_PROFILES)}")

    runs = max(1, min(runs, 20))
    entries: list[dict[str, Any]] = []

    for prof in valid_profiles:
        build = build_project(project_path, target=target, profile=prof, run_after_build=False)
        item: dict[str, Any] = {
            "profile": prof,
            "profile_name": OPTIMIZATION_PROFILES[prof]["name"],
            "build_success": build["success"],
            "validation_level": build["validation_level"],
            "build_duration_ms": build["duration_ms"],
            "binary_size_bytes": build["artifact_size_bytes"],
            "artifact_path": build["artifact_path"],
            "runtime_dependencies_count": len(build["runtime_dependencies"]),
            "runs_completed": 0,
            "startup_min_ms": None,
            "startup_median_ms": None,
            "startup_mean_ms": None,
            "startup_max_ms": None,
            "peak_rss_kb_median": None,
            "notes": build["notes"],
        }

        if build["success"] and build["artifact_path"] and target == "linux":
            binary = Path(build["artifact_path"])
            if binary.exists() and os.access(binary, os.X_OK):
                latencies: list[float] = []
                rss_values: list[float] = []
                for _ in range(runs):
                    m = _measure_single_run(binary, cwd=project_path)
                    if m["exit_code"] == 0:
                        latencies.append(m["duration_ms"])
                        if m["peak_rss_kb"] is not None:
                            rss_values.append(m["peak_rss_kb"])
                if latencies:
                    item["runs_completed"] = len(latencies)
                    item["startup_min_ms"] = round(min(latencies), 3)
                    item["startup_median_ms"] = round(statistics.median(latencies), 3)
                    item["startup_mean_ms"] = round(statistics.mean(latencies), 3)
                    item["startup_max_ms"] = round(max(latencies), 3)
                    item["validation_level"] = "VERIFIED"
                if rss_values:
                    item["peak_rss_kb_median"] = round(statistics.median(rss_values), 1)
        entries.append(item)

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "project_name": project_path.name,
        "project_path": str(project_path),
        "target": target,
        "runs_per_profile": runs,
        "results": entries,
    }
    append_benchmark_history(report)
    return report
