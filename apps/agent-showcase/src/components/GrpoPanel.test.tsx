import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { GrpoPanel } from "./GrpoPanel";
import { initialWorkflowState, type WorkflowState } from "../state/workflowReducer";

describe("GrpoPanel", () => {
  it("renders GRPO/ngspice as a scrolling terminal with sizing and performance columns", () => {
    const state: WorkflowState = {
      ...initialWorkflowState("run_demo"),
      grpoGroupOrder: ["recovery_group_001"],
      grpoGroups: {
        recovery_group_001: {
          groupId: "recovery_group_001",
          candidates: [
            {
              candidateId: "cand_0001",
              sampleIndex: 0,
              reward: 0.1729,
              constraintsPassed: true,
              sizing: {
                input_w_um: 1.26,
                input_l_um: 0.15,
                input_nf: 2,
                load_w_um: 1.26,
                load_nf: 2,
                tail_w_um: 1.26,
                tail_nf: 2,
                comp_cap_ff: 12,
              },
              metrics: {
                gbw_mhz: 9.564,
                gain_db: 17.29,
                phase_margin_deg: 96.1,
                power_mw: 36.14,
              },
            },
          ],
          update: { updateIndex: 1, meanReward: 0.1729 },
        },
      },
    };

    render(<GrpoPanel state={state} />);

    expect(screen.getByText("GRPO / NGSPICE TERMINAL")).toBeVisible();
    expect(screen.getByText(/python main.py --design ota_core --optimizer grpo --simulator ngspice --budget 300/)).toBeVisible();
    expect(screen.getByText(/iter\s+cand\s+W_in\s+L\s+NF_in\s+C_ff/)).toBeVisible();
    expect(screen.getByText(/001\s+cand_0001\s+1.26\s+0.15\s+2\s+12.0/)).toBeVisible();
    expect(screen.getByText(/9.564\s+17.29\s+96.1\s+36.14\s+0.173\s+PASS/)).toBeVisible();
  });
});
