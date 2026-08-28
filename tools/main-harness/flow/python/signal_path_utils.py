"""Helpers for filtering placer signal-path heuristics."""

from __future__ import annotations


def filter_signal_paths(pin_name_paths, cell_name_paths, valid_lookup):
    """Keep only current-flow paths whose (cell, pin-name) points are all valid."""
    kept_pin_paths = []
    kept_cell_paths = []

    for pin_path, cell_path in zip(pin_name_paths, cell_name_paths):
        if len(pin_path) != len(cell_path):
            continue
        if all(valid_lookup.get((cell_name, pin_name), False) for pin_name, cell_name in zip(pin_path, cell_path)):
            kept_pin_paths.append(pin_path)
            kept_cell_paths.append(cell_path)

    return kept_pin_paths, kept_cell_paths


def valid_net_indices(subckt):
    """Return net indices backed by valid pins only."""
    valid_by_net = {}
    for pin_idx in range(subckt.numPins()):
        pin = subckt.pin(pin_idx)
        valid_by_net[pin.netIdx] = pin.valid
    return [net_idx for net_idx in range(subckt.numNets()) if valid_by_net.get(net_idx, True)]
