"""Conservative net-name canonicalization for case-sensitive layout tools."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from .design_init.netlist_parser import ENDS_RE, SUBCKT_RE, logical_lines


POWER_LIKE_NAMES = {
    "0",
    "gnd",
    "gnda",
    "vss",
    "vssa",
    "vgnd",
    "vdd",
    "vdda",
    "vcc",
    "vpwr",
}


def canonicalize_formal_port_nets(
    text: str,
    top_cell: str,
    configured_ports: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    """Canonicalize terminal spellings only when a formal-port contract proves identity.

    SPICE node names are case-insensitive, while MAGICAL net names are
    case-sensitive.  The formal spelling in the selected ``.subckt`` header is
    therefore used for terminal spellings that differ only by case.  Internal
    non-port names are never guessed or silently merged.
    """

    lines = logical_lines(text)
    selected_header_index: int | None = None
    declared_ports: list[str] = []
    for index, line in enumerate(lines):
        header = SUBCKT_RE.match(line)
        if header and header.group("name").casefold() == top_cell.casefold():
            selected_header_index = index
            declared_ports = header.group("ports").split()
            break
    if selected_header_index is None:
        raise ValueError(f"net identity preflight: subcircuit `{top_cell}` was not found")

    formal_by_fold: dict[str, str] = {}
    formal_collisions: dict[str, list[str]] = {}
    for port in declared_ports:
        folded = port.casefold()
        previous = formal_by_fold.get(folded)
        if previous is not None and previous != port:
            formal_collisions.setdefault(folded, [previous]).append(port)
        else:
            formal_by_fold[folded] = port
    if formal_collisions:
        raise ValueError(
            "net identity preflight: multiple formal ports differ only by case: "
            f"{formal_collisions}"
        )

    configured_power: dict[str, str] = {}
    for role in ("vdd", "vss"):
        raw = configured_ports.get(role)
        if raw is None:
            raise ValueError(f"net identity preflight: configured ports.{role} is required")
        name = str(raw)
        canonical = formal_by_fold.get(name.casefold())
        if canonical is None:
            raise ValueError(
                f"net identity preflight: configured ports.{role} `{name}` does not "
                f"match a formal port in {declared_ports}"
            )
        configured_power[role] = canonical
    if configured_power["vdd"].casefold() == configured_power["vss"].casefold():
        raise ValueError("net identity preflight: VDD and VSS resolve to the same formal port")

    spellings_by_fold: dict[str, set[str]] = defaultdict(set)
    for port in declared_ports:
        spellings_by_fold[port.casefold()].add(port)
    terminal_counts_before: dict[str, Counter[str]] = defaultdict(Counter)
    terminal_counts_after: dict[str, Counter[str]] = defaultdict(Counter)
    output: list[str] = []
    in_target = False
    canonical_mapping: dict[str, str] = {}

    for index, line in enumerate(lines):
        header = SUBCKT_RE.match(line)
        if header:
            in_target = index == selected_header_index
            output.append(line)
            continue
        if in_target and ENDS_RE.match(line):
            in_target = False
            output.append(line)
            continue
        if not in_target:
            output.append(line)
            continue

        tokens = line.split()
        positions, category = _terminal_positions(tokens)
        if not positions:
            output.append(line)
            continue
        for position in positions:
            original = tokens[position]
            spellings_by_fold[original.casefold()].add(original)
            terminal_counts_before[category][original] += 1
            canonical = formal_by_fold.get(original.casefold(), original)
            if canonical != original:
                canonical_mapping[original] = canonical
                tokens[position] = canonical
            terminal_counts_after[category][canonical] += 1
        prefix = line[: len(line) - len(line.lstrip())]
        output.append(prefix + " ".join(tokens))

    ambiguous_aliases = {
        folded: sorted(spellings)
        for folded, spellings in spellings_by_fold.items()
        if len(spellings) > 1 and folded not in formal_by_fold
    }
    if ambiguous_aliases:
        raise ValueError(
            "net identity preflight: non-port terminal aliases differ only by case "
            f"and have no formal-port provenance: {ambiguous_aliases}"
        )

    all_spellings = sorted(
        {port for port in declared_ports}
        | {spelling for spellings in spellings_by_fold.values() for spelling in spellings}
    )
    post_spellings = {
        spelling
        for counts in terminal_counts_after.values()
        for spelling in counts
    } | set(declared_ports)
    unresolved_split_power = []
    for role, canonical in configured_power.items():
        variants = sorted(
            spelling for spelling in post_spellings if spelling.casefold() == canonical.casefold()
        )
        if variants != [canonical]:
            unresolved_split_power.append(
                {"role": role, "canonical": canonical, "spellings": variants}
            )
    if unresolved_split_power:
        raise ValueError(
            "net identity preflight: split power nets remain after canonicalization: "
            f"{unresolved_split_power}"
        )

    connected_after = Counter()
    for counts in terminal_counts_after.values():
        connected_after.update(counts)
    ports_without_terminals = [
        port for port in declared_ports if connected_after[port] == 0
    ]
    power_like_unclassified = sorted(
        spelling
        for spelling in post_spellings
        if spelling.casefold() in POWER_LIKE_NAMES
        and spelling.casefold()
        not in {
            configured_power["vdd"].casefold(),
            configured_power["vss"].casefold(),
        }
    )

    report = {
        "schema_version": "analog_harness.net_identity_audit.v1",
        "top_cell": top_cell,
        "source_semantics": "SPICE_case_insensitive_nodes",
        "layout_semantics": "MAGICAL_case_sensitive_net_names",
        "declared_ports": declared_ports,
        "all_encountered_net_spellings": all_spellings,
        "casefold_equivalence_classes": {
            folded: sorted(spellings)
            for folded, spellings in sorted(spellings_by_fold.items())
            if len(spellings) > 1
        },
        "terminal_reference_counts_before": _render_counts(terminal_counts_before),
        "terminal_reference_counts_after": _render_counts(terminal_counts_after),
        "configured_power_names": {
            "vdd": str(configured_ports["vdd"]),
            "vss": str(configured_ports["vss"]),
        },
        "canonical_power_names": configured_power,
        "canonical_mapping": dict(sorted(canonical_mapping.items())),
        "canonicalization_provenance": [
            {
                "original": original,
                "canonical": canonical,
                "basis": "case-insensitive SPICE terminal matches unique formal subckt port",
                "scope": "selected_top_subcircuit_terminal_references",
            }
            for original, canonical in sorted(canonical_mapping.items())
        ],
        "unresolved_split_power_nets": unresolved_split_power,
        "ambiguous_aliases": ambiguous_aliases,
        "ports_with_no_connected_device_terminals": ports_without_terminals,
        "power_like_internal_nets_not_classified_as_power": power_like_unclassified,
    }
    return "\n".join(output) + "\n", report


def audit_router_gr_net_identity(
    gr_text: str,
    canonical_power_names: dict[str, str],
) -> dict[str, object]:
    """Verify that a generated MAGICAL ``.gr`` preserves canonical power identity."""

    records: dict[str, list[dict[str, object]]] = {}
    for line_number, raw_line in enumerate(gr_text.splitlines(), start=1):
        tokens = raw_line.split()
        if len(tokens) != 9 or tokens[0] in {"gridStep", "Offset", "symAxis"}:
            continue
        try:
            record = {
                "line": line_number,
                "pin_index": int(tokens[1]),
                "layer": int(tokens[2]),
                "is_power": bool(int(tokens[7])),
                "is_stripe": bool(int(tokens[8])),
            }
        except ValueError as exc:
            raise ValueError(
                f"invalid .gr router pin record at line {line_number}: {raw_line}"
            ) from exc
        records.setdefault(tokens[0], []).append(record)

    configured = {
        role: str(canonical_power_names[role])
        for role in ("vdd", "vss")
        if role in canonical_power_names
    }
    if set(configured) != {"vdd", "vss"}:
        raise ValueError("canonical power names must define both vdd and vss")
    if configured["vdd"] == configured["vss"]:
        raise ValueError("canonical VDD and VSS resolve to the same router net")

    casefold_names: dict[str, list[str]] = {}
    for name in records:
        casefold_names.setdefault(name.casefold(), []).append(name)

    unresolved: dict[str, list[str]] = {}
    non_power_records: dict[str, list[int]] = {}
    for role, canonical in configured.items():
        variants = sorted(casefold_names.get(canonical.casefold(), []))
        if variants != [canonical]:
            unresolved[role] = variants
            continue
        bad_lines = [
            int(item["line"])
            for item in records[canonical]
            if not bool(item["is_power"])
        ]
        if bad_lines:
            non_power_records[canonical] = bad_lines

    ambiguous_signal_aliases = {
        folded: sorted(names)
        for folded, names in casefold_names.items()
        if len(names) > 1
        and folded
        not in {configured["vdd"].casefold(), configured["vss"].casefold()}
    }
    if unresolved:
        raise ValueError(
            f"split or missing canonical power nets in .gr: {unresolved}"
        )
    if non_power_records:
        raise ValueError(
            f"canonical power router records are not marked power: {non_power_records}"
        )
    if ambiguous_signal_aliases:
        raise ValueError(
            "ambiguous case-only ordinary signal aliases in .gr: "
            f"{ambiguous_signal_aliases}"
        )

    return {
        "schema_version": "analog_harness.router_net_identity_audit.v1",
        "canonical_power_names": configured,
        "router_net_names": sorted(records),
        "router_net_count": len(records),
        "power_pin_record_counts": {
            role: len(records[canonical])
            for role, canonical in configured.items()
        },
        "power_stripe_record_counts": {
            role: sum(bool(item["is_stripe"]) for item in records[canonical])
            for role, canonical in configured.items()
        },
        "unresolved_split_power_nets": [],
        "ambiguous_signal_aliases": {},
        "all_power_records_marked_power": True,
    }


def _terminal_positions(tokens: list[str]) -> tuple[list[int], str]:
    if not tokens:
        return [], ""
    first = tokens[0].lower()
    if first.startswith("*") or first.startswith("."):
        return [], ""
    kind = first[0]
    if kind == "m" and len(tokens) >= 6:
        return list(range(1, 5)), "mos"
    if kind == "x":
        model_index = next(
            (
                index
                for index, token in enumerate(tokens[1:], start=1)
                if token.lower().startswith("sky130_fd_pr__")
                or token.lower() in {"nch_mac", "pch_mac"}
            ),
            None,
        )
        if model_index is not None and model_index >= 5:
            return list(range(1, model_index)), "mos"
        return [], ""
    if kind in {"r", "c", "l"} and len(tokens) >= 4:
        return [1, 2], "passive"
    if kind in {"i", "v"} and len(tokens) >= 4:
        return [1, 2], "independent_source"
    return [], ""


def _render_counts(counts: dict[str, Counter[str]]) -> dict[str, dict[str, int]]:
    return {
        category: dict(sorted(values.items()))
        for category, values in sorted(counts.items())
    }
