"""Offline checks. No network calls, stored credentials, or live Eagle instance."""
import importlib.util
import itertools
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "aesthetic-daily"
SPEC = importlib.util.spec_from_file_location("checker", SKILL / "scripts" / "check.py")
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


def snapshot(folder):
    return {f.relative_to(folder).as_posix(): f.read_bytes()
            for f in folder.rglob("*") if f.is_file() and "__pycache__" not in f.parts}


class ReleaseTest(unittest.TestCase):
    def test_identity_and_docs(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: aesthetic-daily\n", text)
        ui = (SKILL / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertIn('display_name: "审美日更"', ui)
        self.assertIn("$aesthetic-daily", ui)
        for f in [ROOT / "README.md", *SKILL.rglob("*.md"), *(ROOT / "docs").glob("*.md")]:
            for link in re.findall(r"\]\(([^)]+)\)", f.read_text(encoding="utf-8")):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((f.parent / link.split("#")[0]).exists(), (f.name, link))

    def test_all_score_combinations(self):
        passed = 0
        for values in itertools.product(range(6), repeat=6):
            key = (values[2], values[4], values[5])
            want = sum(values) >= 18 and sorted(values)[-3] >= 3 and sorted(key)[1] >= 3
            self.assertEqual(check.eligible(list(values)), want, values)
            passed += int(want)
        self.assertEqual(passed, 10935)
        for bad in ([True, 5, 5, 5, 5, 5], [6] * 6, [3.0] * 6, [5] * 5, None):
            self.assertFalse(check.eligible(bad))

    def test_new_folder_ids_missing_and_ambiguous(self):
        children = [{"id": str(i), "name": n} for i, n in enumerate(check.BOARDS)]
        root = {"id": "example", "name": "审美日更", "children": children}
        self.assertEqual(check.folders([root]), [])
        self.assertTrue(check.folders([]))
        self.assertTrue(check.folders([root, root]))
        self.assertTrue(check.folders([dict(root, children=children[1:])]))
        self.assertTrue(check.folders([dict(root, children=children + [children[0]])]))
        self.assertTrue(check.folders([root], "插画"))
        self.assertEqual(check.folders([dict(root, name="插画")], "插画"), [])

    def test_manifest_only_reads_local_files(self):
        with tempfile.TemporaryDirectory() as d, patch.object(check, "build_opener", side_effect=AssertionError):
            a, b = Path(d) / "a.bin", Path(d) / "b.bin"
            a.write_bytes(b"A")
            b.write_bytes(b"B")
            item = dict(file=str(a), reviewed=True, scores=[3]*6, date="2026-01-02",
                        platform="Example", source="https://example.org/post",
                        board="01", state="pending", reason="test", name="sample")
            def errors(*items):
                return check.audit({"session": "demo", "items": list(items)})["errors"]
            self.assertEqual(errors(item, dict(item, file=str(b))), [])
            self.assertTrue(errors(item, item))
            self.assertTrue(errors(dict(item, state="verified")))
            self.assertTrue(errors(dict(item, reviewed=False)))
            self.assertTrue(errors(dict(item, scores=[2,2,5,2,5,2])))
            self.assertTrue(errors(dict(item, board="08")))
            self.assertEqual(errors(dict(item, state="verified", eagle_id="test-id")), [])
            self.assertEqual(errors(dict(item, state="submitted")), [])
            self.assertEqual(a.read_bytes(), b"A")

    def test_install_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d) / "用户 测试"
            home.mkdir()
            env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), CI="true")
            name = "install-windows.cmd" if os.name == "nt" else "install-macos.command"
            package = Path(d) / "审美日更 test"
            shutil.copytree(SKILL, package / "skills" / SKILL.name)
            shutil.copy2(ROOT / name, package / name)
            cmd = ["cmd.exe", "/d", "/c", name] if os.name == "nt" else ["/bin/sh", name]
            def run():
                return subprocess.run(cmd, env=env, cwd=package, capture_output=True, timeout=20)
            dest = home / ".agents" / "skills" / SKILL.name
            success = run()
            self.assertEqual(success.returncode, 0, success.stdout + success.stderr)
            self.assertEqual(snapshot(dest), snapshot(SKILL))
            (dest / "SKILL.md").write_bytes(b"private changes")
            before = snapshot(home)
            self.assertEqual(run().returncode, 2)
            self.assertEqual(snapshot(home), before)
            backup = home / "backup"
            dest.rename(backup)
            self.assertEqual(run().returncode, 0)
            self.assertEqual((backup / "SKILL.md").read_bytes(), b"private changes")
            self.assertEqual(snapshot(dest), snapshot(SKILL))
            shutil.rmtree(dest)
            self.assertTrue(backup.is_dir())
            self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
