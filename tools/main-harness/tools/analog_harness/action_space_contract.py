"""Versioned action-space contracts for cross-system sizing replay."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml


SCHEMA_VERSION = "analog_harness.action_space_contract.v1"


class ActionSpaceContractError(ValueError):
    """Raised when an action-space contract cannot be applied safely."""


def load_action_space_contract(path: Path) -> dict[str, Any]:
    """Load and validate one action-space contract YAML file."""

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ActionSpaceContractError(f"{path} must contain a mapping")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ActionSpaceContractError(f"{path} schema_version must be {SCHEMA_VERSION}")
    _required_str(data, "contract_id", path)
    _required_str(data, "target_design_id", path)
    _required_str(data, "source_backend", path)
    _required_str(data, "source_commit", path)
    _required_str(data, "mapping_contract", path)
    variables = data.get("variables")
    if not isinstance(variables, dict) or not variables:
        raise ActionSpaceContractError(f"{path} variables must be a non-empty mapping")
    for action_name, spec in variables.items():
        if not isinstance(spec, dict):
            raise ActionSpaceContractError(f"{path} variable {action_name!r} must be a mapping")
        _required_str(spec, "pcs_name", path)
        _required_str(spec, "instance", path)
        _required_str(spec, "physical_parameter", path)
        for key in ("min", "max", "step", "initial_reference"):
            if key not in spec:
                raise ActionSpaceContractError(f"{path} variable {action_name!r} missing {key!r}")
        if float(spec["min"]) > float(spec["max"]):
            raise ActionSpaceContractError(f"{path} variable {action_name!r} min above max")
    return data


def apply_action_space_contract_to_config(config: dict[str, Any], contract: dict[str, Any]) -> dict[str, Any]:
    """Return a derived harness config whose sizing bounds follow the contract.

    The source config is never mutated.  This is intentionally a narrow overlay:
    it changes only variables explicitly listed in the contract and records
    provenance so the derived config remains distinguishable from PCS defaults.
    """

    design_id = str(config.get("design_id") or "")
    if design_id and design_id != contract["target_design_id"]:
        raise ActionSpaceContractError(
            f"contract {contract['contract_id']} targets {contract['target_design_id']}, "
            f"but config design_id is {design_id}"
        )
    derived = copy.deepcopy(config)
    derived["action_space_contract_id"] = contract["contract_id"]
    derived["action_space_contract"] = {
        "schema_version": contract["schema_version"],
        "contract_id": contract["contract_id"],
        "source_backend": contract["source_backend"],
        "source_commit": contract["source_commit"],
        "mapping_contract": contract["mapping_contract"],
    }
    variables = derived.get("sizing_variables")
    if not isinstance(variables, list) or not variables:
        raise ActionSpaceContractError("config has no sizing_variables")
    by_name = {str(item.get("name")): item for item in variables if isinstance(item, dict) and item.get("name")}
    for action_name, spec in contract["variables"].items():
        pcs_name = str(spec["pcs_name"])
        target = by_name.get(pcs_name)
        if target is None:
            raise ActionSpaceContractError(f"config missing PCS sizing variable {pcs_name!r} for action {action_name!r}")
        target["min"] = spec["min"]
        target["max"] = spec["max"]
        target["step"] = spec["step"]
        target["integer"] = bool(spec.get("integer", target.get("integer", False)))
        target["unit"] = str(spec.get("unit") or target.get("unit") or "scalar")
        target["initial_reference"] = spec["initial_reference"]
        target["provenance"] = {
            "source": "action_space_contract",
            "contract_id": contract["contract_id"],
            "source_backend": contract["source_backend"],
            "source_commit": contract["source_commit"],
            "source_action_name": action_name,
            "mapping_contract": contract["mapping_contract"],
        }
    return derived


def write_derived_config_from_contract(*, source_config_path: Path, contract_path: Path, output_path: Path) -> dict[str, Any]:
    """Load source config and contract, write a derived config, and return a summary."""

    source_config = yaml.safe_load(source_config_path.read_text(encoding="utf-8"))
    if not isinstance(source_config, dict):
        raise ActionSpaceContractError(f"{source_config_path} must contain a mapping")
    contract = load_action_space_contract(contract_path)
    derived = apply_action_space_contract_to_config(source_config, contract)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(yaml.safe_dump(derived, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return {
        "status": "pass",
        "contract_id": contract["contract_id"],
        "source_config": str(source_config_path),
        "contract": str(contract_path),
        "output": str(output_path),
    }


def _required_str(data: dict[str, Any], key: str, path: Path) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ActionSpaceContractError(f"{path} missing required string field {key!r}")
    return value.strip()
