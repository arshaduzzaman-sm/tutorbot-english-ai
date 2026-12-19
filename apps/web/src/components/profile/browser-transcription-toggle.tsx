"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { browserTranscriptionOn, browserTranscriptionReady, setBrowserTranscription } from "@/lib/browser-stt";

/** Optional (SPEC 6.3): Whisper runs in this browser; only the words and their timings go to the server. */
export function BrowserTranscriptionToggle() {
  const t = useTranslations("profile");
  const [ready, setReady] = useState<boolean | null>(null);
  const [on, setOn] = useState(false);
  useEffect(() => {
    void browserTranscriptionReady().then((ok) => {
      setOn(browserTranscriptionOn());
      setReady(ok);
    });
  }, []);
  function toggle() {
    setBrowserTranscription(!on);
    setOn(!on);
  }
  return (
    <div className="space-y-2" data-testid="browser-transcription">
      <p className="text-sm text-muted-foreground">{t("browserSttBody")}</p>
      {ready === false ? (
        <p role="status" data-testid="browser-stt-state">{t("browserSttMissing")}</p>
      ) : (
        <>
          <p role="status" data-testid="browser-stt-state">{on ? t("browserSttOn") : t("browserSttOff")}</p>
          <Button type="button" variant="outline" size="sm" disabled={ready === null} onClick={toggle}>
            {on ? t("browserSttStop") : t("browserSttStart")}
          </Button>
        </>
      )}
    </div>
  );
}
