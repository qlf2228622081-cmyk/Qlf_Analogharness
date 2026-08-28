export type Lang = "zh" | "en";

const dict: Record<string, Record<Lang, string>> = {
  // ── Header ──
  "融智芯": { zh: "融智芯", en: "融智芯" },
  "模拟芯片设计服务平台": { zh: "模拟芯片设计服务平台", en: "Analog Chip Design Services Platform" },
  "首页": { zh: "首页", en: "Home" },
  "服务详情": { zh: "服务详情", en: "Services" },
  "设计服务": { zh: "设计服务", en: "Design Services" },
  "购买记录": { zh: "购买记录", en: "Orders" },
  "登录/注册": { zh: "登录/注册", en: "Login / Sign Up" },
  "我的咨询": { zh: "我的咨询", en: "My Consultations" },
  "返回服务详情": { zh: "返回服务详情", en: "Back to Services" },
  "当前咨询": { zh: "当前咨询", en: "Current Consultation" },
  "未开始": { zh: "未开始", en: "Not Started" },
  "请描述您的芯片设计需求": { zh: "请描述您的芯片设计需求", en: "Describe your chip design needs" },
  "意向服务": { zh: "意向服务", en: "Service of Interest" },
  "资料状态": { zh: "资料状态", en: "Materials" },
  "未提交": { zh: "未提交", en: "Not Submitted" },
  "对接运营": { zh: "对接运营", en: "Service Coordinator" },
  "待分配": { zh: "待分配", en: "Pending Assignment" },
  "咨询功能暂未开放": { zh: "咨询功能暂未开放", en: "Consultation messaging is not yet available" },
  "添加附件": { zh: "添加附件", en: "Attach file" },
  "发送": { zh: "发送", en: "Send" },

  // ── Footer ──
  "联系我们": { zh: "联系我们", en: "Contact" },
  "关于我们": { zh: "关于我们", en: "About" },
  "常见问题": { zh: "常见问题", en: "FAQ" },
  "演示占位邮箱：contact@analog-circuit-platform.local": {
    zh: "演示占位邮箱：contact@analog-circuit-platform.local",
    en: "Demo placeholder email: contact@analog-circuit-platform.local",
  },
  "版权所有 © 2026": { zh: "版权所有 © 2026", en: "© 2026 All Rights Reserved" },

  // ── Hero ──
  "模拟电路设计服务": { zh: "模拟电路设计服务", en: "Analog Circuit Design" },
  "从参数到版图，一站式交付。": { zh: "从参数到版图，一站式交付。", en: "From schematic to layout, delivered end-to-end." },
  "覆盖参数设计、版图生成、物理验证与后仿真——前端到后端三类服务，按需选择或全流程托管。": {
    zh: "覆盖参数设计、版图生成、物理验证与后仿真——前端到后端三类服务，按需选择或全流程托管。",
    en: "Parameter optimization, layout generation, physical verification, and post-layout simulation — three service tiers, from modular to full turnkey.",
  },
  "查看设计服务": { zh: "查看设计服务", en: "Explore Services" },
  "了解交付流程": { zh: "了解交付流程", en: "How We Deliver" },

  // ── Service Section ──
  "服务内容": { zh: "服务内容", en: "What We Offer" },
  "三类服务，覆盖模拟电路设计全流程": { zh: "三类服务，覆盖模拟电路设计全流程", en: "Three service tiers covering the full analog design flow" },
  "从参数优化到版图验证，从单点服务到完整方案，按需灵活组合。": {
    zh: "从参数优化到版图验证，从单点服务到完整方案，按需灵活组合。",
    en: "From parameter optimization to layout verification — use standalone or combine for a complete solution.",
  },
  "服务范围": { zh: "服务范围", en: "Scope" },
  "了解详情": { zh: "了解详情", en: "Learn More" },
  "暂无图片": { zh: "暂无图片", en: "No image available" },

  // ── ServicesPage ──
  "返回首页": { zh: "返回首页", en: "Back to Home" },
  "服务介绍": { zh: "服务介绍", en: "Service Overview" },
  "以下为三类服务的详细说明，包括服务流程、交付物与咨询方式。": {
    zh: "以下为三类服务的详细说明，包括服务流程、交付物与咨询方式。",
    en: "Detailed breakdowns of our three service tiers, including workflows, deliverables, and how to get started.",
  },
  "服务流程": { zh: "服务流程", en: "Workflow" },
  "交付物": { zh: "交付物", en: "Deliverables" },
  "购买服务": { zh: "购买服务", en: "Purchase" },
  "服务咨询": { zh: "服务咨询", en: "Inquire" },
  "预览": { zh: "预览", en: "preview" },
  "不确定哪种服务适合您？": { zh: "不确定哪种服务适合您？", en: "Not sure which service fits your needs?" },
  "联系我们的团队，根据您的具体需求推荐合适方案。": { zh: "联系我们的团队，根据您的具体需求推荐合适方案。", en: "Contact our team and we'll recommend the right approach for your project." },
  "联系咨询": { zh: "联系咨询", en: "Contact Us" },

  // ── CaseShowcase ──
  "已完成案例展示": { zh: "已完成案例展示", en: "Verified Cases" },
  "真实验证流程，诚实展示DRC/LVS/PEX状态。后续随着实验推进持续更新。": {
    zh: "真实验证流程，诚实展示DRC/LVS/PEX状态。后续随着实验推进持续更新。",
    en: "Real verification results — DRC, LVS, and PEX status honestly reported. Continuously updated as experiments progress.",
  },
  "已完成": { zh: "已完成", en: "Completed" },
  "进行中": { zh: "进行中", en: "In Progress" },
  "计划中": { zh: "计划中", en: "Planned" },

  // ── ValidationStatusBoard ──
  "真实验证流程，诚实展示当前进度": { zh: "真实验证流程，诚实展示当前进度", en: "Real verification pipeline — current progress shown honestly." },

  // ── Tweaks ──
  "切换案例查看不同验证状态": { zh: "切换案例查看不同验证状态", en: "Switch cases to view different verification statuses." },

  // ── Services data ──
  "前端服务": { zh: "前端服务", en: "Front-End Service" },
  "参数优化 / 工艺迁移": { zh: "参数优化 / 工艺迁移", en: "Parametric Optimization / Process Migration" },
  "电路参数自动化优化与工艺迁移。给定拓扑和指标，输出优化后的网表和仿真报告。": {
    zh: "电路参数自动化优化与工艺迁移。给定拓扑和指标，输出优化后的网表和仿真报告。",
    en: "Automated parameter optimization and process migration. Provide a topology and specs — receive an optimized netlist and simulation report.",
  },
  "网表参数优化": { zh: "网表参数优化", en: "Netlist Parameter Optimization" },
  "工艺节点迁移": { zh: "工艺节点迁移", en: "Process Node Migration" },
  "交付优化网表和性能仿真报告，适合设计初期快速验证": {
    zh: "交付优化网表和性能仿真报告，适合设计初期快速验证",
    en: "Delivers optimized netlist and performance simulation report — ideal for early-stage design validation.",
  },
  "基于您的电路拓扑和性能指标，自动完成器件宽长比、偏置电流和补偿网络等参数优化，覆盖增益、带宽、功耗、相位裕度等关键指标的闭环验证。同时支持跨工艺节点迁移，让同一拓扑在不同 PDK 之间快速复用。": {
    zh: "基于您的电路拓扑和性能指标，自动完成器件宽长比、偏置电流和补偿网络等参数优化，覆盖增益、带宽、功耗、相位裕度等关键指标的闭环验证。同时支持跨工艺节点迁移，让同一拓扑在不同 PDK 之间快速复用。",
    en: "Based on your circuit topology and performance targets, we automatically optimize device dimensions, bias currents, and compensation networks across gain, bandwidth, power, and phase margin — with closed-loop validation. Cross-PDK process migration is also supported.",
  },

  // workflow steps — frontend
  "需求分析": { zh: "需求分析", en: "Requirements Analysis" },
  "明确电路拓扑、性能指标、工艺节点": { zh: "明确电路拓扑、性能指标、工艺节点", en: "Define circuit topology, performance targets, and process node." },
  "参数优化": { zh: "参数优化", en: "Parameter Optimization" },
  "自动完成宽长比、偏置电流、补偿电容等参数优化": { zh: "自动完成宽长比、偏置电流、补偿电容等参数优化", en: "Automated optimization of device sizes, bias currents, and compensation." },
  "仿真验证": { zh: "仿真验证", en: "Simulation Verification" },
  "运行交流/直流/瞬态仿真，验证性能是否达标": { zh: "运行交流/直流/瞬态仿真，验证性能是否达标", en: "AC, DC, and transient simulations to verify performance targets." },
  "迭代调优": { zh: "迭代调优", en: "Iterative Tuning" },
  "根据仿真结果微调参数，直至全部指标满足要求": { zh: "根据仿真结果微调参数，直至全部指标满足要求", en: "Fine-tune parameters based on simulation results until all specs are met." },
  "交付报告": { zh: "交付报告", en: "Delivery" },
  "输出参数优化结果、性能报告和仿真数据": { zh: "输出参数优化结果、性能报告和仿真数据", en: "Deliver optimized parameters, performance report, and simulation data." },

  // deliverables — frontend
  "优化后的网表文件": { zh: "优化后的网表文件", en: "Optimized netlist" },
  "性能仿真报告": { zh: "性能仿真报告", en: "Performance simulation report" },
  "参数调整建议": { zh: "参数调整建议", en: "Parameter tuning recommendations" },
  "工艺迁移兼容性说明": { zh: "工艺迁移兼容性说明", en: "Process migration compatibility notes" },

  // backend service
  "后端服务": { zh: "后端服务", en: "Back-End Service" },
  "版图生成 / 布局布线": { zh: "版图生成 / 布局布线", en: "Layout Generation / Place & Route" },
  "模拟版图自动生成与物理验证。从网表出发，交付通过 DRC/LVS/PEX 检查的 GDS。": {
    zh: "模拟版图自动生成与物理验证。从网表出发，交付通过 DRC/LVS/PEX 检查的 GDS。",
    en: "Automated analog layout generation and physical verification. From netlist to DRC/LVS/PEX-clean GDS.",
  },
  "自动版图生成": { zh: "自动版图生成", en: "Automated Layout Generation" },
  "布局布线优化": { zh: "布局布线优化", en: "Place & Route Optimization" },
  "交付通过物理验证的 GDS 和完整验证报告": {
    zh: "交付通过物理验证的 GDS 和完整验证报告",
    en: "Delivers physically-verified GDS and full verification report.",
  },
  "从网表自动生成模拟版图，完成器件匹配与对称约束下的布局布线。经过 DRC（设计规则检查）、LVS（网表一致性检查）和 PEX（寄生参数提取）三级验证，确保版图可流片，最终交付 GDS 文件与完整验证报告。": {
    zh: "从网表自动生成模拟版图，完成器件匹配与对称约束下的布局布线。经过 DRC（设计规则检查）、LVS（网表一致性检查）和 PEX（寄生参数提取）三级验证，确保版图可流片，最终交付 GDS 文件与完整验证报告。",
    en: "Automated analog layout from netlist with device matching and symmetry constraints. Three-stage verification — DRC, LVS, and PEX — ensures tapeout readiness. Final deliverable: GDS + full verification report.",
  },

  // workflow steps — backend
  "版图生成": { zh: "版图生成", en: "Layout Generation" },
  "基于网表自动生成模拟版图，支持器件匹配和对称约束": { zh: "基于网表自动生成模拟版图，支持器件匹配和对称约束", en: "Auto-generate analog layout from netlist with device matching and symmetry constraints." },
  "布局优化": { zh: "布局优化", en: "Placement Optimization" },
  "优化器件摆放，减少寄生效应和面积开销": { zh: "优化器件摆放，减少寄生效应和面积开销", en: "Optimize device placement to reduce parasitics and area." },
  "布线完成": { zh: "布线完成", en: "Routing" },
  "自动布线并优化关键路径，满足电流密度和IR压降要求": { zh: "自动布线并优化关键路径，满足电流密度和IR压降要求", en: "Auto-route with critical-path optimization, meeting current-density and IR-drop requirements." },
  "DRC验证": { zh: "DRC验证", en: "DRC Verification" },
  "设计规则检查，确保版图符合工艺厂物理规则": { zh: "设计规则检查，确保版图符合工艺厂物理规则", en: "Design Rule Check — ensure layout meets foundry physical rules." },
  "LVS验证": { zh: "LVS验证", en: "LVS Verification" },
  "版图与原理图一致性检查，确保电路逻辑正确": { zh: "版图与原理图一致性检查，确保电路逻辑正确", en: "Layout vs. Schematic check — ensure circuit logic is preserved." },
  "PEX提取": { zh: "PEX提取", en: "PEX Extraction" },
  "寄生参数提取，为后仿真提供精确的寄生网络": { zh: "寄生参数提取，为后仿真提供精确的寄生网络", en: "Parasitic extraction for accurate post-layout simulation." },
  "GDS交付": { zh: "GDS交付", en: "GDS Delivery" },
  "输出最终GDS文件和完整验证报告": { zh: "输出最终GDS文件和完整验证报告", en: "Deliver final GDS and full verification report." },

  // deliverables — backend
  "GDS版图文件": { zh: "GDS版图文件", en: "GDS layout file" },
  "DRC/LVS/PEX验证报告": { zh: "DRC/LVS/PEX验证报告", en: "DRC/LVS/PEX verification report" },
  "布局布线优化建议": { zh: "布局布线优化建议", en: "Place & route optimization recommendations" },
  "寄生参数分析报告": { zh: "寄生参数分析报告", en: "Parasitic analysis report" },

  // custom service
  "定制化服务": { zh: "定制化服务", en: "Custom Service" },
  "端到端服务": { zh: "端到端服务", en: "End-to-End" },
  "端到端模拟电路设计服务。从需求梳理到 GDS 交付，覆盖参数设计、版图生成与后仿真验证全流程。": {
    zh: "端到端模拟电路设计服务。从需求梳理到 GDS 交付，覆盖参数设计、版图生成与后仿真验证全流程。",
    en: "End-to-end analog circuit design — from requirements to GDS delivery, covering parameter design, layout generation, and post-layout verification.",
  },
  "运算放大器的端到端设计": { zh: "运算放大器的端到端设计", en: "End-to-end op-amp design" },
  "交付从网表到 GDS 的完整设计包，适合有全流程需求的客户": {
    zh: "交付从网表到 GDS 的完整设计包，适合有全流程需求的客户",
    en: "Delivers complete design package from netlist to GDS — for clients needing full turnkey service.",
  },
  "面向有完整设计需求的客户，从需求梳理、电路参数设计、版图生成到后仿真验证，覆盖模拟电路设计全流程。最终交付满足性能、功耗和面积要求的完整设计包。": {
    zh: "面向有完整设计需求的客户，从需求梳理、电路参数设计、版图生成到后仿真验证，覆盖模拟电路设计全流程。最终交付满足性能、功耗和面积要求的完整设计包。",
    en: "For clients with full design needs — requirements definition, circuit design, layout generation, and post-layout verification. Delivers a complete design package meeting performance, power, and area targets.",
  },

  // workflow steps — custom
  "需求对接": { zh: "需求对接", en: "Requirements Scoping" },
  "梳理电路规格、性能目标和工艺约束": { zh: "梳理电路规格、性能目标和工艺约束", en: "Define circuit specifications, performance targets, and process constraints." },
  "前端设计": { zh: "前端设计", en: "Front-End Design" },
  "电路参数优化和仿真验证": { zh: "电路参数优化和仿真验证", en: "Circuit parameter optimization and simulation verification." },
  "后端设计": { zh: "后端设计", en: "Back-End Design" },
  "版图生成、布局布线和物理验证": { zh: "版图生成、布局布线和物理验证", en: "Layout generation, place & route, and physical verification." },
  "后仿验证": { zh: "后仿验证", en: "Post-Layout Verification" },
  "寄生提取后的仿真验证，确保性能达标": { zh: "寄生提取后的仿真验证，确保性能达标", en: "Post-layout simulation with parasitics — ensure performance targets are met." },
  "设计交付": { zh: "设计交付", en: "Final Delivery" },
  "输出完整设计包（网表+GDS+报告）": { zh: "输出完整设计包（网表+GDS+报告）", en: "Deliver complete design package (netlist + GDS + report)." },

  // deliverables — custom
  "完整设计包（网表 + GDS + 报告）": { zh: "完整设计包（网表 + GDS + 报告）", en: "Complete design package (netlist + GDS + report)" },
  "各阶段验证数据": { zh: "各阶段验证数据", en: "Per-stage verification data" },
  "设计文档和说明": { zh: "设计文档和说明", en: "Design documentation" },
  "后续优化建议": { zh: "后续优化建议", en: "Optimization recommendations" },

  // cases
  "基础单元": { zh: "基础单元", en: "Basic Cell" },
  "CMOS反相器，DRC/LVS/PEX全部通过，作为基础验证案例。": { zh: "CMOS反相器，DRC/LVS/PEX全部通过，作为基础验证案例。", en: "CMOS inverter — DRC/LVS/PEX all passed. Baseline verification case." },
  "模拟电路": { zh: "模拟电路", en: "Analog Circuit" },
  "两级运算跨导放大器，完整通过Sky130 PDK验证流程。": { zh: "两级运算跨导放大器，完整通过Sky130 PDK验证流程。", en: "Two-stage OTA — full Sky130 PDK verification flow passed." },
  "比较器": { zh: "比较器", en: "Comparator" },
  "优化中：vdda/gnda等效性，M8/M9映射": { zh: "优化中：vdda/gnda等效性，M8/M9映射", en: "Optimizing: vdda/gnda equivalence, M8/M9 mapping" },
  "双折叠级联比较器，DRC和PEX已通过，LVS问题定位中。展示真实调试流程。": { zh: "双折叠级联比较器，DRC和PEX已通过，LVS问题定位中。展示真实调试流程。", en: "Dual folded-cascode comparator — DRC and PEX passed, LVS under debug. Demonstrates real verification flow." },
};

export function t(key: string, lang: Lang): string {
  const entry = dict[key];
  if (!entry) {
    console.warn(`Missing translation for key: "${key}"`);
    return key;
  }
  return entry[lang];
}

export default dict;
