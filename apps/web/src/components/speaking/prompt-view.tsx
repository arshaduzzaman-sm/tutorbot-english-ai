import { useTranslations } from "next-intl";
import type { Post } from "@/components/practice/question-views";

export type TaskContent = {
  scenario?: string;
  prompt?: string;
  points?: string[];
  professor?: Post;
  posts?: Post[];
};

/** What a speaking or writing task shows on screen (spoken prompts are played by AudioPlayer). */
export function PromptView({ content }: { content: TaskContent }) {
  const t = useTranslations("writing");
  return (
    <div className="space-y-3">
      {content.scenario && <p className="rounded-xl bg-muted p-4" data-testid="scenario">{content.scenario}</p>}
      {content.professor ? (
        <div className="space-y-3" data-testid="discussion">
          <div className="rounded-xl border border-border bg-white p-4">
            <p className="font-semibold">{content.professor.name}</p>
            <p>{content.professor.text}</p>
          </div>
          {(content.posts ?? []).map((p) => (
            <div key={p.name} className="ml-4 rounded-xl bg-muted p-4">
              <p className="font-semibold">{p.name}</p>
              <p>{p.text}</p>
            </div>
          ))}
        </div>
      ) : (
        content.prompt && <p className="rounded-xl bg-muted p-4 font-medium" data-testid="task-prompt">{content.prompt}</p>
      )}
      {content.points && content.points.length > 0 && (
        <div>
          <p className="font-medium">{t("inYourEmail")}</p>
          <ul className="list-disc pl-6">
            {content.points.map((p) => <li key={p}>{p}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
