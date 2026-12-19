import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { authMode, LOCAL_LEARNER_EMAIL, publicEnv, serverEnv } from "@/lib/env";
import { publicOrigin } from "@/lib/origin";

export const PROTECTED_PREFIXES = ["/dashboard", "/onboarding", "/profile", "/reset-password", "/lessons", "/practice", "/review", "/placement", "/units", "/vocabulary", "/pronunciation", "/academy", "/exams", "/progress", "/tutor", "/admin"];
/** Account pages that make no sense without accounts; local mode sends them (and the landing page) to the dashboard. */
export const ACCOUNT_PAGES = ["/", "/login", "/register", "/forgot-password", "/check-email", "/reset-password"];
export const LOCAL_SETUP_PATH = "/local-setup";

export function isProtected(pathname: string) {
  return PROTECTED_PREFIXES.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

/**
 * True when the Host header names this computer. Local mode signs anyone who reaches the page in, so it must only
 * answer requests for localhost: this blocks DNS rebinding (a web page that points its own name at 127.0.0.1).
 * The ports are bound to 127.0.0.1, so other computers cannot connect at all.
 */
export function isLoopbackHost(host: string | null) {
  if (!host) return false;
  try {
    return ["localhost", "127.0.0.1", "[::1]"].includes(new URL(`http://${host}`).hostname);
  } catch {
    return false;
  }
}

function cookieName() {
  const host = new URL(publicEnv.supabaseUrl).hostname.split(".")[0];
  return `sb-${host}-auth-token`;
}

function redirectKeepingCookies(path: string, request: NextRequest, from: NextResponse) {
  const redirect = NextResponse.redirect(new URL(path, publicOrigin(request.headers)));
  from.cookies.getAll().forEach((c) => redirect.cookies.set(c));
  return redirect;
}

/** Refreshes the Supabase session cookie. Accounts mode: logged-out users go to /login. Local mode: see localMode(). */
export async function updateSession(request: NextRequest) {
  const local = authMode() === "local";
  if (local && !isLoopbackHost(request.headers.get("host"))) {
    return new NextResponse("TutorBot English AI only answers at http://localhost:3000 on this computer.", { status: 403 });
  }

  let response = NextResponse.next({ request });
  const supabase = createServerClient(serverEnv().supabaseUrl, publicEnv.supabaseAnonKey, {
    cookieOptions: { name: cookieName() },
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (toSet) => {
        toSet.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        toSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
      },
    },
  });

  // getUser() validates the token with the auth server (do not trust the cookie alone).
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const path = request.nextUrl.pathname;

  if (!local) {
    if (!user && isProtected(path)) {
      return NextResponse.redirect(new URL(`/login?next=${encodeURIComponent(path)}`, publicOrigin(request.headers)));
    }
    return response;
  }

  // Local mode: there is one learner on this computer and no login.
  if (path === LOCAL_SETUP_PATH) return response;
  const accountPage = ACCOUNT_PAGES.includes(path);
  if (user) return accountPage ? redirectKeepingCookies("/dashboard", request, response) : response;

  // The password is random per computer (in .env), read only here on the server and never sent to the browser.
  const password = process.env.LOCAL_LEARNER_PASSWORD;
  const { error } = password
    ? await supabase.auth.signInWithPassword({ email: LOCAL_LEARNER_EMAIL, password })
    : { error: new Error("LOCAL_LEARNER_PASSWORD is not set") };
  if (error) return NextResponse.rewrite(new URL(LOCAL_SETUP_PATH, request.url));
  return redirectKeepingCookies(accountPage ? "/dashboard" : `${path}${request.nextUrl.search}`, request, response);
}
