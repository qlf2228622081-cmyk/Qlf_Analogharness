import {
  ArrowLeft,
  MessageCircle,
  MessagesSquare,
  Paperclip,
  Send,
  ShoppingBag,
  UserPlus,
} from "lucide-react";
import { HeaderBrand } from "./HeaderBrand";

export type ConsultationWorkspaceCopy = {
  brandName: string;
  brandSubtitle: string;
  back: string;
  myConsultations: string;
  purchaseHistory: string;
  login: string;
  currentConsultation: string;
  notStarted: string;
  emptyHint: string;
  intendedService: string;
  materialStatus: string;
  notSubmitted: string;
  advisor: string;
  pendingAssignment: string;
  inputPlaceholder: string;
  attachment: string;
  send: string;
};

type ConsultationWorkspaceProps = {
  serviceTitle: string;
  copy: ConsultationWorkspaceCopy;
  lang: "zh" | "en";
  onLangChange: (lang: "zh" | "en") => void;
};

export function ConsultationWorkspace({
  serviceTitle,
  copy,
  lang,
  onLangChange,
}: ConsultationWorkspaceProps) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-950">
      <header className="border-b border-slate-200 bg-white">
        <div className="flex h-[76px] items-center justify-between gap-3 px-3 sm:px-5 lg:px-8">
          <a href="/" aria-label={copy.brandName} className="shrink-0">
            <span className="hidden sm:block">
              <HeaderBrand
                logoSrc="/logo.jpg"
                primaryName={copy.brandName}
                subtitle={copy.brandSubtitle}
              />
            </span>
            <img
              src="/logo.jpg"
              alt={copy.brandName}
              className="size-10 rounded-lg object-cover sm:hidden"
            />
          </a>

          <div className="flex min-w-0 items-center gap-1.5 sm:gap-2">
            <a
              href="/services"
              aria-label={copy.back}
              className="inline-flex size-9 shrink-0 items-center justify-center rounded-md text-slate-600 transition hover:bg-slate-100 sm:w-auto sm:px-3"
            >
              <ArrowLeft className="size-4" />
              <span className="ml-2 hidden lg:inline">{copy.back}</span>
            </a>

            <div className="flex shrink-0 items-center rounded-md border border-slate-200 bg-slate-50 p-0.5 text-xs font-medium">
              <button
                type="button"
                aria-pressed={lang === "zh"}
                onClick={() => onLangChange("zh")}
                className={`rounded px-1.5 py-1 sm:px-2 ${lang === "zh" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"}`}
              >
                中
              </button>
              <button
                type="button"
                aria-pressed={lang === "en"}
                onClick={() => onLangChange("en")}
                className={`rounded px-1.5 py-1 sm:px-2 ${lang === "en" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"}`}
              >
                EN
              </button>
            </div>

            <button
              type="button"
              disabled
              aria-label={copy.myConsultations}
              className="inline-flex size-9 shrink-0 items-center justify-center rounded-md border border-slate-200 text-slate-400 disabled:cursor-not-allowed sm:w-auto sm:gap-2 sm:px-3"
            >
              <MessagesSquare className="size-4" />
              <span className="hidden xl:inline">{copy.myConsultations}</span>
            </button>
            <button
              type="button"
              aria-label={copy.purchaseHistory}
              className="inline-flex size-9 shrink-0 items-center justify-center rounded-md border border-slate-200 text-slate-600 sm:w-auto sm:gap-2 sm:px-3"
            >
              <ShoppingBag className="size-4" />
              <span className="hidden xl:inline">{copy.purchaseHistory}</span>
            </button>
            <button
              type="button"
              aria-label={copy.login}
              className="inline-flex size-9 shrink-0 items-center justify-center rounded-md bg-slate-800 text-white sm:w-auto sm:gap-2 sm:px-3"
            >
              <UserPlus className="size-4" />
              <span className="hidden xl:inline">{copy.login}</span>
            </button>
          </div>
        </div>
      </header>

      <div className="grid min-h-[calc(100vh-76px)] lg:grid-cols-[240px_minmax(0,1fr)] xl:grid-cols-[240px_minmax(0,1fr)_300px]">
        <aside className="hidden border-r border-slate-200 bg-white p-5 lg:block">
          <p className="font-code text-xs font-semibold uppercase tracking-wide text-slate-500">
            {copy.currentConsultation}
          </p>
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <MessageCircle className="size-4 text-slate-500" />
            <p className="mt-3 text-sm font-semibold text-slate-900">{serviceTitle}</p>
            <p className="mt-1 text-xs text-slate-500">{copy.notStarted}</p>
          </div>
        </aside>

        <main className="flex min-w-0 flex-col bg-white">
          <div className="flex flex-1 items-center justify-center p-8 text-center text-sm text-slate-400">
            <div>
              <MessageCircle className="mx-auto mb-3 size-8 stroke-1 text-slate-300" />
              <p>{copy.emptyHint}</p>
            </div>
          </div>

          <div className="border-t border-slate-200 p-3 sm:p-4">
            <div className="flex items-end gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 sm:gap-3">
              <button
                data-composer-control
                type="button"
                disabled
                aria-label={copy.attachment}
                className="flex size-9 shrink-0 items-center justify-center rounded-md text-slate-300 disabled:cursor-not-allowed"
              >
                <Paperclip className="size-5" />
              </button>
              <textarea
                data-composer-control
                disabled
                rows={2}
                placeholder={copy.inputPlaceholder}
                className="min-h-12 min-w-0 flex-1 resize-none bg-transparent py-2 text-sm text-slate-400 outline-none placeholder:text-slate-400 disabled:cursor-not-allowed"
              />
              <button
                data-composer-control
                type="button"
                disabled
                aria-label={copy.send}
                className="flex size-9 shrink-0 items-center justify-center rounded-md bg-slate-200 text-slate-400 disabled:cursor-not-allowed"
              >
                <Send className="size-4" />
              </button>
            </div>
          </div>
        </main>

        <aside className="hidden border-l border-slate-200 bg-slate-50 p-6 xl:block">
          <dl className="space-y-6 text-sm">
            <div>
              <dt className="text-slate-500">{copy.intendedService}</dt>
              <dd data-testid="intended-service" className="mt-1 font-semibold text-slate-900">{serviceTitle}</dd>
            </div>
            <div>
              <dt className="text-slate-500">{copy.materialStatus}</dt>
              <dd className="mt-1 text-slate-700">{copy.notSubmitted}</dd>
            </div>
            <div>
              <dt className="text-slate-500">{copy.advisor}</dt>
              <dd className="mt-1 text-slate-700">{copy.pendingAssignment}</dd>
            </div>
          </dl>
        </aside>
      </div>
    </div>
  );
}
