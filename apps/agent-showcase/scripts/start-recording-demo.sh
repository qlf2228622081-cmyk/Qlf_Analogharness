#!/usr/bin/env bash
set -euo pipefail

WORKSPACE="/home/qlf/IOT"
PCS_ROOT="$WORKSPACE/tools/main-harness"
APP_ROOT="$WORKSPACE/apps/agent-showcase"
HARNESS_PYTHON="/home/qlf/anaconda3/envs/Harness/bin/python"
DEFAULT_SKY130A="/home/qlf/.ciel/ciel/sky130/versions/7b70722e33c03fcb5dabcf4d479fb0822d9251c9/sky130A"
RUNS_ROOT="$WORKSPACE/runs/agent-showcase/recording_run"
SELECTION="$WORKSPACE/runs/agent-showcase/boundary_scan/selection.json"
DEMO_TRACE=""
DEMO_EVENT_DELAY="1.05"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --run-root)
            RUNS_ROOT="$2"
            shift 2
            ;;
        --selection)
            SELECTION="$2"
            shift 2
            ;;
        --chipmind-trace)
            DEMO_TRACE="chipmind"
            shift
            ;;
        --trace-delay)
            DEMO_EVENT_DELAY="$2"
            shift 2
            ;;
        *)
            echo "unknown argument: $1" >&2
            exit 2
            ;;
    esac
done

for required in "$PCS_ROOT" "$APP_ROOT" "$HARNESS_PYTHON" "$DEFAULT_SKY130A"; do
    if [[ ! -e "$required" ]]; then
        echo "required path is missing: $required" >&2
        exit 2
    fi
done
if [[ "$DEMO_TRACE" != "chipmind" && ! -f "$SELECTION" ]]; then
    echo "frozen boundary selection is missing: $SELECTION" >&2
    echo "run workflow-boundary-scan before recording rehearsal" >&2
    exit 2
fi

mkdir -p "$RUNS_ROOT"
if [[ -f "$WORKSPACE/config/local.env" ]]; then
    source "$WORKSPACE/config/local.env"
fi
export IOT_WORKSPACE="$WORKSPACE"
export PCS_HARNESS_ROOT="$PCS_ROOT"
export PCS_HARNESS_PYTHON="$HARNESS_PYTHON"
export PCS_WORKFLOW_RUNS_ROOT="$RUNS_ROOT"
export PCS_WORKFLOW_BOUNDARY_SELECTION="$SELECTION"
export PCS_WORKFLOW_DEMO_TRACE="$DEMO_TRACE"
export PCS_WORKFLOW_DEMO_EVENT_DELAY="$DEMO_EVENT_DELAY"
export PCS_WORKFLOW_HOST="127.0.0.1"
export PCS_WORKFLOW_PORT="8103"
export SKY130A="${SKY130A:-$DEFAULT_SKY130A}"
export MAGICAL_ANAROUTE_PYTHONPATH="${MAGICAL_ANAROUTE_PYTHONPATH:-/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module}"

cleanup() {
    local status=$?
    trap - EXIT INT TERM
    if [[ -n "${API_PID:-}" ]]; then kill "$API_PID" 2>/dev/null || true; fi
    if [[ -n "${WEB_PID:-}" ]]; then kill "$WEB_PID" 2>/dev/null || true; fi
    wait "${API_PID:-}" "${WEB_PID:-}" 2>/dev/null || true
    exit "$status"
}
trap cleanup EXIT INT TERM

cd "$APP_ROOT"
"$HARNESS_PYTHON" backend/app.py &
API_PID=$!
pnpm dev --host 127.0.0.1 --port 3103 &
WEB_PID=$!

echo "Agent Showcase: http://127.0.0.1:3103/"
echo "Live API: http://127.0.0.1:8103/"
if [[ "$DEMO_TRACE" == "chipmind" ]]; then
    echo "Trace mode: ChipMind Fusion Agent deterministic evidence trace"
    echo "Trace delay: ${DEMO_EVENT_DELAY}s per event"
fi
echo "No circuit run starts until the verified OTA netlist is submitted in the browser."
wait -n "$API_PID" "$WEB_PID"
