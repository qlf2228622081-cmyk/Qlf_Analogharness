import { createContext, useContext, useState, type ReactNode } from "react";
import { t, type Lang } from "./translations";

interface LanguageContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
}

const LanguageContext = createContext<LanguageContextValue>({
  lang: "zh",
  setLang: () => {},
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>("zh");

  return (
    <LanguageContext.Provider value={{ lang, setLang }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useT() {
  const { lang } = useContext(LanguageContext);
  return (key: string) => t(key, lang);
}

export function useLang() {
  return useContext(LanguageContext);
}
