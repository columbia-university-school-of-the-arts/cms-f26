"""Standard library only: python3 -m unittest plugins/cms-kickoff/tests/test_kickoff.py"""
import json, pathlib, re, unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
HUB = PLUGIN.parents[1]
SKILLS = PLUGIN / "skills"


def front(path):
    text = path.read_text()
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, f"{path} has no frontmatter"
    return dict(re.findall(r'^(\w+): "?(.*?)"?$', m.group(1), re.M)), text


class Manifest(unittest.TestCase):
    def test_plugin_json(self):
        p = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(p["name"], "cms-kickoff")
        self.assertEqual(p["version"], "0.1.2")
        self.assertEqual(sorted(p["skills"]), ["./skills/kickoff", "./skills/notion-steward"])

    def test_listed_in_marketplace(self):
        m = json.loads((HUB / ".claude-plugin" / "marketplace.json").read_text())
        entry = [x for x in m["plugins"] if x["name"] == "cms-kickoff"]
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]["source"], "./plugins/cms-kickoff")


class Skills(unittest.TestCase):
    def test_each_skill_has_name_and_description(self):
        for name in ["kickoff", "notion-steward"]:
            meta, _ = front(SKILLS / name / "SKILL.md")
            self.assertEqual(meta["name"], name)
            self.assertGreater(len(meta["description"]), 80)

    def test_kickoff_reads_past_work_and_asks_before_writing(self):
        _, t = front(SKILLS / "kickoff" / "SKILL.md")
        for must in ["thesis.md", "workflow/", "sources/", "INTEGRATIONS.md",
                     "Research traces and tasks", "before writing anything to Notion"]:
            self.assertIn(must, t)

    def test_kickoff_works_without_fleet_folder(self):
        _, t = front(SKILLS / "kickoff" / "SKILL.md")
        self.assertIn("If no folder is attached, ask the student what they have", t)
        self.assertNotIn("ask them to attach their fleet repository", t)

    def test_steward_works_without_fleet_folder(self):
        _, t = front(SKILLS / "notion-steward" / "SKILL.md")
        self.assertIn("If no folder is attached", t)
        self.assertIn("If the Notion connector is missing, write nothing", t)
        self.assertNotIn("or the folder is missing", t)

    def test_steward_limits(self):
        _, t = front(SKILLS / "notion-steward" / "SKILL.md")
        for must in ["Never set a task to Done", "Never delete", "(Claude)", "Steward report"]:
            self.assertIn(must, t)

    def test_schedule_prompt_is_in_kickoff(self):
        _, t = front(SKILLS / "kickoff" / "SKILL.md")
        self.assertIn("scheduled task", t)
        self.assertIn("Scheduled tasks", t)
        self.assertNotIn("/schedule", t)
        self.assertIn("/cms-kickoff:notion-steward", t)


if __name__ == "__main__":
    unittest.main()
