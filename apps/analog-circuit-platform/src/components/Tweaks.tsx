import { useState } from "react";
import { Settings, X } from "lucide-react";
import { useT } from "../i18n/context";

interface TweaksProps {
  // Case selection
  selectedCase: string;
  onCaseChange: (caseId: string) => void;

  // Theme
  theme: "light" | "dark";
  onThemeChange: (theme: "light" | "dark") => void;

  // Density
  density: "comfortable" | "compact";
  onDensityChange: (density: "comfortable" | "compact") => void;
}

export default function Tweaks({
  selectedCase,
  onCaseChange,
  theme,
  onThemeChange,
  density,
  onDensityChange,
}: TweaksProps) {
  const t = useT();
  const [isOpen, setIsOpen] = useState(false);

  if (!isOpen) {
    return (
      <button
        onClick={() => setIsOpen(true)}
        className="fixed bottom-6 right-6 z-50 flex size-12 items-center justify-center rounded-full border border-slate-300 bg-white shadow-lg transition hover:scale-105 hover:shadow-xl"
        aria-label="Open tweaks panel"
      >
        <Settings className="size-5 text-slate-700" />
      </button>
    );
  }

  return (
    <div className="fixed bottom-6 right-6 z-50 w-80 rounded-lg border border-slate-300 bg-white p-5 shadow-2xl">
      <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
        <h3 className="font-display text-lg font-semibold text-slate-900">Tweaks</h3>
        <button
          onClick={() => setIsOpen(false)}
          className="flex size-8 items-center justify-center rounded transition hover:bg-slate-100"
          aria-label="Close tweaks panel"
        >
          <X className="size-4 text-slate-600" />
        </button>
      </div>

      <div className="space-y-5">
        {/* Case Selection */}
        <div>
          <label className="mb-2 block font-code text-xs font-semibold uppercase tracking-wide text-slate-700">
            Validation Case
          </label>
          <select
            value={selectedCase}
            onChange={(e) => onCaseChange(e.target.value)}
            className="w-full rounded border border-slate-300 bg-white px-3 py-2 font-code text-sm text-slate-900 transition focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-400/20"
          >
            <option value="inverter">Inverter ✓</option>
            <option value="ota">OTA ✓</option>
            <option value="dfcfc2">DFCFC2 ⚠</option>
          </select>
        </div>

        {/* Theme */}
        <div>
          <label className="mb-2 block font-code text-xs font-semibold uppercase tracking-wide text-slate-700">
            Theme
          </label>
          <div className="flex gap-2">
            <button
              onClick={() => onThemeChange("light")}
              className={`flex-1 rounded border px-3 py-2 font-code text-sm transition ${
                theme === "light"
                  ? "border-slate-700 bg-slate-700 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Light
            </button>
            <button
              onClick={() => onThemeChange("dark")}
              className={`flex-1 rounded border px-3 py-2 font-code text-sm transition ${
                theme === "dark"
                  ? "border-slate-700 bg-slate-700 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Dark
            </button>
          </div>
        </div>

        {/* Density */}
        <div>
          <label className="mb-2 block font-code text-xs font-semibold uppercase tracking-wide text-slate-700">
            Density
          </label>
          <div className="flex gap-2">
            <button
              onClick={() => onDensityChange("comfortable")}
              className={`flex-1 rounded border px-3 py-2 font-code text-sm transition ${
                density === "comfortable"
                  ? "border-slate-700 bg-slate-700 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Comfortable
            </button>
            <button
              onClick={() => onDensityChange("compact")}
              className={`flex-1 rounded border px-3 py-2 font-code text-sm transition ${
                density === "compact"
                  ? "border-slate-700 bg-slate-700 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Compact
            </button>
          </div>
        </div>

        <div className="rounded border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
          <strong className="font-semibold">Tip:</strong> {t("切换案例查看不同验证状态")}
        </div>
      </div>
    </div>
  );
}
