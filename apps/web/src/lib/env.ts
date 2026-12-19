// Public values are inlined at build time; server values are read at runtime.
export const publicEnv = {
  supabaseUrl: process.env.NEXT_PUBLIC_SUPABASE_URL ?? "http://127.0.0.1:54321",
  supabaseAnonKey: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? "",
  apiUrl: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000",
  siteUrl: process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000",
};

export function serverEnv() {
  return {
    supabaseUrl: process.env.SUPABASE_URL_INTERNAL ?? publicEnv.supabaseUrl,
    apiUrl: process.env.API_URL_INTERNAL ?? publicEnv.apiUrl,
  };
}

/**
 * local (default): no login. The web server signs this computer's one learner in by itself (scripts/local_learner.py
 * makes the account). accounts: people register and log in with email. Read at runtime on the server only.
 */
export type AuthMode = "local" | "accounts";
export function authMode(): AuthMode {
  return process.env.AUTH_MODE === "accounts" ? "accounts" : "local";
}
export const LOCAL_LEARNER_EMAIL = "learner@tutorbot.local";
