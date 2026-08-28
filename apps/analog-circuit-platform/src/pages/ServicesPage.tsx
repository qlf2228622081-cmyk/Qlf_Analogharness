import { useEffect } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, ShoppingCart, MessageCircle } from "lucide-react";
import { Link, useLocation } from "react-router";
import { useT } from "../i18n/context";
import { services } from "../data/services";
import { consultationHref } from "../lib/consultation";

const serviceImages: Record<string, string> = {
  frontend: "/images/services/detail/frontend.png",
  backend: "/images/services/detail/backend.png",
  custom: "/images/services/detail/custom.png",
};

export default function ServicesPage() {
  const t = useT();
  const { hash } = useLocation();

  useEffect(() => {
    if (hash) {
      const id = hash.replace("#", "");
      setTimeout(() => {
        const node = document.getElementById(id);
        if (node) {
          const headerOffset = 88;
          const top = node.getBoundingClientRect().top + window.scrollY - headerOffset;
          window.scrollTo({ top, behavior: "smooth" });
        }
      }, 150);
    }
  }, [hash]);

  return (
    <section className="bg-white px-5 pt-[100px] pb-24 lg:px-8">
      <div className="mx-auto max-w-5xl">
        {/* Back link */}
        <Link
          to="/"
          className="mb-8 inline-flex items-center gap-2 text-sm font-medium text-slate-500 transition hover:text-slate-900"
        >
          <ArrowLeft className="size-4" />
          {t("返回首页")}
        </Link>

        {/* Page header */}
        <div className="mb-16">
          <p className="font-code text-xs font-semibold uppercase tracking-wide text-slate-500">{t("服务介绍")}</p>
          <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-slate-950 md:text-5xl">
            {t("服务详情")}
          </h1>
          <p className="mt-4 max-w-2xl text-lg leading-8 text-slate-500">
            {t("以下为三类服务的详细说明，包括服务流程、交付物与咨询方式。")}
          </p>
        </div>

        {/* Stacked service sections */}
        <div className="space-y-32">
          {services.map((service) => {
            const Icon = service.icon;
            const img = serviceImages[service.visual];

            return (
              <div key={service.id} id={service.id} className="scroll-mt-24">
                {/* Horizontal card: left text + right image */}
                <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_4px_24px_-4px_rgba(15,23,42,0.08)]">
                  <div className="grid gap-0 lg:grid-cols-[1fr_1fr]">
                    {/* Left: content */}
                    <div className="flex flex-col justify-center p-8 lg:p-12">
                      {/* Icon + title */}
                      <div className="flex items-center gap-4 mb-4">
                        <div className="flex size-14 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-slate-600">
                          <Icon className="size-6" />
                        </div>
                        <div>
                          <h2 className="font-display text-3xl font-semibold tracking-tight text-slate-950">
                            {t(service.title)}
                          </h2>
                          <p className="mt-0.5 font-code text-sm text-slate-500">{t(service.caption)}</p>
                        </div>
                      </div>

                      {/* Summary */}
                      <p className="mb-6 text-base leading-7 text-slate-600">{t(service.summary)}</p>

                      {/* Feature bullets */}
                      <ul className="mb-6 space-y-2.5">
                        {service.items.map((item) => (
                          <li key={item} className="flex items-start gap-3 text-base text-slate-700">
                            <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[#10b981]" />
                            <span>{t(item)}</span>
                          </li>
                        ))}
                      </ul>

                      {/* Compact workflow */}
                      {service.workflow && service.workflow.length > 0 && (
                        <div className="mb-6">
                          <h4 className="mb-3 font-code text-xs font-semibold uppercase tracking-wide text-slate-500">
                            {t("服务流程")}
                          </h4>
                          <div className="flex flex-wrap items-center gap-1.5">
                            {service.workflow.map((step, idx) => (
                              <span key={step.step} className="flex items-center gap-1.5">
                                <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-sm font-medium text-slate-600">
                                  <span className="flex size-4 items-center justify-center rounded-full bg-slate-200 text-xs font-bold text-slate-600">
                                    {idx + 1}
                                  </span>
                                  {t(step.step)}
                                </span>
                                {idx < service.workflow!.length - 1 && (
                                  <ArrowRight className="size-3 shrink-0 text-slate-300" />
                                )}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Deliverables */}
                      {service.deliverables && service.deliverables.length > 0 && (
                        <div className="mb-6">
                          <h4 className="mb-3 font-code text-xs font-semibold uppercase tracking-wide text-slate-500">
                            {t("交付物")}
                          </h4>
                          <ul className="space-y-1.5">
                            {service.deliverables.map((d) => (
                              <li key={d} className="flex items-start gap-2 text-sm text-slate-600">
                                <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-[#10b981]" />
                                <span>{t(d)}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Dual CTAs */}
                      <div className="mt-2 flex flex-col gap-3 sm:flex-row">
                        <button
                          className="inline-flex items-center justify-center gap-2 rounded-lg bg-slate-800 px-5 py-3 text-base font-semibold text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400"
                          type="button"
                        >
                          <ShoppingCart className="size-4" />
                          {t("购买服务")}
                        </button>
                        <Link
                          to={consultationHref(service.id)}
                          className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 text-base font-semibold text-slate-700 transition hover:border-slate-400 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-400/50"
                        >
                          <MessageCircle className="size-4" />
                          {t("服务咨询")}
                        </Link>
                      </div>
                    </div>

                    {/* Right: image */}
                    <div className="relative min-h-[320px] bg-slate-100 lg:min-h-full">
                      {img ? (
                        <img
                          src={img}
                          alt={`${t(service.title)} ${t("预览")}`}
                          className="absolute inset-0 h-full w-full object-cover"
                        />
                      ) : (
                        <div className="flex h-full items-center justify-center text-sm text-slate-400">
                          {t("暂无图片")}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Bottom global CTA */}
        <div className="mt-24 rounded-xl border border-slate-200 bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-10 text-center">
          <h3 className="font-display text-2xl font-semibold text-white">{t("不确定哪种服务适合您？")}</h3>
          <p className="mt-3 text-slate-300">{t("联系我们的团队，根据您的具体需求推荐合适方案。")}</p>
          <button
            className="mt-6 inline-flex items-center gap-2 rounded-lg bg-white px-6 py-3 text-base font-semibold text-slate-900 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
            type="button"
          >
            {t("联系咨询")}
            <ArrowRight className="size-4" />
          </button>
        </div>
      </div>
    </section>
  );
}
