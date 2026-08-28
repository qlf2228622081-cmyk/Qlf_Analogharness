export interface Case {
  id: string;
  name: string;
  type: string;
  status: "completed" | "in-progress" | "planned";
  drc: { status: "pass" | "fail" | "pending"; errors?: number };
  lvs: { status: "pass" | "warning" | "pending"; details?: string };
  pex: { status: "pass" | "pending"; parasitics?: number };
  description: string;
  image?: string;
}

export const cases: Case[] = [
  {
    id: "inverter",
    name: "Inverter",
    type: "基础单元",
    status: "completed",
    drc: { status: "pass", errors: 0 },
    lvs: { status: "pass" },
    pex: { status: "pass", parasitics: 12 },
    description: "CMOS反相器，DRC/LVS/PEX全部通过，作为基础验证案例。",
    image: "/demo-assets/layout/inverter_layout.png",
  },
  {
    id: "ota",
    name: "OTA (Operational Transconductance Amplifier)",
    type: "模拟电路",
    status: "completed",
    drc: { status: "pass", errors: 0 },
    lvs: { status: "pass" },
    pex: { status: "pass", parasitics: 38 },
    description: "两级运算跨导放大器，完整通过Sky130 PDK验证流程。",
    image: "/demo-assets/layout/diff_pair_postlayout.png",
  },
  {
    id: "dfcfc2",
    name: "DFCFC2 Comparator",
    type: "比较器",
    status: "in-progress",
    drc: { status: "pass", errors: 0 },
    lvs: {
      status: "warning",
      details: "优化中：vdda/gnda等效性，M8/M9映射"
    },
    pex: { status: "pass", parasitics: 52 },
    description: "双折叠级联比较器，DRC和PEX已通过，LVS问题定位中。展示真实调试流程。",
    image: "/demo-assets/circuit/Peng_ACBC.png",
  },
];

export const getValidationSteps = (caseId: string) => {
  const targetCase = cases.find((c) => c.id === caseId);
  if (!targetCase) return [];

  return [
    {
      name: "Magic DRC",
      status: targetCase.drc.status === "pass" ? ("pass" as const) : ("warning" as const),
      metrics: `${targetCase.drc.errors ?? 0} errors`,
    },
    {
      name: "Netgen LVS",
      status: targetCase.lvs.status === "pass" ? ("pass" as const) : ("warning" as const),
      details: targetCase.lvs.details,
    },
    {
      name: "Magic PEX",
      status: targetCase.pex.status === "pass" ? ("pass" as const) : ("pending" as const),
      metrics: targetCase.pex.parasitics ? `${targetCase.pex.parasitics} parasitics` : undefined,
    },
  ];
};
