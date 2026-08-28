import json
import unittest

from tools.common.iot_workspace.paths import repo_root


class ApplicationLayoutTests(unittest.TestCase):
    def test_web_apps_and_optional_tools_have_canonical_locations(self):
        root = repo_root()

        agent_showcase = root / "apps" / "agent-showcase"
        service_site = root / "apps" / "analog-circuit-platform"
        web_design_skill = root / "tools" / "design" / "web-design-skill"
        analog_coder = root / "tools" / "integrations" / "analog-coder-pro"
        runtime_magic = root / "tools" / "runtime" / "bin" / "magic"

        self.assertTrue((agent_showcase / "package.json").is_file())
        self.assertTrue((service_site / "package.json").is_file())
        self.assertTrue((web_design_skill / "package.json").is_file())
        self.assertTrue((analog_coder / "README.md").is_file())
        self.assertTrue(runtime_magic.is_file())

        package = json.loads((agent_showcase / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(package["name"], "agent-showcase")

        self.assertFalse((root / "apps" / "pcs-harness-workflow").exists())
        self.assertFalse((root / "apps" / "web-design-skill").exists())
        self.assertFalse((root / "AnalogCoderPro").exists())

    def test_canonical_app_and_tool_locations_do_not_contain_nested_git_metadata(self):
        root = repo_root()
        scanned = [
            root / "apps" / "agent-showcase",
            root / "apps" / "analog-circuit-platform",
            root / "tools" / "design" / "web-design-skill",
            root / "tools" / "integrations" / "analog-coder-pro",
            root / "tools" / "runtime",
        ]

        nested = [
            str(path.relative_to(root))
            for base in scanned
            for path in base.rglob(".git")
            if path.exists()
        ]

        self.assertEqual(nested, [])


if __name__ == "__main__":
    unittest.main()
