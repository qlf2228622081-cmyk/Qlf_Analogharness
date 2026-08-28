"""Persistent candidate state and evidence logging."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import EvidencePacket


class CandidateStore:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "evidence").mkdir(exist_ok=True)

    def next_candidate_id(self) -> str:
        max_idx = 0
        for path in self.root.glob("cand_*"):
            try:
                max_idx = max(max_idx, int(path.name.split("_", 1)[1]))
            except (IndexError, ValueError):
                continue
        return f"cand_{max_idx + 1:04d}"

    def append_evidence(self, packet: EvidencePacket) -> None:
        events_path = self.root / "evidence" / "events.jsonl"
        with events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(packet.to_dict(), sort_keys=True) + "\n")

        candidate_events = self.root / packet.candidate_id / "evidence.jsonl"
        candidate_events.parent.mkdir(parents=True, exist_ok=True)
        with candidate_events.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(packet.to_dict(), sort_keys=True) + "\n")

    def create_attempt(self, candidate_id: str) -> str:
        """Create a fresh append-only attempt for a candidate."""

        attempts_dir = self.root / candidate_id / "attempts"
        attempts_dir.mkdir(parents=True, exist_ok=True)
        max_idx = 0
        for path in attempts_dir.glob("attempt_*"):
            try:
                max_idx = max(max_idx, int(path.name.split("_", 1)[1]))
            except (IndexError, ValueError):
                continue
        attempt_id = f"attempt_{max_idx + 1:04d}"
        (attempts_dir / attempt_id).mkdir()
        return attempt_id

    def write_attempt_state(
        self,
        candidate_id: str,
        attempt_id: str,
        state: dict[str, Any],
    ) -> None:
        """Persist an attempt state without replacing completed evidence."""

        attempt_dir = self.root / candidate_id / "attempts" / attempt_id
        if not attempt_dir.is_dir():
            raise FileNotFoundError(f"attempt does not exist: {attempt_dir}")
        state_path = attempt_dir / "state.json"
        if state_path.exists():
            existing = json.loads(state_path.read_text(encoding="utf-8"))
            if existing.get("status") in {
                "completed",
                "failed",
                "runtime_blocked",
                "quarantined",
            }:
                raise FileExistsError(f"completed attempt is immutable: {state_path}")
        payload = dict(state)
        payload["candidate_id"] = candidate_id
        payload["attempt_id"] = attempt_id
        state_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def append_attempt_evidence(
        self,
        packet: EvidencePacket,
        attempt_id: str,
    ) -> None:
        """Append evidence to global, candidate, and attempt event streams."""

        self.append_evidence(packet)
        attempt_events = (
            self.root
            / packet.candidate_id
            / "attempts"
            / attempt_id
            / "evidence.jsonl"
        )
        if not attempt_events.parent.is_dir():
            raise FileNotFoundError(f"attempt does not exist: {attempt_events.parent}")
        with attempt_events.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(packet.to_dict(), sort_keys=True) + "\n")

    def read_attempt_states(self, candidate_id: str) -> list[dict[str, Any]]:
        states: list[dict[str, Any]] = []
        pattern = self.root / candidate_id / "attempts"
        for state_path in sorted(pattern.glob("attempt_*/state.json")):
            states.append(json.loads(state_path.read_text(encoding="utf-8")))
        return states

    def write_candidate_state(self, candidate_id: str, state: dict[str, Any]) -> None:
        candidate_dir = self.root / candidate_id
        candidate_dir.mkdir(parents=True, exist_ok=True)
        (candidate_dir / "state.json").write_text(
            json.dumps(state, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def read_candidate_states(self) -> list[dict[str, Any]]:
        states: list[dict[str, Any]] = []
        for state_path in sorted(self.root.glob("cand_*/state.json")):
            states.append(json.loads(state_path.read_text(encoding="utf-8")))
        return states
