"use client";

import { createContext, useContext, useCallback, useMemo, useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { type Lang, LANG_COOKIE, translate, normalizeLang } from "@/lib/i18n";

type Ctx = {
  lang: Lang;
  setLang: (l: Lang, manual?: boolean) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
};

const LangCtx = createContext<Ctx | null>(null);

// Country → language for geo-IP auto-detect (first visit only).
const GEO_MAP: Record<Lang, string[]> = {
  ru: ["RU", "BY", "KZ", "KG", "TJ", "UZ", "AM", "AZ"],
  es: ["ES", "MX", "AR", "CO", "CL", "PE", "VE", "EC", "GT", "CU", "BO", "DO", "HN", "PY", "SV", "NI", "CR", "PA", "UY"],
  ar: ["SA", "AE", "EG", "IQ", "DZ", "MA", "SD", "YE", "SY", "TN", "JO", "LY", "LB", "PS", "OM", "KW", "QA", "BH", "MR"],
  hi: ["IN"],
  en: [],
};

function writeCookie(lang: Lang) {
  document.cookie = `${LANG_COOKIE}=${lang};path=/;max-age=31536000;samesite=lax`;
}

function setDir(l: Lang) {
  if (typeof document !== "undefined") {
    document.documentElement.dir = l === "ar" ? "rtl" : "ltr";
    document.documentElement.lang = l;
  }
}

export function LangProvider({
  initialLang,
  children,
}: {
  initialLang: Lang;
  children: React.ReactNode;
}) {
  const [lang, setLangState] = useState<Lang>(normalizeLang(initialLang));
  const router = useRouter();

  const setLang = useCallback(
    (l: Lang, manual = true) => {
      const next = normalizeLang(l);
      setLangState(next);
      writeCookie(next);
      setDir(next);
      try {
        if (manual) localStorage.setItem("altsr_lang_manual", "1");
      } catch {}
      router.refresh();
    },
    [router],
  );

  // Initial direction + first-visit geo-IP language (manual choice always wins).
  useEffect(() => {
    setDir(lang);
    try {
      if (localStorage.getItem("altsr_lang_manual")) return;
      if (localStorage.getItem("altsr_geo_done")) return;
      localStorage.setItem("altsr_geo_done", "1");
    } catch {
      return;
    }
    fetch("https://ipapi.co/country/")
      .then((r) => r.text())
      .then((c) => {
        const cc = (c || "").trim().toUpperCase();
        if (cc.length !== 2) return;
        let L: Lang = "en";
        (Object.keys(GEO_MAP) as Lang[]).forEach((k) => {
          if (GEO_MAP[k].includes(cc)) L = k;
        });
        if (L !== lang) setLang(L, false);
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const t = useCallback(
    (key: string, vars?: Record<string, string | number>) => translate(lang, key, vars),
    [lang],
  );

  const value = useMemo<Ctx>(() => ({ lang, setLang, t }), [lang, setLang, t]);
  return <LangCtx.Provider value={value}>{children}</LangCtx.Provider>;
}

export function useLang(): Ctx {
  const ctx = useContext(LangCtx);
  if (!ctx) {
    return {
      lang: "en",
      setLang: () => {},
      t: (key, vars) => translate("en", key, vars),
    };
  }
  return ctx;
}
