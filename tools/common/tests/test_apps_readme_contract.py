import unittest

from tools.common.iot_workspace.paths import repo_root


class AppsReadmeContractTests(unittest.TestCase):
    def test_apps_readmes_exist_and_explain_two_app_boundaries(self):
        root = repo_root()
        apps_readme = (root / "apps" / "README.md").read_text(encoding="utf-8")
        service_readme = (root / "apps" / "analog-circuit-platform" / "README.md").read_text(encoding="utf-8")
        agent_readme = (root / "apps" / "agent-showcase" / "README.md").read_text(encoding="utf-8")

        expectations = {
            "apps/README.md": [
                "analog-circuit-platform",
                "agent-showcase",
                "融智芯",
                "Agent",
                "不直接调用 EDA",
                "tools/main-harness",
            ],
            "apps/analog-circuit-platform/README.md": [
                "融智芯",
                "模拟芯片设计服务",
                "不直接调用 EDA",
                "pnpm test",
                "pnpm build",
                "端口 3102",
            ],
            "apps/agent-showcase/README.md": [
                "Agent",
                "tools/main-harness",
                "runs/agent-showcase",
                "config/local.env",
                "L0 到 L6",
                "端口 3103",
                "端口 8103",
            ],
        }
        texts = {
            "apps/README.md": apps_readme,
            "apps/analog-circuit-platform/README.md": service_readme,
            "apps/agent-showcase/README.md": agent_readme,
        }
        missing = {
            name: [phrase for phrase in phrases if phrase not in texts[name]]
            for name, phrases in expectations.items()
        }
        missing = {name: phrases for name, phrases in missing.items() if phrases}
        self.assertEqual(missing, {})

    def test_apps_readmes_do_not_reference_removed_workspace_paths(self):
        root = repo_root()
        readmes = [
            root / "apps" / "README.md",
            root / "apps" / "analog-circuit-platform" / "README.md",
            root / "apps" / "agent-showcase" / "README.md",
        ]
        forbidden = [
            "references/pcs-harness",
            "references/.codex-worktrees",
            "/home/qlf/anaconda3/envs/Harness",
            "PCS 隔离工作树",
            "apps/pcs-harness-workflow",
        ]
        offenders: dict[str, list[str]] = {}
        for path in readmes:
            text = path.read_text(encoding="utf-8")
            hits = [phrase for phrase in forbidden if phrase in text]
            if hits:
                offenders[str(path.relative_to(root))] = hits
        self.assertEqual(offenders, {})


if __name__ == "__main__":
    unittest.main()
