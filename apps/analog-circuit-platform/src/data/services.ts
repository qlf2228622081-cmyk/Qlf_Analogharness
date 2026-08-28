import { Database, LayoutPanelTop, SlidersHorizontal, type LucideIcon } from "lucide-react";

export interface ServiceItem {
  id: string;
  title: string;
  caption: string;
  icon: LucideIcon;
  visual: string;
  target: string;
  summary: string;
  items: string[];
  proof: string;
  longDescription?: string;
  workflow?: { step: string; detail: string }[];
  deliverables?: string[];
}

export const services: ServiceItem[] = [
  {
    id: "frontend",
    title: "前端服务",
    caption: "参数优化 / 工艺迁移",
    icon: LayoutPanelTop,
    visual: "frontend",
    target: "topology",
    summary: "电路参数自动化优化与工艺迁移。给定拓扑和指标，输出优化后的网表和仿真报告。",
    items: ["网表参数优化", "工艺节点迁移"],
    proof: "交付优化网表和性能仿真报告，适合设计初期快速验证",
    longDescription:
      "基于您的电路拓扑和性能指标，自动完成器件宽长比、偏置电流和补偿网络等参数优化，覆盖增益、带宽、功耗、相位裕度等关键指标的闭环验证。同时支持跨工艺节点迁移，让同一拓扑在不同 PDK 之间快速复用。",
    workflow: [
      { step: "需求分析", detail: "明确电路拓扑、性能指标、工艺节点" },
      { step: "参数优化", detail: "自动完成宽长比、偏置电流、补偿电容等参数优化" },
      { step: "仿真验证", detail: "运行交流/直流/瞬态仿真，验证性能是否达标" },
      { step: "迭代调优", detail: "根据仿真结果微调参数，直至全部指标满足要求" },
      { step: "交付报告", detail: "输出参数优化结果、性能报告和仿真数据" },
    ],
    deliverables: ["优化后的网表文件", "性能仿真报告", "参数调整建议", "工艺迁移兼容性说明"],
  },
  {
    id: "backend",
    title: "后端服务",
    caption: "版图生成 / 布局布线",
    icon: Database,
    visual: "backend",
    target: "layout",
    summary: "模拟版图自动生成与物理验证。从网表出发，交付通过 DRC/LVS/PEX 检查的 GDS。",
    items: ["自动版图生成", "布局布线优化"],
    proof: "交付通过物理验证的 GDS 和完整验证报告",
    longDescription:
      "从网表自动生成模拟版图，完成器件匹配与对称约束下的布局布线。经过 DRC（设计规则检查）、LVS（网表一致性检查）和 PEX（寄生参数提取）三级验证，确保版图可流片，最终交付 GDS 文件与完整验证报告。",
    workflow: [
      { step: "版图生成", detail: "基于网表自动生成模拟版图，支持器件匹配和对称约束" },
      { step: "布局优化", detail: "优化器件摆放，减少寄生效应和面积开销" },
      { step: "布线完成", detail: "自动布线并优化关键路径，满足电流密度和IR压降要求" },
      { step: "DRC验证", detail: "设计规则检查，确保版图符合工艺厂物理规则" },
      { step: "LVS验证", detail: "版图与原理图一致性检查，确保电路逻辑正确" },
      { step: "PEX提取", detail: "寄生参数提取，为后仿真提供精确的寄生网络" },
      { step: "GDS交付", detail: "输出最终GDS文件和完整验证报告" },
    ],
    deliverables: ["GDS版图文件", "DRC/LVS/PEX验证报告", "布局布线优化建议", "寄生参数分析报告"],
  },
  {
    id: "custom",
    title: "定制化服务",
    caption: "端到端服务",
    icon: SlidersHorizontal,
    visual: "custom",
    target: "optimization",
    summary: "端到端模拟电路设计服务。从需求梳理到 GDS 交付，覆盖参数设计、版图生成与后仿真验证全流程。",
    items: ["运算放大器的端到端设计"],
    proof: "交付从网表到 GDS 的完整设计包，适合有全流程需求的客户",
    longDescription:
      "面向有完整设计需求的客户，从需求梳理、电路参数设计、版图生成到后仿真验证，覆盖模拟电路设计全流程。最终交付满足性能、功耗和面积要求的完整设计包。",
    workflow: [
      { step: "需求对接", detail: "梳理电路规格、性能目标和工艺约束" },
      { step: "前端设计", detail: "电路参数优化和仿真验证" },
      { step: "后端设计", detail: "版图生成、布局布线和物理验证" },
      { step: "后仿验证", detail: "寄生提取后的仿真验证，确保性能达标" },
      { step: "设计交付", detail: "输出完整设计包（网表+GDS+报告）" },
    ],
    deliverables: ["完整设计包（网表 + GDS + 报告）", "各阶段验证数据", "设计文档和说明", "后续优化建议"],
  },
];
