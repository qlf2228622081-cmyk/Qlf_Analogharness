import { useState, useCallback } from "react";
import { Link, Route, Routes, useLocation, useNavigate } from "react-router";
import { ShoppingBag, UserPlus } from "lucide-react";
import { useT, useLang } from "../i18n/context";
import HomePage from "../pages/HomePage";
import ServicesPage from "../pages/ServicesPage";
import Tweaks from "../components/Tweaks";
import { HeaderBrand } from "../components/HeaderBrand";
import ConsultationWorkspacePage from "../pages/ConsultationWorkspacePage";

function scrollToServices() {
  const node = document.getElementById("services");
  if (node) {
    const headerOffset = 88;
    const top = node.getBoundingClientRect().top + window.scrollY - headerOffset;
    window.scrollTo({ top, behavior: "smooth" });
  }
}

function Header() {
  const navigate = useNavigate();
  const { lang, setLang } = useLang();
  const t = useT();

  const goToServices = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      if (window.location.pathname === "/") {
        scrollToServices();
      } else {
        navigate("/");
        requestAnimationFrame(() => {
          requestAnimationFrame(() => scrollToServices());
        });
      }
    },
    [navigate],
  );

  return (
    <header className="fixed inset-x-0 top-0 z-30 border-b border-slate-200 bg-white/95 shadow-[0_1px_18px_rgba(15,23,42,0.06)] backdrop-blur">
      <div className="mx-auto flex h-[76px] max-w-7xl items-center justify-between px-5 lg:px-8">
        <Link to="/" aria-label={t("融智芯")}>
          <HeaderBrand
            logoSrc="/logo.jpg"
            primaryName={t("融智芯")}
            subtitle={t("模拟芯片设计服务平台")}
          />
        </Link>

        <nav className="hidden items-center gap-8 text-sm font-semibold text-slate-600 md:flex">
          <Link to="/" className="transition hover:text-slate-900">
            {t("首页")}
          </Link>
          <Link to="/services" className="transition hover:text-slate-900">
            {t("服务详情")}
          </Link>
          <a href="/#services" className="transition hover:text-slate-900" onClick={goToServices}>
            {t("设计服务")}
          </a>
        </nav>

        <div className="flex items-center gap-3 text-sm">
          <div className="flex items-center rounded border border-slate-200 bg-slate-50 p-0.5 text-xs font-medium">
            <button
              className={`rounded-sm px-2 py-1 font-code transition ${lang === "zh" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"}`}
              type="button"
              onClick={() => setLang("zh")}
            >
              中
            </button>
            <button
              className={`rounded-sm px-2 py-1 font-code transition ${lang === "en" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"}`}
              type="button"
              onClick={() => setLang("en")}
            >
              EN
            </button>
          </div>
          <button className="inline-flex items-center gap-2 rounded border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-400/25" type="button">
            <ShoppingBag className="size-4" />
            <span className="hidden sm:inline">{t("购买记录")}</span>
          </button>
          <button className="inline-flex items-center gap-2 rounded bg-slate-800 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400/25" type="button">
            <UserPlus className="size-4" />
            <span className="hidden sm:inline">{t("登录/注册")}</span>
          </button>
        </div>
      </div>
    </header>
  );
}

function Footer() {
  const t = useT();

  return (
    <footer id="contact" className="bg-[#07111f] px-5 py-10 text-slate-300 lg:px-8">
      <div className="mx-auto flex max-w-7xl flex-col gap-6 md:flex-row md:items-end md:justify-between">
        <div>
          <div className="mb-4 flex gap-5 text-sm">
            <a className="transition hover:text-white" href="mailto:contact@analog-circuit-platform.local">
              {t("联系我们")}
            </a>
            <a className="transition hover:text-white" href="#products">
              {t("关于我们")}
            </a>
            <a className="transition hover:text-white" href="#demo-flow">
              {t("常见问题")}
            </a>
          </div>
          <p className="text-sm text-slate-500">{t("演示占位邮箱：contact@analog-circuit-platform.local")}</p>
        </div>
        <div className="text-sm text-slate-500">{t("版权所有 © 2026")}</div>
      </div>
    </footer>
  );
}

export default function App() {
  const location = useLocation();
  const [selectedCase, setSelectedCase] = useState("dfcfc2");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [density, setDensity] = useState<"comfortable" | "compact">("comfortable");
  const normalizedPath = location.pathname.replace(/\/+$/, "") || "/";
  const isConsultationWorkspace = normalizedPath === "/consultations/new";
  const pageRoutes = (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/services" element={<ServicesPage />} />
      <Route path="/consultations/new" element={<ConsultationWorkspacePage />} />
    </Routes>
  );

  return (
    <div className={`min-h-screen bg-white text-slate-950 ${theme === "dark" ? "dark" : ""}`}>
      {!isConsultationWorkspace && <Header />}
      {isConsultationWorkspace ? pageRoutes : <main>{pageRoutes}</main>}
      {!isConsultationWorkspace && <Footer />}

      {!isConsultationWorkspace && (
        <Tweaks
          selectedCase={selectedCase}
          onCaseChange={setSelectedCase}
          theme={theme}
          onThemeChange={setTheme}
          density={density}
          onDensityChange={setDensity}
        />
      )}
    </div>
  );
}
