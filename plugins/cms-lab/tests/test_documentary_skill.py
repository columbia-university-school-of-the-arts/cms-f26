"""Standard library only: python3 -m unittest plugins/cms-lab/tests/test_documentary_skill.py"""
import json, pathlib, unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
SKILL = PLUGIN / "skills" / "documentary"
LAB = SKILL / "assets" / "lab"


class DocumentarySkillTest(unittest.TestCase):
    def test_manifest(self):
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        self.assertIn("./skills/documentary", manifest["skills"])
        self.assertEqual(manifest["version"], "0.12.0")

    def test_skill_text(self):
        text = (SKILL / "SKILL.md").read_text()
        self.assertRegex(text, r"(?m)^name: documentary\s*$")
        for needle in ("~/cms-lab/documentary", "take.py record", "take.py play", "capture.py",
                       "render.py", "render.py frames", "Screen Recording", "Win+Alt+R",
                       "corpus/", "sources/", "-share.mp4", "never overwrite", "save_three"):
            self.assertIn(needle, text)
        self.assertNotIn("—", text)

    def test_init_rows(self):
        rows = [l for l in (PLUGIN / "skills/init/references/tools.md").read_text().splitlines()
                if l.startswith("| 12 |")]
        self.assertTrue(any("playwright==1.65.2" in r for r in rows), rows)
        self.assertTrue(any("playwright install chromium" in r for r in rows), rows)

    def test_lab_template(self):
        self.assertEqual((LAB / "requirements.txt").read_text(), "playwright==1.65.2\n")
        ignore = (LAB / ".gitignore").read_text().split()
        for entry in ("clips/", "out/", "frames/", "narration/", ".auth/", ".venv/"):
            self.assertIn(entry, ignore)
        for name in ("take.py", "capture.py", "render.py", "pointer.js", "cut.md"):
            self.assertTrue((LAB / name).is_file(), name)
        for folder in ("takes", "clips", "frames", "narration"):
            self.assertTrue((LAB / folder / ".keep").is_file(), folder)
        cut = (LAB / "cut.md").read_text()
        self.assertIn("| Clip | In | Out | Narration | Caption | Hide |", cut)


if __name__ == "__main__":
    unittest.main()
