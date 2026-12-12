"""Security validation, path confinement, checksum verification, and safe subprocess execution."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Sequence
from urllib.parse import urlparse

PROJECT_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
SAFE_ARG_RE = re.compile(r"^[A-Za-z0-9._/:=@+,~-]+$")
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")

ALLOWED_SDK_HOSTS = frozenset(
    {
        "download.swift.org",
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
        "dl.google.com",
    }
)


class SecurityValidationError(ValueError):
    """Raised when user-supplied paths, arguments, or URLs fail security checks."""


def validate_project_name(name: str) -> str:
    if not isinstance(name, str) or not PROJECT_NAME_RE.match(name):
        raise SecurityValidationError(
            "Invalid project name. Must start with a letter and contain only letters, digits, '-' or '_' (max 64 chars)."
        )
    return name


def validate_safe_token(value: str, label: str = "argument") -> str:
    if not isinstance(value, str) or not value or len(value) > 256:
        raise SecurityValidationError(f"Invalid {label}: empty or exceeds maximum length.")
    if "\x00" in value or any(ord(c) < 32 for c in value):
        raise SecurityValidationError(f"Invalid {label}: contains control characters.")
    if not SAFE_ARG_RE.match(value):
        raise SecurityValidationError(f"Invalid {label}: contains disallowed characters ({value!r}).")
    return value


def confine_path(target_path: str | Path, allowed_roots: Sequence[str | Path]) -> Path:
    """Resolve target_path and guarantee it lies within one of allowed_roots."""
    if not target_path:
        raise SecurityValidationError("Path cannot be empty.")
    raw = str(target_path)
    if "\x00" in raw:
        raise SecurityValidationError("Path contains null byte.")

    resolved = Path(os.path.realpath(os.path.abspath(raw)))
    for root in allowed_roots:
        root_resolved = Path(os.path.realpath(os.path.abspath(str(root))))
        if resolved == root_resolved:
            return resolved
        prefix = str(root_resolved)
        if not prefix.endswith(os.sep):
            prefix += os.sep
        if str(resolved).startswith(prefix):
            return resolved

    raise SecurityValidationError(
        f"Path '{target_path}' resolves outside permitted workspace directories."
    )


def validate_download_url(url: str) -> str:
    """Restrict SDK downloads to HTTPS on verified official upstream hosts."""
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise SecurityValidationError("SDK download URLs must use HTTPS.")
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_SDK_HOSTS:
        raise SecurityValidationError(
            f"Host '{host}' is not in the verified official SDK host allowlist: {sorted(ALLOWED_SDK_HOSTS)}"
        )
    return url


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256(file_path: Path, expected_checksum: str) -> tuple[bool, str]:
    if not SHA256_RE.match(expected_checksum.strip()):
        raise SecurityValidationError("Expected checksum must be a valid 64-character SHA-256 hex digest.")
    actual = compute_sha256(file_path)
    return actual.lower() == expected_checksum.strip().lower(), actual


def run_command_safe(
    argv: Sequence[str],
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 180.0,
) -> dict[str, object]:
    """Execute a subprocess safely without invoking a shell (shell=False)."""
    if not argv or not all(isinstance(a, str) and "\x00" not in a for a in argv):
        raise SecurityValidationError("Command argv must be a non-empty list of valid strings.")

    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    start = time.perf_counter()
    try:
        proc = subprocess.run(
            list(argv),
            cwd=str(cwd) if cwd else None,
            env=merged_env,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "duration_ms": duration_ms,
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "ok": False,
            "exit_code": 124,
            "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
            "stderr": f"Command timed out after {timeout}s.",
            "duration_ms": duration_ms,
            "timed_out": True,
        }
    except FileNotFoundError as exc:
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "ok": False,
            "exit_code": 127,
            "stdout": "",
            "stderr": f"Executable not found: {exc.filename or argv[0]}",
            "duration_ms": duration_ms,
            "timed_out": False,
        }
    except KeyboardInterrupt:
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "ok": False,
            "exit_code": 130,
            "stdout": "",
            "stderr": "Build interrupted safely by user.",
            "duration_ms": duration_ms,
            "timed_out": False,
        }
