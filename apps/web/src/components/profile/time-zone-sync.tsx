"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { browserApi } from "@/lib/client-api";

/**
 * Saves this device's time zone (e.g. Asia/Dhaka) when it differs from the stored one, so streaks and
 * "today" follow the learner's own day, then reloads the server data. Renders nothing.
 */
export function TimeZoneSync({ current }: { current: string }) {
  const router = useRouter();
  useEffect(() => {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (!tz || tz === current) return;
    void (async () => {
      const api = await browserApi();
      const res = await api?.PUT("/api/v1/me/time-zone", { body: { time_zone: tz } });
      if (res?.data) router.refresh();
    })();
  }, [current, router]);
  return null;
}
