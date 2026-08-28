"""Fail-closed runtime audit and immutable provenance hashing."""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .contracts import RuntimeContract


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit(path: Path) -> str | None:
    if not path.exists():
        return None
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None


def _command_version(command: str) -> str | None:
    try:
        result = subprocess.run(
            [command, "--version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    output = (result.stdout or result.stderr).strip()
    return output.splitlines()[0] if output else None


def _detect_pdk_identity(config: HarnessConfig) -> tuple[str | None, dict[str, str]]:
    runtime = config.data.get("runtime", {})
    raw_root = os.path.expandvars(str(runtime.get("pdk_root", ""))).strip()
    if not raw_root or "$" in raw_root:
        return None, {}
    pdk_root = Path(raw_root).expanduser().resolve()
    if not pdk_root.is_dir():
        return None, {}
    sentinel_hashes: dict[str, str] = {}
    for raw in runtime.get("pdk_sentinels", []):
        sentinel = pdk_root / str(raw)
        if sentinel.is_file():
            sentinel_hashes[str(raw)] = sha256_file(sentinel)
    identity = _git_commit(pdk_root)
    if identity is None and sentinel_hashes:
        joined = "\n".join(f"{key}:{value}" for key, value in sorted(sentinel_hashes.items()))
        identity = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return identity, sentinel_hashes


def detect_runtime(config: HarnessConfig) -> dict[str, Any]:
    pdk_identity, _ = _detect_pdk_identity(config)
    runtime = config.data.get("runtime", {})
    return {
        "pcs_commit": _git_commit(config.repo_root),
        "analoggym_commit": _git_commit(config.analog_gym_root),
        "pdk_identity": pdk_identity,
        "python_version": platform.python_version(),
        "magic_version": _command_version("magic"),
        "netgen_version": _command_version("netgen"),
        "ngspice_version": _command_version("ngspice"),
        "docker_digest": runtime.get("docker_digest"),
    }


def audit_runtime(
    config: HarnessConfig,
    *,
    detected: dict[str, Any] | None = None,
    input_paths: dict[str, Path] | None = None,
) -> RuntimeContract:
    """Build a provenance contract and block on missing or mismatched runtime."""

    observed = dict(detected or detect_runtime(config))
    runtime = config.data.get("runtime", {})
    expected_pcs = str(runtime.get("pcs_commit", "")).strip()
    expected_analoggym = str(runtime.get("analoggym_commit", "")).strip()
    mismatches: list[str] = []

    if observed.get("pcs_commit") != expected_pcs:
        mismatches.append(
            f"PCS commit mismatch: expected {expected_pcs}, got {observed.get('pcs_commit')}"
        )
    if observed.get("analoggym_commit") != expected_analoggym:
        mismatches.append(
            "AnalogGym commit mismatch: "
            f"expected {expected_analoggym}, got {observed.get('analoggym_commit')}"
        )
    if not observed.get("pdk_identity"):
        mismatches.append("Sky130 PDK identity is missing")

    for command in runtime.get("required_commands", []):
        key = f"{command}_version"
        if not observed.get(key):
            mismatches.append(f"required command is unavailable: {command}")

    required_magic = str(config.data.get("layout", {}).get("required_magic_version", "")).strip()
    magic_version = observed.get("magic_version")
    if required_magic and magic_version and required_magic not in str(magic_version):
        mismatches.append(
            f"Magic version mismatch: expected {required_magic}, got {magic_version}"
        )

    configured_digest = runtime.get("docker_digest")
    if configured_digest and observed.get("docker_digest") != configured_digest:
        mismatches.append(
            "Docker digest mismatch: "
            f"expected {configured_digest}, got {observed.get('docker_digest')}"
        )

    paths = {
        "source_netlist": config.source_netlist,
        "source_config": config.source_config,
    }
    fixture = config.data.get("paths", {}).get("source_fixture")
    if fixture:
        paths["source_fixture"] = config.resolve_path(fixture)
    paths.update(input_paths or {})
    input_hashes: dict[str, str] = {}
    for name, path in paths.items():
        if path.is_file():
            input_hashes[name] = sha256_file(path)
        else:
            mismatches.append(f"required input is missing: {name}={path}")

    return RuntimeContract(
        status="runtime_blocked" if mismatches else "ready",
        pcs_commit=observed.get("pcs_commit"),
        analoggym_commit=observed.get("analoggym_commit"),
        pdk_identity=observed.get("pdk_identity"),
        python_version=str(observed.get("python_version", "")),
        magic_version=observed.get("magic_version"),
        netgen_version=observed.get("netgen_version"),
        ngspice_version=observed.get("ngspice_version"),
        docker_digest=observed.get("docker_digest"),
        config_hash=sha256_file(config.path),
        input_hashes=input_hashes,
        mismatches=mismatches,
    )
