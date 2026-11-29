"""Standard library only: python3 -m unittest plugins/cms-lab/tests/test_documentary_skill.py"""
import json, pathlib, unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
SKILL = PLUGIN / "skills" / "documentary"
LAB = SKILL / "assets" / "lab"


class DocumentarySkillTest(unittest.TestCase):
    def test_manifest(self):
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        self.assertIn("./skills/documentary", manifest["skills"])
        self.assertEqual(manifest["version"], "0.12.2")

    def test_skill_text(self):
        text = (SKILL / "SKILL.md").read_text()
        self.assertRegex(text, r"(?m)^name: documentary\s*$")
        for needle in ("~/cms-lab/documentary", "take.py record", "take.py play", "capture.py",
                       "render.py", "render.py frames", "Screen Recording", "Win+Alt+R",
                       "corpus/", "sources/", "-share.mp4", "never overwrite", "save_three"):
            self.assertIn(needle, text)
        self.assertNotIn("—", text)

    def test_skill_is_a_guided_session(self):
        text = (SKILL / "SKILL.md").read_text()
        headings = ["## Start here", "## Step 1: T1", "## Step 2: T2", "## Step 3: T3",
                    "## Step 4: T4", "## Step 5: T5", "## Step 6: R1", "## Step 7: R2",
                    "## Step 8: Post", "## Reference"]
        positions = [text.find(h) for h in headings]
        self.assertNotIn(-1, positions, dict(zip(headings, positions)))
        self.assertEqual(positions, sorted(positions))
        # every step stops for the student before the next one
        for i in range(1, 8):
            body = text[positions[i]:positions[i + 1]]
            self.assertIn("Stop here", body, headings[i])
        start = text[positions[0]:positions[1]]
        for needle in ("Where the student is", "resume", "Never run two steps"):
            self.assertIn(needle, start)
        t1 = text[positions[1]:positions[2]]
        self.assertIn("two windows", t1)
        self.assertIn("What will you search for", t1)

    def test_capture_marks_the_area_first(self):
        text = (SKILL / "SKILL.md").read_text()
        t3 = text[text.index("## Step 3: T3"):text.index("## Step 4: T4")]
        for needle in ("capture.py --pick", "capture.py --windows", "region-preview.png",
                       "black is what will be recorded", "--restore-desktop", "Do Not Disturb"):
            self.assertIn(needle, t3)
        r2 = text[text.index("## Step 7: R2"):text.index("## Step 8")]
        for needle in ("render.py sheet", "--show-hide"):
            self.assertIn(needle, r2)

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
