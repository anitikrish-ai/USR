"""Core data models and enums for Universal Swift Runtime (USR)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class CompatibilityStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    REQUIRES_ADAPTER = "REQUIRES_ADAPTER"
    UNSUPPORTED = "UNSUPPORTED"
    NOT_VERIFIED = "NOT_VERIFIED"


class ValidationLevel(str, Enum):
    STATIC_CHECKED = "STATIC_CHECKED"
    BUILD_PLANNED = "BUILD_PLANNED"
    COMPILED = "COMPILED"
    EXECUTED = "EXECUTED"
    VERIFIED = "VERIFIED"


@dataclass
class CompilerDiagnostic:
    severity: str  # error | warning | note
    message: str
    file: str = ""
    line: int = 0
    column: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SwiftToolchainInfo:
    path: str
    swiftc_path: str
    version: str
    raw_version_output: str
    default_target_triple: str
    clang_path: str | None = None
    lld_path: str | None = None
    strip_path: str | None = None
    source: str = "PATH"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BuildPlan:
    project_name: str
    project_path: str
    target: str
    architecture: str
    target_triple: str
    profile: str
    command: list[str]
    scratch_path: str
    expected_artifact_dir: str
    executable_on_host: bool
    can_compile_on_host: bool
    missing_prerequisites: list[str] = field(default_factory=list)
    flags_applied: list[str] = field(default_factory=list)
    linker_mode: str = "dynamic"
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BuildResult:
    build_id: str
    timestamp: str
    project_name: str
    project_path: str
    target: str
    architecture: str
    target_triple: str
    profile: str
    validation_level: str
    success: bool
    exit_code: int
    duration_ms: float
    command: list[str]
    stdout: str
    stderr: str
    diagnostics: list[dict[str, Any]] = field(default_factory=list)
    artifact_path: str | None = None
    artifact_size_bytes: int | None = None
    runtime_dependencies: list[str] = field(default_factory=list)
    execution_output: str | None = None
    execution_exit_code: int | None = None
    execution_duration_ms: float | None = None
    missing_prerequisites: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CompatibilityFinding:
    file: str
    line: int
    symbol: str
    category: str
    status: str
    affected_targets: list[str]
    guarded_by_conditional: bool
    message: str
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
