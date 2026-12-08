import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Language auto-detect: on first visit (no `lang` cookie), pick RU/EN from the
// browser's Accept-Language header and persist it. Default is EN. Users can still
// switch manually; their choice overwrites this cookie.
export function middleware(req: NextRequest) {
  if (req.cookies.get("lang")) return NextResponse.next();
  const al = (req.headers.get("accept-language") || "").trim().toLowerCase();
  const lang = al.startsWith("ru") ? "ru"
    : al.startsWith("es") ? "es"
    : al.startsWith("ar") ? "ar"
    : al.startsWith("hi") ? "hi"
    : "en";
  const res = NextResponse.next();
  res.cookies.set("lang", lang, { path: "/", maxAge: 60 * 60 * 24 * 365 });
  return res;
}

export const config = {
  // Run on app pages only; skip Next internals, API, static landing, and files.
  matcher: ["/((?!_next|api|landing|v2|favicon).*)"],
};
