import { CheckCircle2, AlertCircle, Clock } from "lucide-react";
import { useT } from "../i18n/context";
import { cases, type Case } from "../data/cases";

export default function CaseShowcase() {
  const t = useT();
  return (
    <section id="cases" className="bg-slate-50 px-5 py-24 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <div className="mb-16 border-b border-slate-200 pb-8">
          <p className="font-code text-xs font-semibold uppercase tracking-wide text-slate-500">
            Real Cases
          </p>
          <h2 className="font-display mt-3 text-4xl font-semibold tracking-tight text-slate-950">
            {t("已完成案例展示")}
          </h2>
          <p className="mt-4 max-w-2xl text-[15px] leading-7 text-slate-600">
            {t("真实验证流程，诚实展示DRC/LVS/PEX状态。后续随着实验推进持续更新。")}
          </p>
        </div>

        <div className="grid gap-8 lg:grid-cols-3">
          {cases.map((caseItem) => (
            <CaseCard key={caseItem.id} caseItem={caseItem} />
          ))}
        </div>
      </div>
    </section>
  );
}

function CaseCard({ caseItem }: { caseItem: Case }) {
  const t = useT();
  const statusConfig = {
    completed: {
      icon: CheckCircle2,
      color: "text-[#10b981]",
      bg: "bg-[#10b981]/10",
      border: "border-[#10b981]/20",
      label: t("已完成"),
    },
    "in-progress": {
      icon: AlertCircle,
      color: "text-[#f59e0b]",
      bg: "bg-[#f59e0b]/10",
      border: "border-[#f59e0b]/20",
      label: t("进行中"),
    },
    planned: {
      icon: Clock,
      color: "text-slate-400",
      bg: "bg-slate-100",
      border: "border-slate-200",
      label: t("计划中"),
    },
  };

  const config = statusConfig[caseItem.status];
  const StatusIcon = config.icon;

  return (
    <article className="group flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-lg">
      {/* Header with gradient on hover */}
      <div className="relative border-b border-slate-200 bg-gradient-to-br from-white to-slate-50 p-6 transition-colors duration-300 group-hover:from-slate-50 group-hover:to-slate-100">
        <div className="mb-4 flex items-start justify-between">
          <div className="flex-1">
            <h3 className="font-display text-xl font-semibold tracking-tight text-slate-950">
              {caseItem.name}
            </h3>
            <p className="font-code mt-1.5 text-xs text-slate-500">{t(caseItem.type)}</p>
          </div>
          <div className={`flex items-center gap-2 rounded-lg border px-3 py-1.5 ${config.border} ${config.bg}`}>
            <StatusIcon className={`size-3.5 ${config.color}`} />
            <span className={`font-code text-xs font-medium ${config.color}`}>
              {config.label}
            </span>
          </div>
        </div>

        <p className="text-sm leading-6 text-slate-600">{t(caseItem.description)}</p>
      </div>

      {/* Validation results */}
      <div className="space-y-2.5 bg-slate-50 p-6">
        <ValidationRow
          label="DRC"
          status={caseItem.drc.status}
          detail={caseItem.drc.errors !== undefined ? `${caseItem.drc.errors} errors` : undefined}
        />
        <ValidationRow
          label="LVS"
          status={caseItem.lvs.status}
          detail={caseItem.lvs.details}
        />
        <ValidationRow
          label="PEX"
          status={caseItem.pex.status}
          detail={caseItem.pex.parasitics ? `${caseItem.pex.parasitics} parasitics` : undefined}
        />
      </div>
    </article>
  );
}

function ValidationRow({
  label,
  status,
  detail,
}: {
  label: string;
  status: string;
  detail?: string;
}) {
  const t = useT();
  const statusStyles = {
    pass: "bg-[#10b981]/10 text-[#10b981] border-[#10b981]/20",
    warning: "bg-[#f59e0b]/10 text-[#f59e0b] border-[#f59e0b]/20",
    fail: "bg-[#ef4444]/10 text-[#ef4444] border-[#ef4444]/20",
    pending: "bg-slate-100 text-slate-500 border-slate-200",
  };

  const statusLabel = {
    pass: "✓",
    warning: "⚠",
    fail: "✗",
    pending: "—",
  };

  return (
    <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-sm transition-all duration-200 hover:shadow">
      <span className="font-code text-xs font-semibold uppercase tracking-wide text-slate-700">{label}</span>
      <div className="flex items-center gap-2.5">
        {detail && (
          <span className="font-code text-xs text-slate-500">{t(detail)}</span>
        )}
        <span
          className={`rounded-md border px-2.5 py-1 font-code text-xs font-semibold ${
            statusStyles[status as keyof typeof statusStyles]
          }`}
        >
          {statusLabel[status as keyof typeof statusLabel]}
        </span>
      </div>
    </div>
  );
}
