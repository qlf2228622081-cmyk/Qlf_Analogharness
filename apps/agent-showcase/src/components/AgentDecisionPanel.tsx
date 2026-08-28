import type { WorkflowState } from "../state/workflowReducer";

const actionLabels: Record<string, string> = {
  read_netlist: "读取网表",
  start_grpo: "启动 GRPO",
  run_grpo: "回到 GRPO sizing",
  select_candidate: "选择候选",
  inspect_physical_failure: "检查物理阶段失败",
  run_magical_layout: "调用 MAGICAL 生成版图",
  run_signoff: "执行物理验证",
  run_post_sim: "执行后仿真",
  retry_layout: "返回版图生成",
  proceed_post_layout: "进入后仿真验证",
  stop_success: "闭环完成",
  stop: "终止当前闭环",
  quarantine_candidate: "隔离当前候选",
};

const dialogueCopy: Record<string, string> = {
  read_netlist: "我已经读取 ota_core 网表。这个任务会从 L0 推进到 L6：先完成 sizing 与前仿真，再进入版图、DRC/LVS/PEX 和后仿验证。",
  start_grpo: "我先调用 GRPO 做 MOS sizing 搜索。这里固定 bias，只搜索 W/NF，让候选先满足 GBW、增益、相位裕度和功耗约束。",
  select_candidate: "GRPO 返回了可行候选。我会把通过前仿真的 sizing 交给 MAGICAL，检查它能不能真正落到物理版图上。",
  inspect_physical_failure: "MAGICAL 版图生成在 L3 停止；我先不继续 PEX，避免基于不完整版图做后仿。",
  run_grpo: "这个失败更像是 sizing 与物理实现不匹配。现在回到 GRPO，搜索一个性能可行、也更容易完成布局布线的 MOS sizing。",
  run_magical_layout: "新的候选已经选出。我继续调用 MAGICAL 生成 floorplan、placement、routing 和最终 GDS。",
  run_signoff: "版图已经生成。下一步跑 DRC/LVS/PEX，确认它不仅能画出来，而且能通过物理签核并提取寄生。",
  run_post_sim: "寄生网表已经准备好。现在用后仿真检查版图寄生之后的 GBW、增益、相位裕度和功耗。",
  stop_success: "已恢复到 L6，DRC/LVS/PEX 与后仿验证都通过了，闭环可以停止。",
};

export function AgentDecisionPanel({ state }: { state: WorkflowState }) {
  const decisions = state.agentDecisions;
  return (
    <section className="cockpit-card agent-card" aria-labelledby="agent-panel-title">
      <header><span>AGENT LIVE DIALOGUE</span><i className={decisions.length ? "active" : ""} /></header>
      <h2 id="agent-panel-title">ChipMind Fusion Agent</h2>
      {decisions.length ? (
        <div className="agent-dialogue">
          {decisions.map((decision, index) => (
            <article className="agent-message" key={`${decision.sequence}-${decision.action}`}>
              <div className="message-avatar" aria-hidden="true">CM</div>
              <div className="message-bubble">
                <p>{dialogueCopy[decision.action] ?? (decision.rationale || decision.observation)}</p>
                <div className="message-meta">
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <small>{actionLabels[decision.action] ?? decision.action}</small>
                  <code>EVENT #{decision.sequence}</code>
                </div>
              </div>
            </article>
          ))}
          <div className="thinking-line" aria-label="Agent 正在同步下一步">
            <span />
            <span />
            <span />
            <small>Agent 正在同步工具状态</small>
          </div>
        </div>
      ) : (
        <div className="agent-dialogue">
          <article className="agent-message">
            <div className="message-avatar" aria-hidden="true">CM</div>
            <div className="message-bubble">
              <p>等待电路输入。拿到网表后，我会读取结构、检查约束，并选择第一步工具调用。</p>
              <div className="message-meta">
                <span>00</span>
                <small>等待输入</small>
              </div>
            </div>
          </article>
        </div>
      )}
    </section>
  );
}
