from __future__ import annotations

import argparse
import json
from pathlib import Path

from .net_identity import audit_router_gr_net_identity


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit canonical power-net identity in a MAGICAL .gr file."
    )
    parser.add_argument("--gr", type=Path, required=True)
    parser.add_argument("--vdd", required=True)
    parser.add_argument("--vss", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    audit = audit_router_gr_net_identity(
        args.gr.read_text(encoding="utf-8"),
        {"vdd": args.vdd, "vss": args.vss},
    )
    audit["gr_path"] = str(args.gr.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(audit, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
