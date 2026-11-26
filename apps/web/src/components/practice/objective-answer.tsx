"use client";

import { useTranslations } from "next-intl";
import { Markdown } from "@/components/markdown";
import { type AnswerState, BlanksView, ChoicesView, type Option, type QuestionContent, ReorderView, SetView } from "./question-views";

export { emptyAnswer, isAnswered } from "./question-views";
export type ObjectiveItem = { id: string; categoryCode: string; content: unknown; options: Option[] };

/** The answer controls for any auto-marked TOEFL task (practice, timed drills and exams). */
export function ObjectiveAnswer({
  item, value, onChange, disabled, wrong,
}: {
  item: ObjectiveItem;
  value: AnswerState;
  onChange: (a: AnswerState) => void;
  disabled?: boolean;
  /** Keys of wrong gaps or set questions, shown after marking. */
  wrong?: Set<string>;
}) {
  const t = useTranslations("practice");
  const content = (item.content ?? {}) as QuestionContent;
  return (
    <div className="space-y-4">
      {content.passage && <div className="rounded-xl bg-muted p-4"><Markdown>{content.passage}</Markdown></div>}
      {item.categoryCode === "build_sentence" && content.prompt && (
        <p className="rounded-xl border border-border bg-white p-3">
          <span className="font-semibold">{t("otherPerson")}</span> {content.prompt}
        </p>
      )}
      {value.blanks && <BlanksView content={content} value={value.blanks} disabled={disabled} wrong={wrong} onChange={(blanks) => onChange({ blanks })} />}
      {value.answers && (
        <SetView name={`q-${item.id}`} questions={content.questions ?? []} value={value.answers} disabled={disabled}
          wrong={wrong} onChange={(answers) => onChange({ answers })} />
      )}
      {value.selected && (
        <ChoicesView name={`q-${item.id}`} question={content.question ?? t("chooseBest")} options={item.options}
          single value={value.selected} disabled={disabled} onChange={(selected) => onChange({ selected })} />
      )}
      {value.order && (
        <ReorderView paragraphs={content.paragraphs ?? []} order={value.order} disabled={disabled}
          inline={item.categoryCode === "build_sentence"} onChange={(order) => onChange({ order })} />
      )}
    </div>
  );
}
