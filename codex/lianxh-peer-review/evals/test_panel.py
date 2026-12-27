"""Offline regression tests. All examples are created in temporary directories."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "panel.py"
END = "<!-- independence: clear -->"


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


class TestPanel(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.src = self.base / "送审稿"
        (self.src / "tables").mkdir(parents=True)
        self.original = self.src / "paper.md"
        self.original.write_text("实验样稿\n", encoding="utf-8")
        (self.src / "tables/x.csv").write_bytes(b"x,y\n1,2\n")
        (self.src / "history.txt").write_bytes(b"exclude")
        self.root = self.base / "round"

    def cli(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(CLI), *map(str, args)],
            capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode == 0, ok, result.stderr or result.stdout)
        if not ok:
            self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def prepare(self, n=3):
        out = self.cli("prepare", "--out", self.root, "--source", self.src,
                       "--files", "paper.md", "tables/x.csv", "--count", n,
                       "--blind", "checked", "--offline")
        self.slots(out)
        self.act("check")

    def slots(self, out):
        self.seal = out.splitlines()[0].split()[1]
        self.manifest = self.root / f"manifest-{self.seal}.json"
        self.assertEqual(digest(self.manifest), self.seal)
        doc = json.loads(self.manifest.read_bytes())
        self.dirs = [self.root / name for name in doc["slots"]]

    def act(self, name, *args, ok=True):
        return self.cli(name, "--out", self.root, "--seal", self.seal, *args, ok=ok)

    def reports(self):
        self.files = [d / "report.md" for d in self.dirs]
        for i, f in enumerate(self.files):
            if not f.exists():
                f.write_bytes(f"报告 {i}。\r\n{END}\r\n".encode())
        return [digest(f) for f in self.files]

    def test_round_trip(self):
        orig = digest(self.original)
        self.prepare()
        self.assertEqual(len(set(self.dirs)), 3)
        for d in self.dirs:
            self.assertFalse((d / "input/history.txt").exists())
            self.assertEqual(digest(d / "input/paper.md"), orig)
            task = (d / "request.md").read_text(encoding="utf-8")
            self.assertIn("本轮离线", task)
            self.assertNotIn("{{", task)
            self.assertNotIn(str(self.src), task)
        hashes = self.reports()
        self.act("collect", "--hashes", *hashes)
        joined = (self.root / "collected/referee-reports.md").read_bytes()
        for f in self.files:
            self.assertEqual(joined.count(f.read_bytes()), 1)
        self.assertEqual(orig, digest(self.original))
        self.act("collect", "--hashes", *hashes, ok=False)
        self.act("check")

    def test_altered_bundle(self):
        self.prepare()
        self.act("collect", "--hashes", *self.reports())
        (self.root / "collected/referee-reports.md").write_bytes(b"edited")
        self.act("check", ok=False)

    def test_missing_report(self):
        self.prepare()
        self.act("collect", "--hashes", *(["0" * 64] * 3), ok=False)
        self.assertFalse((self.root / "collected").exists())

    def test_missing_attachment(self):
        self.prepare()
        (self.dirs[1] / "input/tables/x.csv").rename(self.base / "archived.csv")
        self.act("check", ok=False)

    def test_two_by_request(self):
        self.prepare(2)
        self.assertEqual(len(self.dirs), 2)
        self.act("collect", "--hashes", *self.reports())

    def test_report_hash_and_count(self):
        self.prepare()
        hashes = self.reports()
        self.act("collect", "--hashes", *hashes[:2], ok=False)
        self.act("collect", "--hashes", *reversed(hashes), ok=False)
        self.assertFalse((self.root / "collected").exists())

    def test_bad_reports(self):
        self.prepare()
        self.reports()
        for text in ["", END, "没有声明", "CONTAMINATED\n" + END,
                     self.files[1].read_text(encoding="utf-8")]:
            self.files[0].write_bytes(text.encode())
            self.act("collect", "--hashes", *self.reports(), ok=False)
        self.assertFalse((self.root / "collected").exists())

    def test_different_input(self):
        self.prepare()
        (self.dirs[1] / "input/paper.md").write_bytes(b"changed")
        self.act("check", ok=False)
        self.act("collect", "--hashes", *self.reports(), ok=False)
        self.act("reissue", "--slot", "B", ok=False)

    def test_extra_file(self):
        self.prepare()
        (self.dirs[0] / "input/feedback.md").write_bytes(b"extra")
        self.act("check", ok=False)

    def test_prompt_change(self):
        self.prepare()
        (self.dirs[2] / "request.md").write_bytes(b"changed")
        self.act("check", ok=False)

    def test_manifest_change(self):
        self.prepare()
        self.manifest.write_bytes(self.manifest.read_bytes() + b" ")
        self.act("check", ok=False)

    def test_new_reviewer(self):
        self.prepare()
        orig, old = self.dirs, self.seal
        self.reports()
        self.files[1].write_bytes(b"CONTAMINATED")
        self.slots(self.act("reissue", "--slot", "B"))
        self.assertEqual(orig[::2], self.dirs[::2])
        self.assertNotEqual(orig[1], self.dirs[1])
        self.assertEqual((orig[1] / "report.md").read_bytes(), b"CONTAMINATED")
        self.cli("check", "--out", self.root, "--seal", old, ok=False)
        self.act("collect", "--hashes", *self.reports())

    def test_allowlist(self):
        (self.base / "paper.md").write_bytes(b"outside")
        for name in ["../paper.md", str(self.base / "paper.md"), "AGENTS.md",
                     "auth.json", ".git/config", "folder/../../paper.md"]:
            self.cli("prepare", "--out", self.root, "--source", self.src,
                     "--files", name, "--blind", "limited", ok=False)
        self.assertFalse(self.root.exists())

    def test_no_overwrite(self):
        self.prepare()
        old = self.seal
        self.cli("prepare", "--out", self.root, "--source", self.src,
                 "--files", "paper.md", "--blind", "checked", ok=False)
        self.assertEqual(digest(self.manifest), old)


if __name__ == "__main__":
    unittest.main(verbosity=2)
