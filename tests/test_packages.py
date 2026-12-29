"""Exact role archives, tamper detection, and no accidental coordinator duplication."""
import tempfile
import unittest
import zipfile
from pathlib import Path
from deployment.build_packages import build
from deployment.preflight import verify


class PackageTests(unittest.TestCase):
    def test_four_deterministic_role_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = build(root/"one", "a"*40)
            second = build(root/"two", "a"*40)
            self.assertEqual(len(first), 4)
            for a, b in zip(first, second):
                self.assertEqual(a.read_bytes(), b.read_bytes())
                dest = root / a.stem
                with zipfile.ZipFile(a) as archive:
                    archive.extractall(dest)
                manifest = verify(dest)
                role = manifest["role"]
                self.assertIn(role, a.name)
                self.assertEqual((dest / "compose.yaml").is_file(), role == "nucbox")
                with self.assertRaises(ValueError):
                    verify(dest, "wrong-role")
                (dest / "README.md").write_text("tampered")
                with self.assertRaises(ValueError):
                    verify(dest)
