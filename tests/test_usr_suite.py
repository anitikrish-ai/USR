"""Comprehensive automated test suite for Universal Swift Runtime (USR)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from usr_core.compatibility_engine import analyze_project, analyze_swift_source_text
from usr_core.compiler_manager import discover_swift_toolchains, parse_compiler_diagnostics
from usr_core.package_manager import inspect_package_manifest, resolve_dependencies
from usr_core.platform_bridge import create_build_plan, get_targets_overview
from usr_core.project_manager import (
    build_project,
    clean_project,
    init_project,
    package_project_artifact,
    run_swift_tests,
)
from usr_core.runtime_manager import inspect_binary_runtime
from usr_core.sdk_manager import list_installed_swift_sdks


def run_cli(*args: str, env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["USR_WORKSPACE_ROOT"] = str(ROOT)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "usr_core.cli", *args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=240,
        shell=False,
    )


class TestUSRCoreAndCLI(unittest.TestCase):
    def test_01_cli_doctor_and_info(self) -> None:
        doc = run_cli("--json", "doctor")
        data = json.loads(doc.stdout)
        self.assertIn("host", data)
        self.assertIn("checks", data)
        self.assertEqual(data["host"]["os"], "linux")

        info = run_cli("--json", "info")
        self.assertEqual(info.returncode, 0)
        info_data = json.loads(info.stdout)
        self.assertGreaterEqual(len(info_data["projects"]), 3)
        self.assertEqual(len(info_data["optimization_profiles"]), 5)

    def test_02_compiler_and_sdk_discovery(self) -> None:
        toolchains = discover_swift_toolchains()
        self.assertGreaterEqual(len(toolchains), 1, "Expected official Swift 6.0.3 toolchain to be discovered")
        self.assertTrue(toolchains[0].version.startswith("6."))
        self.assertTrue(Path(toolchains[0].path).exists())

        # Also verify missing-toolchain mode behaves honestly
        no_tc = discover_swift_toolchains(disable_discovery=True)
        self.assertEqual(no_tc, [])

        sdks = list_installed_swift_sdks()
        self.assertTrue(sdks["swift_toolchain_installed"])
        self.assertGreaterEqual(len(sdks["catalog"]), 5)

    def test_03_targets_and_honest_cross_platform_plans(self) -> None:
        targets = get_targets_overview()
        by_id = {t["id"]: t for t in targets}
        self.assertTrue(by_id["linux"]["can_compile_on_host"])
        self.assertTrue(by_id["linux"]["can_execute_on_host"])
        # Apple/Windows/Android/Wasm must honestly report unavailable on Linux without external SDKs
        self.assertFalse(by_id["macos"]["can_compile_on_host"])
        self.assertFalse(by_id["windows"]["can_compile_on_host"])
        self.assertFalse(by_id["android"]["can_compile_on_host"])

        # Planning an Android build must produce exact triple & missing prerequisites without faking success
        plan = create_build_plan(
            project_name="USRCoreShowcase",
            project_path=ROOT / "samples" / "USRCoreShowcase",
            target="android",
            arch="aarch64",
            profile="release",
            android_api_level=29,
        )
        self.assertEqual(plan.target_triple, "aarch64-unknown-linux-android29")
        self.assertFalse(plan.can_compile_on_host)
        self.assertGreater(len(plan.missing_prerequisites), 0)

    def test_04_compatibility_analysis_accuracy(self) -> None:
        legacy_report = analyze_project(ROOT / "samples" / "AppleLegacyAuditSample")
        self.assertEqual(legacy_report["validation_level"], "STATIC_CHECKED")
        self.assertEqual(legacy_report["target_compatibility"]["linux"]["status"], "UNSUPPORTED")
        self.assertEqual(legacy_report["target_compatibility"]["android"]["status"], "UNSUPPORTED")
        # macOS should be PARTIALLY_SUPPORTED (UIKit partial) — not falsely promoted to UNSUPPORTED
        self.assertEqual(legacy_report["target_compatibility"]["macos"]["status"], "PARTIALLY_SUPPORTED")
        symbols = {f["symbol"] for f in legacy_report["findings"]}
        self.assertIn("import SwiftUI", symbols)
        self.assertIn("import UIKit", symbols)
        self.assertIn("import Combine", symbols)
        self.assertIn("import CoreData", symbols)
        self.assertIn("import Darwin", symbols)
        self.assertIn("@objc attribute", symbols)

        # Conditional #if canImport(Darwin) must downgrade UNSUPPORTED to REQUIRES_ADAPTER
        guarded = analyze_swift_source_text("#if canImport(Darwin)\nimport Darwin\n#endif\n")
        self.assertEqual(guarded["findings"][0]["status"], "REQUIRES_ADAPTER")
        self.assertTrue(guarded["findings"][0]["guarded_by_conditional"])

    def test_05_project_generation_build_execute_verify_and_package(self) -> None:
        tmp_dir = Path(tempfile.mkdtemp(prefix="usr_proj_test_", dir=str(ROOT / "projects")))
        try:
            proj_name = "UnitTestApp"
            res = init_project(proj_name, parent_dir=tmp_dir, template="executable")
            self.assertTrue(res["ok"])
            proj_path = Path(res["path"])
            self.assertTrue((proj_path / "Package.swift").exists())

            # Overwrite protection without force=True
            with self.assertRaises(FileExistsError):
                init_project(proj_name, parent_dir=tmp_dir, template="executable", force=False)

            # Manifest & dependency resolution
            manifest = inspect_package_manifest(proj_path)
            self.assertTrue(manifest["has_package_swift"])
            self.assertTrue(manifest["dumped_via_swiftpm"])
            dep_res = resolve_dependencies(proj_path)
            self.assertTrue(dep_res["ok"])

            # Real compilation + execution + verification
            build = build_project(proj_path, target="linux", profile="size", run_after_build=True)
            self.assertTrue(build["success"], f"Build failed: {build['stdout']} {build['stderr']}")
            self.assertEqual(build["validation_level"], "VERIFIED")
            self.assertIsNotNone(build["artifact_path"])
            self.assertIn(proj_name, build["execution_output"] or "")

            # Real runtime dependency inspection
            rt = inspect_binary_runtime(Path(build["artifact_path"]))
            self.assertTrue(rt["exists"])
            self.assertGreater(rt["size_bytes"], 0)
            self.assertGreater(len(rt["swift_runtime_libs"]), 0)

            # Real swift test
            tst = run_swift_tests(proj_path)
            self.assertTrue(tst["ok"])
            self.assertEqual(tst["validation_level"], "VERIFIED")

            # Real artifact packaging
            pkg = package_project_artifact(proj_path, target="linux", profile="size")
            self.assertTrue(pkg["ok"])
            archive = Path(pkg["archive_path"])
            self.assertTrue(archive.exists())
            with zipfile.ZipFile(archive, "r") as zf:
                names = zf.namelist()
                self.assertIn("usr-artifact-manifest.json", names)
                self.assertIn(f"bin/{proj_name}", names)

            # Real clean preserves sources
            cln = clean_project(project_path=proj_path)
            self.assertTrue(cln["ok"])
            self.assertTrue((proj_path / "Sources" / proj_name / "main.swift").exists())
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_06_real_compiler_error_diagnostics(self) -> None:
        tmp_dir = Path(tempfile.mkdtemp(prefix="usr_err_test_", dir=str(ROOT / "projects")))
        try:
            res = init_project("BrokenSwiftApp", parent_dir=tmp_dir, template="executable")
            proj_path = Path(res["path"])
            # Introduce a genuine Swift type error
            (proj_path / "Sources" / "BrokenSwiftApp" / "main.swift").write_text(
                'let brokenValue: Int = "not-an-int"\nprint(brokenValue)\n',
                encoding="utf-8",
            )
            build = build_project(proj_path, target="linux", profile="dev", run_after_build=True)
            self.assertFalse(build["success"])
            self.assertNotEqual(build["exit_code"], 0)
            self.assertEqual(build["validation_level"], "BUILD_PLANNED")
            self.assertGreater(len(build["diagnostics"]), 0)
            self.assertTrue(any(d["severity"] == "error" for d in build["diagnostics"]))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_07_real_cli_target_unavailable_honesty(self) -> None:
        # Building for android on this host without NDK/SDK must fail honestly with BUILD_PLANNED
        proc = run_cli("--json", "build", "USRCoreShowcase", "--target", "android")
        self.assertNotEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertFalse(data["success"])
        self.assertEqual(data["validation_level"], "BUILD_PLANNED")
        self.assertGreater(len(data["missing_prerequisites"]), 0)

    def test_08_missing_swift_toolchain_honesty(self) -> None:
        proc = run_cli("--json", "doctor", env_extra={"USR_DISABLE_SWIFT_DISCOVERY": "1"})
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertGreaterEqual(data["errors"], 1)
        self.assertEqual(data["toolchains"], [])

    def test_09_diagnostic_parser_handles_clang_and_swift(self) -> None:
        sample_out = (
            "/app/main.swift:12:5: error: cannot convert value of type 'String' to 'Int'\n"
            "/app/main.swift:18:1: warning: result of call is unused\n"
            "clang: error: no such file or directory: 'missing.o'\n"
        )
        diags = parse_compiler_diagnostics(sample_out, "")
        self.assertEqual(len(diags), 3)
        self.assertEqual(diags[0]["line"], 12)
        self.assertEqual(diags[2]["severity"], "error")
        self.assertIn("missing.o", diags[2]["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
