"""Persistent configuration and build/benchmark history storage for USR."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(os.environ.get("USR_WORKSPACE_ROOT", Path(__file__).resolve().parent.parent))
USR_STATE_DIR = Path(os.environ.get("USR_HOME", WORKSPACE_ROOT / ".usr"))
CONFIG_PATH = USR_STATE_DIR / "config.json"
HISTORY_PATH = USR_STATE_DIR / "history.json"
BENCHMARK_HISTORY_PATH = USR_STATE_DIR / "benchmarks.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "preferred_swift_path": "",
    "build_cache_dir": str(USR_STATE_DIR / "cache"),
    "sdk_locations": {
        "android_ndk": os.environ.get("ANDROID_NDK_HOME", ""),
        "swift_sdks": str(Path.home() / ".swiftpm" / "swift-sdks"),
        "windows_sdk": "",
    },
    "default_optimization_profile": "balanced",
    "diagnostic_verbosity": "standard",
    "parallel_jobs": os.cpu_count() or 2,
    "auto_strip_size_profile": True,
    "max_history_entries": 50,
}


def ensure_state_dir() -> Path:
    USR_STATE_DIR.mkdir(parents=True, exist_ok=True)
    return USR_STATE_DIR


def load_config() -> dict[str, Any]:
    ensure_state_dir()
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        for key, value in data.items():
            if key == "sdk_locations" and isinstance(value, dict):
                merged["sdk_locations"].update(value)
            elif key in merged:
                merged[key] = value
        return merged
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    ensure_state_dir()
    current = load_config() if CONFIG_PATH.exists() else json.loads(json.dumps(DEFAULT_CONFIG))
    allowed_profiles = {"dev", "balanced", "release", "size", "perf"}
    allowed_verbosity = {"compact", "standard", "verbose"}

    if "preferred_swift_path" in updates and isinstance(updates["preferred_swift_path"], str):
        current["preferred_swift_path"] = updates["preferred_swift_path"].strip()
    if "build_cache_dir" in updates and isinstance(updates["build_cache_dir"], str) and updates["build_cache_dir"].strip():
        current["build_cache_dir"] = updates["build_cache_dir"].strip()
    if "sdk_locations" in updates and isinstance(updates["sdk_locations"], dict):
        for sdk_key in ("android_ndk", "swift_sdks", "windows_sdk"):
            if sdk_key in updates["sdk_locations"] and isinstance(updates["sdk_locations"][sdk_key], str):
                current["sdk_locations"][sdk_key] = updates["sdk_locations"][sdk_key].strip()
    if "default_optimization_profile" in updates and updates["default_optimization_profile"] in allowed_profiles:
        current["default_optimization_profile"] = updates["default_optimization_profile"]
    if "diagnostic_verbosity" in updates and updates["diagnostic_verbosity"] in allowed_verbosity:
        current["diagnostic_verbosity"] = updates["diagnostic_verbosity"]
    if "parallel_jobs" in updates:
        try:
            jobs = int(updates["parallel_jobs"])
            if 1 <= jobs <= 64:
                current["parallel_jobs"] = jobs
        except (TypeError, ValueError):
            pass
    if "auto_strip_size_profile" in updates:
        current["auto_strip_size_profile"] = bool(updates["auto_strip_size_profile"])

    CONFIG_PATH.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    return current


def load_build_history() -> list[dict[str, Any]]:
    ensure_state_dir()
    if not HISTORY_PATH.exists():
        return []
    try:
        data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def append_build_history(entry: dict[str, Any]) -> None:
    ensure_state_dir()
    cfg = load_config()
    limit = int(cfg.get("max_history_entries", 50))
    history = load_build_history()
    history.insert(0, entry)
    history = history[:limit]
    HISTORY_PATH.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")


def load_benchmark_history() -> list[dict[str, Any]]:
    ensure_state_dir()
    if not BENCHMARK_HISTORY_PATH.exists():
        return []
    try:
        data = json.loads(BENCHMARK_HISTORY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def append_benchmark_history(entry: dict[str, Any]) -> None:
    ensure_state_dir()
    history = load_benchmark_history()
    history.insert(0, entry)
    history = history[:30]
    BENCHMARK_HISTORY_PATH.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")
