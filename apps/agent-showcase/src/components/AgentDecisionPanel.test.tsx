import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AgentDecisionPanel } from "./AgentDecisionPanel";
import { initialWorkflowState, type WorkflowState } from "../state/workflowReducer";

describe("AgentDecisionPanel", () => {
  it("renders a warm ordered Agent dialogue instead of audit labels and machine codes", () => {
    const state: WorkflowState = {
      ...initialWorkflowState("run_demo"),
      agentDecisions: [
        {
          candidateId: "scan_0025",
          observation: "MAGICAL layout pipeline exit status 1",
          judgment: "physical_layout_failure",
          action: "inspect_physical_failure",
          reasonCode: "layout_pipeline_failed",
          rationale: "No extracted netlist was produced.",
          sequence: 3,
        },
        {
          candidateId: "cand_0001",
          observation: "Recovered candidate reaches L6",
          judgment: "closure_success",
          action: "stop_success",
          reasonCode: "l6_closed",
          rationale: "DRC/LVS/PEX/post-layout checks are complete.",
          sequence: 9,
        },
      ],
    };

    render(<AgentDecisionPanel state={state} />);

    expect(screen.getByText("ChipMind Fusion Agent")).toBeVisible();
    expect(screen.getByText("MAGICAL 版图生成在 L3 停止；我先不继续 PEX，避免基于不完整版图做后仿。")).toBeVisible();
    expect(screen.getByText("已恢复到 L6，DRC/LVS/PEX 与后仿验证都通过了，闭环可以停止。")).toBeVisible();
    expect(screen.getByText(/EVENT #3/)).toBeVisible();
    expect(screen.getByText(/EVENT #9|EVENT #17/)).toBeVisible();
    expect(screen.queryByText("观察")).not.toBeInTheDocument();
    expect(screen.queryByText("归因")).not.toBeInTheDocument();
    expect(screen.queryByText("依据")).not.toBeInTheDocument();
    expect(screen.queryByText("physical_layout_failure")).not.toBeInTheDocument();
  });
});
