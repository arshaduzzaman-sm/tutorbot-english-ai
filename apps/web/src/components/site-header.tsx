import { BookOpen, ChartLine, LayoutDashboard, LogIn, MessageCircle, PencilLine, Timer, UserRound } from "lucide-react";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { Logo } from "@/components/logo";
import { buttonVariants } from "@/components/ui/button";
import { authMode } from "@/lib/env";
import { createClient } from "@/lib/supabase/server";

export async function SiteHeader() {
  const t = await getTranslations("common");
  const tn = await getTranslations("nav");
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  // Local mode has no login, so there is nothing to log out of or register for.
  const accounts = authMode() === "accounts";

  return (
    <header className="border-b border-border bg-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Logo />
        <nav aria-label={tn("main")} className="flex flex-wrap items-center gap-2">
          {user ? (
            <>
              <Link href="/dashboard" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <LayoutDashboard aria-hidden="true" className="size-4" />
                {t("dashboard")}
              </Link>
              <Link href="/lessons" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <BookOpen aria-hidden="true" className="size-4" />
                {tn("lessons")}
              </Link>
              <Link href="/practice" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <PencilLine aria-hidden="true" className="size-4" />
                {tn("practice")}
              </Link>
              <Link href="/exams" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <Timer aria-hidden="true" className="size-4" />
                {tn("exams")}
              </Link>
              <Link href="/progress" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <ChartLine aria-hidden="true" className="size-4" />
                {tn("progress")}
              </Link>
              <Link href="/tutor" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <MessageCircle aria-hidden="true" className="size-4" />
                {tn("tutor")}
              </Link>
              <Link href="/profile" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <UserRound aria-hidden="true" className="size-4" />
                {t("profile")}
              </Link>
              {accounts && (
                <form action="/auth/signout" method="post">
                  <button type="submit" className={buttonVariants({ variant: "outline", size: "sm" })}>
                    {t("logout")}
                  </button>
                </form>
              )}
            </>
          ) : accounts ? (
            <>
              <Link href="/login" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <LogIn aria-hidden="true" className="size-4" />
                {t("login")}
              </Link>
              <Link href="/register" className={buttonVariants({ variant: "primary", size: "sm" })}>
                {t("register")}
              </Link>
            </>
          ) : null}
        </nav>
      </div>
    </header>
  );
}
