#!/usr/bin/env python3
"""Audit the immutable Docker/PDK contract for PCS Magic PEX."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Callable


Runner = Callable[[list[str]], tuple[int, str]]
MAGICRC_IN_CONTAINER = "/pdk/sky130A/libs.tech/magic/sky130A.magicrc"


def _default_runner(command: list[str]) -> tuple[int, str]:
    result = subprocess.run(command, capture_output=True, check=False, text=True)
    return result.returncode, (result.stdout or result.stderr).strip()


def _first_line(text: str) -> str:
    return text.splitlines()[0].strip() if text.splitlines() else ""


def inspect_magic_pex_contract(
    *,
    image: str,
    expected_image_id: str,
    pdk_root: Path,
    expected_magic_version: str,
    expected_magicrc_sha256: str,
    runner: Runner = _default_runner,
) -> dict[str, object]:
    """Return a fail-closed report for the Docker Magic PEX runtime."""

    checks: dict[str, str] = {}
    failures: list[str] = []

    image_code, actual_image_id = runner(
        ["docker", "image", "inspect", image, "--format", "{{.Id}}"]
    )
    actual_image_id = _first_line(actual_image_id)
    if image_code or actual_image_id != expected_image_id:
        failures.append("image_id")
        checks["image_id"] = "fail"
    else:
        checks["image_id"] = "pass"

    version_code, actual_magic_version = runner(
        [
            "docker",
            "run",
            "--rm",
            "--entrypoint",
            "/opt/magic-8.3.637/bin/magic",
            image,
            "--version",
        ]
    )
    actual_magic_version = _first_line(actual_magic_version)
    if version_code or actual_magic_version != expected_magic_version:
        failures.append("magic_version")
        checks["magic_version"] = "fail"
    else:
        checks["magic_version"] = "pass"

    pdk_command = [
        "docker",
        "run",
        "--rm",
        "--env",
        "PDK_ROOT=/pdk",
        "--mount",
        f"type=bind,src={pdk_root},dst=/pdk,readonly",
        "--entrypoint",
        "/bin/sh",
        image,
        "-lc",
        f"test -f {MAGICRC_IN_CONTAINER} && sha256sum {MAGICRC_IN_CONTAINER}",
    ]
    pdk_code, pdk_output = runner(pdk_command)
    if pdk_code:
        failures.append("container_magicrc")
        checks["container_magicrc"] = "fail"
        actual_magicrc_sha256 = None
    else:
        checks["container_magicrc"] = "pass"
        actual_magicrc_sha256 = pdk_output.split()[0] if pdk_output.split() else None
        if actual_magicrc_sha256 != expected_magicrc_sha256:
            failures.append("magicrc_sha256")
            checks["magicrc_sha256"] = "fail"
        else:
            checks["magicrc_sha256"] = "pass"

    return {
        "schema_version": 1,
        "status": "fail" if failures else "pass",
        "profile": "pcs_pex_8_3_637",
        "image": image,
        "expected_image_id": expected_image_id,
        "actual_image_id": actual_image_id,
        "expected_magic_version": expected_magic_version,
        "actual_magic_version": actual_magic_version,
        "pdk_root_host": str(pdk_root),
        "pdk_root_container": "/pdk",
        "magicrc_container_path": MAGICRC_IN_CONTAINER,
        "expected_magicrc_sha256": expected_magicrc_sha256,
        "actual_magicrc_sha256": actual_magicrc_sha256,
        "checks": checks,
        "failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--expected-image-id", required=True)
    parser.add_argument("--pdk-root", type=Path, required=True)
    parser.add_argument("--expected-magic-version", default="8.3.637")
    parser.add_argument("--expected-magicrc-sha256", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = inspect_magic_pex_contract(
        image=args.image,
        expected_image_id=args.expected_image_id,
        pdk_root=args.pdk_root,
        expected_magic_version=args.expected_magic_version,
        expected_magicrc_sha256=args.expected_magicrc_sha256,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
