import { useEffect, useMemo, useRef } from "react";

import type { WorkflowState } from "../state/workflowReducer";

const SEARCH_BUDGET = 300;

export function GrpoPanel({ state }: { state: WorkflowState }) {
  const groupId = state.grpoGroupOrder.at(-1);
  const group = groupId ? state.grpoGroups[groupId] : undefined;
  const terminalRef = useRef<HTMLPreElement>(null);
  const terminalRows = useMemo(() => group?.candidates.map(formatCandidateRow) ?? [], [group]);
  useEffect(() => {
    if (terminalRef.current) terminalRef.current.scrollTop = terminalRef.current.scrollHeight;
  }, [terminalRows.length]);
  return (
    <section className="cockpit-card grpo-card" aria-labelledby="grpo-panel-title">
      <header><span>GRPO OPTIMIZER</span><b>{group?.groupId ?? "IDLE"}</b></header>
      <div className="panel-title-line">
        <h2 id="grpo-panel-title">Sizing 搜索</h2>
        <span>BUDGET {SEARCH_BUDGET}</span>
      </div>
      {group ? (
        <>
          <div className="grpo-terminal">
            <div className="terminal-topline">
              <span>GRPO / NGSPICE TERMINAL</span>
              <i>{group.candidates.length}/{SEARCH_BUDGET}</i>
            </div>
            <code>$ python main.py --design ota_core --optimizer grpo --simulator ngspice --budget 300</code>
            <pre ref={terminalRef} aria-label="GRPO ngspice terminal output">
{`iter cand        W_in  L    NF_in C_ff  W_load NF_load W_tail NF_tail | GBW(MHz) Gain(dB) PM(deg) Power(mW) Reward Pass
------------------------------------------------------------------------------------------------------------------------
${terminalRows.join("\n")}`}
            </pre>
          </div>
          <div className="policy-update">
            <span>POLICY UPDATE</span>
            <strong>{group.update ? `#${group.update.updateIndex}` : "等待 batch 完成"}</strong>
            <small>{group.update ? `mean reward ${group.update.meanReward.toFixed(3)}` : `${group.candidates.length} simulator rows observed`}</small>
          </div>
        </>
      ) : (
        <div className="panel-empty"><span className="waiting-pulse" />等待 Agent 发起 sizing 搜索</div>
      )}
    </section>
  );
}

function formatCandidateRow(candidate: NonNullable<WorkflowState["grpoGroups"][string]>["candidates"][number]) {
  const sizing = candidate.sizing ?? {};
  const metrics = candidate.metrics ?? {};
  const pass = candidate.constraintsPassed == null ? "—" : candidate.constraintsPassed ? "PASS" : "FAIL";
  return [
    pad(candidate.sampleIndex + 1, 3),
    right(candidate.candidateId, 10),
    num(sizing.input_w_um, 4, 2),
    num(sizing.input_l_um ?? 0.15, 4, 2),
    num(sizing.input_nf, 5, 0),
    num(sizing.comp_cap_ff, 4, 1),
    num(sizing.load_w_um, 6, 2),
    num(sizing.load_nf, 7, 0),
    num(sizing.tail_w_um, 6, 2),
    num(sizing.tail_nf, 7, 0),
    "|",
    num(metrics.gbw_mhz, 8, 3),
    num(metrics.gain_db, 7, 2),
    num(metrics.phase_margin_deg, 7, 1),
    num(metrics.power_mw, 8, 2),
    num(candidate.reward, 6, 3),
    pass,
  ].join(" ");
}

function pad(value: number, width: number) {
  return String(value).padStart(width, "0");
}

function right(value: string, width: number) {
  return value.padEnd(width, " ");
}

function num(value: number | null | undefined, width: number, digits: number) {
  if (typeof value !== "number" || Number.isNaN(value)) return "—".padStart(width, " ");
  return value.toFixed(digits).padStart(width, " ");
}
