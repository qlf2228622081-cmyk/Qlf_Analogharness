#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
IOT_ROOT="$(cd "$REPO_ROOT/../.." && pwd)"
ENV_SCRIPT="${IOT_ROOT}/scripts/env/magical_sky130_env.sh"

if [[ -f "$ENV_SCRIPT" ]]; then
    # shellcheck source=/dev/null
    source "$ENV_SCRIPT"
fi

MANIFEST="${1:-}"
OUT_DIR="${2:-}"

if [[ -z "$MANIFEST" || -z "$OUT_DIR" ]]; then
    echo "Usage: run_local_ab_magic_extract.sh <manifest.json> <out-dir>" >&2
    exit 2
fi

if [[ "$MANIFEST" != /* ]]; then
    MANIFEST="$REPO_ROOT/$MANIFEST"
fi
if [[ "$OUT_DIR" != /* ]]; then
    OUT_DIR="$REPO_ROOT/$OUT_DIR"
fi

[[ -f "$MANIFEST" ]] || { echo "manifest not found: $MANIFEST" >&2; exit 2; }
[[ -n "${SKY130A:-}" ]] || { echo "SKY130A is not set" >&2; exit 2; }
MAGICRC="$SKY130A/libs.tech/magic/sky130A.magicrc"
[[ -f "$MAGICRC" ]] || { echo "Magic rcfile not found: $MAGICRC" >&2; exit 2; }
command -v magic >/dev/null 2>&1 || { echo "magic not found in PATH" >&2; exit 2; }

mkdir -p "$OUT_DIR"

mapfile -t CASES < <(
    python3 - "$MANIFEST" <<'PY'
import json
import sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
print(f"baseline\t{manifest['baseline_gds']}\t{manifest['cell']}")
for variant in manifest.get("variants", []):
    print(f"{variant['variant']}\t{variant['gds']}\t{manifest['cell']}")
PY
)

for row in "${CASES[@]}"; do
    IFS=$'\t' read -r name gds cell <<< "$row"
    if [[ "$gds" != /* ]]; then
        gds="$REPO_ROOT/$gds"
    fi
    [[ -f "$gds" ]] || { echo "GDS not found for $name: $gds" >&2; exit 2; }
    case_dir="$OUT_DIR/$name"
    mkdir -p "$case_dir"
    tcl="$case_dir/magic_extract.tcl"
    log="$case_dir/magic_extract.log"
    cat > "$tcl" <<EOF
puts "LOCAL_AB_MAGIC_EXTRACT: $name"
gds read $gds
if {[catch {load $cell} load_error]} {
    puts stderr "ERROR: failed to load $cell"
    puts stderr \$load_error
    quit -noprompt
}
select top cell
extract all
ext2spice lvs
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice
quit -noprompt
EOF
    echo "RUN: $name"
    (
        cd "$case_dir"
        rm -f "${cell}.ext" "${cell}.spice" "${cell}.sp"
        magic -dnull -noconsole -rcfile "$MAGICRC" "$tcl" > "$log" 2>&1
    )
done

python3 - "$MANIFEST" "$OUT_DIR" <<'PY'
import json
import sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
out_dir = Path(sys.argv[2])
cell = manifest["cell"]
cases = [{"variant": "baseline", "gds": manifest["baseline_gds"]}] + list(manifest.get("variants", []))
summary = {
    "schema_version": "local_ab_magic_extract_run.v1",
    "manifest": str(Path(sys.argv[1])),
    "cell": cell,
    "cases": [],
}
for case in cases:
    name = case["variant"]
    case_dir = out_dir / name
    summary["cases"].append(
        {
            "variant": name,
            "gds": case.get("gds", ""),
            "out_dir": str(case_dir),
            "magic_log": str(case_dir / "magic_extract.log"),
            "magic_ext": str(case_dir / f"{cell}.ext"),
            "spice": str(case_dir / f"{cell}.spice"),
            "magic_ext_exists": (case_dir / f"{cell}.ext").exists(),
            "spice_exists": (case_dir / f"{cell}.spice").exists() or (case_dir / f"{cell}.sp").exists(),
        }
    )
(out_dir / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(out_dir / "run_summary.json")
PY
