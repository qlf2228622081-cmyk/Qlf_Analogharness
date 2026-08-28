import { ArrowRight, CheckCircle2 } from "lucide-react";
import { Link } from "react-router";
import { useT } from "../i18n/context";
import { services } from "../data/services";

function scrollToSection(id: string) {
  const node = document.getElementById(id);
  if (!node) return;

  const headerOffset = 88;
  const top = node.getBoundingClientRect().top + window.scrollY - headerOffset;
  window.scrollTo({ top, behavior: "smooth" });
}

export default function HomePage() {
  const t = useT();

  return (
    <>
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-white px-5 pt-[76px] lg:px-8">
        <div className="relative mx-auto grid min-h-[600px] max-w-7xl grid-cols-1 items-center gap-12 py-20 lg:grid-cols-[1.05fr_0.95fr] lg:py-28">

          <div>
            <h1 className="font-display text-4xl font-semibold leading-[1.15] tracking-tight text-slate-950 md:text-[3.25rem] md:leading-[1.1]">
              {t("模拟电路设计服务")}
              <span className="mt-3 block text-2xl font-normal text-slate-400 md:text-[1.75rem]">
                {t("从参数到版图，一站式交付。")}
              </span>
            </h1>

            <p className="mt-5 max-w-md text-base leading-7 text-slate-600">
              {t("覆盖参数设计、版图生成、物理验证与后仿真——前端到后端三类服务，按需选择或全流程托管。")}
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <button
                className="inline-flex items-center justify-center gap-2 rounded-md bg-slate-900 px-6 py-3.5 font-display text-sm font-semibold text-white transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-900/20 focus:ring-offset-2"
                type="button"
                onClick={() => scrollToSection("services")}
              >
                {t("查看设计服务")}
                <ArrowRight className="size-4" />
              </button>
              <Link
                to="/services"
                className="inline-flex items-center justify-center gap-2 rounded-md border border-slate-300 bg-white px-6 py-3.5 font-display text-sm font-semibold text-slate-700 transition hover:border-slate-400 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-400/30"
              >
                {t("了解交付流程")}
              </Link>
            </div>
          </div>

        </div>

        <div aria-hidden className="pointer-events-none absolute right-0 top-[76px] hidden h-[calc(100%-76px)] w-[52%] lg:block">
          <img
            src="/images/hero-bg.png"
            alt=""
            className="h-full w-full object-cover object-center"
          />
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(to right, #ffffff 0%, rgba(255,255,255,0.85) 14%, rgba(255,255,255,0) 48%), linear-gradient(to bottom, rgba(255,255,255,0) 60%, #ffffff 100%), linear-gradient(to top, rgba(255,255,255,0) 88%, #ffffff 100%)",
            }}
          />
        </div>
      </section>

      {/* Service Section */}
      <section id="services" className="bg-white px-5 py-24 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <SectionHeader
            eyebrow={t("服务内容")}
            title={t("三类服务，覆盖模拟电路设计全流程")}
            description={t("从参数优化到版图验证，从单点服务到完整方案，按需灵活组合。")}
          />

          <div className="mt-16 grid gap-8 lg:grid-cols-3">
            {services.map((service) => (
              <ServiceCard key={service.title} service={service} />
            ))}
          </div>
        </div>
      </section>
    </>
  );
}

function ServiceCard({
  service,
}: {
  service: (typeof services)[number];
}) {
  const t = useT();
  const Icon = service.icon;

  return (
    <div className="group relative flex min-h-[520px] flex-col overflow-hidden rounded-xl border border-slate-200 bg-white p-8 shadow-[0_4px_24px_-4px_rgba(15,23,42,0.08)] transition-all duration-300 hover:-translate-y-1 hover:border-slate-300 hover:shadow-[0_12px_40px_-8px_rgba(15,23,42,0.15)]">
      {/* Top accent line */}
      <div className="absolute left-0 right-0 top-0 h-1 bg-gradient-to-r from-slate-600 via-slate-700 to-slate-600" />

      <div className="mb-6 flex items-start justify-between gap-4">
        <div className="flex-1">
          <h3 className="font-display text-2xl font-semibold tracking-tight text-slate-950">{t(service.title)}</h3>
          <p className="mt-2 font-code text-sm text-slate-500">{t(service.caption)}</p>
        </div>
        <div className="flex size-12 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600 transition-all duration-300 group-hover:border-slate-300 group-hover:bg-white">
          <Icon className="size-5" />
        </div>
      </div>

      <p className="mb-6 text-base leading-7 text-slate-600">{t(service.summary)}</p>

      <ServiceVisual type={service.visual} />

      <div className="mt-auto pt-6">
        <div className="border-t border-slate-200 pt-6">
          <h4 className="mb-4 font-code text-sm font-semibold uppercase tracking-wide text-slate-700">{t("服务范围")}</h4>
          <ul className="space-y-3">
            {service.items.map((item) => (
              <li key={item} className="flex items-start gap-3 text-base text-slate-600">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[#10b981]" />
                <span>{t(item)}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm leading-relaxed text-slate-600">
          {t(service.proof)}
        </div>

        <Link
          to={`/services#${service.id}`}
          className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-3 text-base font-semibold text-slate-700 transition-all hover:border-slate-400 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-400/50"
        >
          {t("了解详情")}
          <ArrowRight className="size-4" />
        </Link>
      </div>
    </div>
  );
}

const serviceImages: Record<string, string> = {
  frontend: "/images/services/frontend.png",
  backend: "/images/services/backend.jpg",
  custom: "/images/services/custom.png",
};

function ServiceVisual({ type }: { type: string }) {
  const t = useT();
  const src = serviceImages[type];
  if (!src) {
    return (
      <div className="flex h-56 items-center justify-center rounded-md border border-slate-200 bg-slate-50 text-sm text-slate-400">
        {t("暂无图片")}
      </div>
    );
  }

  return (
    <div className="h-56 overflow-hidden rounded-md border border-slate-200 bg-slate-100">
      <img
        src={src}
        alt={`${type} service preview`}
        className="h-full w-full object-cover transition-all duration-500 group-hover:scale-105"
      />
    </div>
  );
}

function SectionHeader({ eyebrow, title, description }: { eyebrow: string; title: string; description: string }) {
  return (
    <div className="flex flex-col justify-between gap-4 border-b border-slate-200 pb-5 md:flex-row md:items-end">
      <div>
        <p className="font-code text-sm font-semibold uppercase tracking-wide text-slate-500">{eyebrow}</p>
        <h2 className="font-display mt-2 max-w-3xl text-3xl font-semibold tracking-tight text-slate-950 md:text-4xl">{title}</h2>
      </div>
      <p className="max-w-xl text-base leading-7 text-slate-500 md:text-right">{description}</p>
    </div>
  );
}
