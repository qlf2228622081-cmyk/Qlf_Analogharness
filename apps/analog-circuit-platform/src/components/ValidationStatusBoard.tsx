import { CheckCircle2, AlertCircle, Loader2, FileText } from "lucide-react";
import { useT } from "../i18n/context";

interface ValidationStep {
  name: string;
  status: "pass" | "warning" | "running" | "pending";
  details?: string;
  metrics?: string;
}

interface ValidationStatusBoardProps {
  caseName: string;
  steps: ValidationStep[];
  onViewLog?: (stepName: string) => void;
}

export default function ValidationStatusBoard({ caseName, steps, onViewLog }: ValidationStatusBoardProps) {
  const t = useT();
  return (
    <div className="group rounded-2xl border border-slate-700/30 bg-gradient-to-br from-slate-800/90 via-slate-900/95 to-slate-900 p-6 shadow-[0_20px_80px_-20px_rgba(0,0,0,0.5)] backdrop-blur-sm transition-all duration-500 hover:shadow-[0_24px_100px_-20px_rgba(0,0,0,0.6)]">
      {/* Header with refined typography */}
      <div className="mb-5 flex items-center justify-between border-b border-slate-700/50 pb-4">
        <div>
          <h3 className="font-display text-xl font-semibold tracking-tight text-white">{caseName}</h3>
          <p className="font-code mt-1 text-xs tracking-wide text-slate-400">Verification Pipeline</p>
        </div>
        <div className="rounded-lg bg-slate-800/60 px-3 py-1.5 font-code text-xs font-medium text-slate-300 ring-1 ring-slate-700/50">
          Sky130 PDK
        </div>
      </div>

      {/* Validation steps with enhanced spacing */}
      <div className="space-y-3">
        {steps.map((step) => (
          <ValidationStepRow key={step.name} step={step} onViewLog={onViewLog} />
        ))}
      </div>

      {/* Footer note with better contrast */}
      <div className="mt-5 rounded-lg border border-slate-700/50 bg-slate-800/40 px-4 py-3 text-xs leading-relaxed text-slate-400">
        <span className="font-semibold text-slate-300">Note:</span> {t("真实验证流程，诚实展示当前进度")}
      </div>
    </div>
  );
}

function ValidationStepRow({ step, onViewLog }: { step: ValidationStep; onViewLog?: (stepName: string) => void }) {
  const statusConfig = {
    pass: {
      icon: CheckCircle2,
      color: "text-[#10b981]",
      bg: "bg-[#10b981]/10",
      border: "border-[#10b981]/20",
      label: "✓",
    },
    warning: {
      icon: AlertCircle,
      color: "text-[#f59e0b]",
      bg: "bg-[#f59e0b]/10",
      border: "border-[#f59e0b]/20",
      label: "⚠",
    },
    running: {
      icon: Loader2,
      color: "text-[#3b82f6]",
      bg: "bg-[#3b82f6]/10",
      border: "border-[#3b82f6]/20",
      label: "...",
    },
    pending: {
      icon: AlertCircle,
      color: "text-slate-500",
      bg: "bg-slate-800/50",
      border: "border-slate-700/50",
      label: "—",
    },
  };

  const config = statusConfig[step.status];
  const Icon = config.icon;

  return (
    <div
      className={`group/row flex items-center justify-between rounded-xl border px-4 py-3.5 transition-all duration-300 ${
        step.status === "pass"
          ? "border-[#10b981]/30 bg-[#10b981]/5 hover:bg-[#10b981]/8"
          : step.status === "warning"
          ? "border-[#f59e0b]/30 bg-[#f59e0b]/5 hover:bg-[#f59e0b]/8"
          : "border-slate-700/50 bg-slate-800/30 hover:bg-slate-800/50"
      }`}
    >
      <div className="flex items-center gap-3.5">
        <div className={`flex size-9 items-center justify-center rounded-lg border transition-all duration-300 ${config.border} ${config.bg}`}>
          <Icon className={`size-4 ${config.color} ${step.status === "running" ? "animate-spin" : ""}`} />
        </div>
        <div>
          <div className="flex items-center gap-2.5">
            <span className="font-display text-sm font-semibold text-white">{step.name}</span>
            {step.metrics && <span className="font-code text-xs text-slate-400">{step.metrics}</span>}
          </div>
          {step.details && <p className="mt-1 font-code text-xs leading-relaxed text-slate-400">{t(step.details)}</p>}
        </div>
      </div>

      {onViewLog && step.status !== "pending" && (
        <button
          onClick={() => onViewLog(step.name)}
          className="flex items-center gap-1.5 rounded-lg border border-slate-700/50 bg-slate-800/50 px-3 py-1.5 font-code text-xs text-slate-300 opacity-0 transition-all duration-300 hover:border-slate-600 hover:bg-slate-700/50 group-hover/row:opacity-100"
        >
          <FileText className="size-3" />
          log
        </button>
      )}
    </div>
  );
}
