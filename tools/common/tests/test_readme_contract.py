import unittest

from tools.common.iot_workspace.paths import repo_root


class ReadmeContractTests(unittest.TestCase):
    def test_readme_explains_agent_eda_environment_and_l0_l6_contract(self):
        text = (repo_root() / "README.md").read_text(encoding="utf-8")

        required_phrases = [
            "Agent 如何运作",
            "EDA 工具调用链",
            "环境与版本基线",
            "L0 到 L6",
            "不达标时 Agent 怎么处理",
            "Magic 8.3.637",
            "Netgen 1.5.133",
            "ngspice",
            "MAGICAL",
            "raw PEX",
            "MAGICAL Docker 负责 placement/routing",
            "Magic 负责 DRC、layout extraction 和 raw PEX",
            "Netgen 负责 connectivity LVS",
            "data/dfcfc2/modeling/",
            "runs/dfcfc2-l0-l6/",
        ]

        missing = [phrase for phrase in required_phrases if phrase not in text]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
