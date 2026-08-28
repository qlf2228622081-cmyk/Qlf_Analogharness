"""Stable workspace paths for the consolidated IOT repository."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


def repo_root() -> Path:
    """Return the repository root containing this common workspace package."""

    return Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class WorkspacePaths:
    root: Path
    config: Path
    env_example: Path
    local_env: Path
    toolchain_lock: Path
    data: Path
    dfcfc2: Path
    dfcfc2_circuit: Path
    dfcfc2_grpo: Path
    dfcfc2_modeling: Path
    dfcfc2_l0_l6: Path
    tools: Path
    common: Path
    main_harness: Path
    analoggym_grpo: Path
    magical: Path
    runs: Path

    def required_paths(self) -> dict[str, Path]:
        return {
            "config": self.config,
            "data/dfcfc2/modeling": self.dfcfc2_modeling,
            "data/dfcfc2/grpo/checkpoint-step300.pth": self.dfcfc2_grpo / "checkpoint-step300.pth",
            "tools/main-harness": self.main_harness,
            "tools/analoggym-grpo": self.analoggym_grpo,
            "tools/magical": self.magical,
        }

    def missing_required_paths(self) -> list[str]:
        return [
            f"{label}: {path}"
            for label, path in self.required_paths().items()
            if not path.exists()
        ]

    def environment(self) -> dict[str, str]:
        return {
            "IOT_ROOT": str(self.root),
            "IOT_DATA_ROOT": str(self.data),
            "IOT_DFCFC2_ROOT": str(self.dfcfc2),
            "IOT_MAIN_HARNESS_ROOT": str(self.main_harness),
            "IOT_ANALOGGYM_GRPO_ROOT": str(self.analoggym_grpo),
            "IOT_MAGICAL_ROOT": str(self.magical),
            "IOT_RUNS_ROOT": str(self.runs),
        }


def workspace_paths(root: Path | None = None) -> WorkspacePaths:
    root = (root or repo_root()).resolve()
    return WorkspacePaths(
        root=root,
        config=root / "config",
        env_example=root / "config" / "env.example",
        local_env=root / "config" / "local.env",
        toolchain_lock=root / "config" / "toolchain.lock.yaml",
        data=root / "data",
        dfcfc2=root / "data" / "dfcfc2",
        dfcfc2_circuit=root / "data" / "dfcfc2" / "circuit",
        dfcfc2_grpo=root / "data" / "dfcfc2" / "grpo",
        dfcfc2_modeling=root / "data" / "dfcfc2" / "modeling",
        dfcfc2_l0_l6=root / "data" / "dfcfc2" / "l0-l6",
        tools=root / "tools",
        common=root / "tools" / "common",
        main_harness=root / "tools" / "main-harness",
        analoggym_grpo=root / "tools" / "analoggym-grpo",
        magical=root / "tools" / "magical",
        runs=root / "runs",
    )


def load_env_file(path: Path) -> dict[str, str]:
    """Parse a simple KEY=VALUE environment file without executing it."""

    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"{path}:{line_number}: expected KEY=VALUE")
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise ValueError(f"{path}:{line_number}: invalid environment key {key!r}")
        values[key] = value
    return values


def _parse_scalar(value: str) -> object:
    value = value.strip()
    if value in {"true", "false"}:
        return value == "true"
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    return value


def load_toolchain_lock(root: Path | None = None) -> dict[str, object]:
    """Load the small checked-in YAML lockfile.

    The lockfile intentionally uses a restricted mapping-only YAML subset so
    the repository does not depend on PyYAML just to run `tools/doctor`.
    """

    lock_path = workspace_paths(root).toolchain_lock
    stack: list[tuple[int, dict[str, object]]] = [(-1, {})]
    for line_number, raw_line in enumerate(lock_path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if raw_line.lstrip().startswith("-"):
            raise ValueError(f"{lock_path}:{line_number}: list syntax is not supported")
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if ":" not in stripped:
            raise ValueError(f"{lock_path}:{line_number}: expected key: value")
        key, value = stripped.split(":", 1)
        key = key.strip()
        while indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if value.strip():
            parent[key] = _parse_scalar(value)
        else:
            child: dict[str, object] = {}
            parent[key] = child
            stack.append((indent, child))
    return stack[0][1]
