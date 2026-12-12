"""Security validation and error-handling tests for Universal Swift Runtime (USR)."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from usr_core.project_manager import import_swift_project_from_files
from usr_core.sdk_manager import install_sdk
from usr_core.security import (
    SecurityValidationError,
    confine_path,
    validate_download_url,
    validate_project_name,
    validate_safe_token,
    verify_sha256,
)


class TestUSRSecurityAndReliability(unittest.TestCase):
    def test_project_name_validation_blocks_injection(self) -> None:
        self.assertEqual(validate_project_name("ValidApp_2"), "ValidApp_2")
        for bad in ("../escape", "app;rm -rf /", "$(whoami)", "app`id`", "9invalid", ""):
            with self.assertRaises(SecurityValidationError):
                validate_project_name(bad)

    def test_path_confinement_blocks_traversal_and_sibling_prefix(self) -> None:
        base = Path(tempfile.mkdtemp(prefix="usr_sec_"))
        sibling = Path(str(base) + "_evil")
        sibling.mkdir(exist_ok=True)
        try:
            inside = base / "sub" / "main.swift"
            self.assertEqual(confine_path(inside, [base]), inside.resolve())
            with self.assertRaises(SecurityValidationError):
                confine_path(base / ".." / "etc" / "passwd", [base])
            with self.assertRaises(SecurityValidationError):
                confine_path(sibling / "secret.swift", [base])
        finally:
            base.rmdir()
            sibling.rmdir()

    def test_sdk_url_allowlist_blocks_ssrf_and_http(self) -> None:
        self.assertTrue(
            validate_download_url("https://download.swift.org/swift-6.0.3-release/static-sdk/test.tar.gz")
        )
        for bad_url in (
            "http://download.swift.org/insecure.tar.gz",
            "https://127.0.0.1/internal",
            "https://169.254.169.254/latest/meta-data/",
            "https://evil.example.com/fake-sdk.tar.gz",
            "file:///etc/passwd",
        ):
            with self.assertRaises(SecurityValidationError):
                validate_download_url(bad_url)

    def test_sha256_verification_rejects_tampered_file(self) -> None:
        with tempfile.NamedTemporaryFile("wb", delete=False) as tf:
            tf.write(b"genuine-sdk-bytes")
            tf_path = Path(tf.name)
        try:
            real_hash = hashlib.sha256(b"genuine-sdk-bytes").hexdigest()
            ok, actual = verify_sha256(tf_path, real_hash)
            self.assertTrue(ok)
            self.assertEqual(actual, real_hash)

            bad_ok, _ = verify_sha256(tf_path, "0" * 64)
            self.assertFalse(bad_ok)
        finally:
            tf_path.unlink(missing_ok=True)

    def test_sdk_install_rejects_missing_checksum_and_untrusted_host(self) -> None:
        res1 = install_sdk("https://evil.example.com/sdk.tar.gz", checksum="a" * 64)
        self.assertFalse(res1["ok"])
        self.assertIn("allowlist", res1["error"].lower())

        res2 = install_sdk("https://download.swift.org/test.tar.gz", checksum=None)
        self.assertFalse(res2["ok"])
        self.assertIn("sha-256", res2["error"].lower())

    def test_import_rejects_traversal_filenames(self) -> None:
        with self.assertRaises(SecurityValidationError):
            import_swift_project_from_files(
                "SafeImportName",
                {"../../outside.swift": "print(1)"},
                force=True,
            )

    def test_safe_token_validation(self) -> None:
        self.assertEqual(validate_safe_token("x86_64-unknown-linux-gnu"), "x86_64-unknown-linux-gnu")
        with self.assertRaises(SecurityValidationError):
            validate_safe_token("linux; cat /etc/passwd")


if __name__ == "__main__":
    unittest.main(verbosity=2)
