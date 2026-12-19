import { getTranslations } from "next-intl/server";
import { Card, CardBody, CardTitle } from "@/components/ui/card";

export const metadata = { title: "Almost ready" };
export const dynamic = "force-dynamic";

/** Shown (local mode) when the web server could not sign this computer's learner in. */
export default async function LocalSetupPage() {
  const t = await getTranslations("localSetup");
  return (
    <div className="mx-auto max-w-2xl px-4 py-16">
      <Card>
        <CardTitle>
          <h1 className="text-2xl font-bold text-primary">{t("title")}</h1>
        </CardTitle>
        <CardBody className="space-y-4">
          <p>{t("body")}</p>
          <p>{t("step")}</p>
          <pre className="overflow-x-auto rounded-lg bg-muted p-3 text-sm text-foreground"><code>make start</code></pre>
          <p className="text-sm">{t("accounts")}</p>
        </CardBody>
      </Card>
    </div>
  );
}
