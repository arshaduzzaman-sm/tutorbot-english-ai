"use client";

import { ArrowDown, ArrowUp } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";

export type Paragraph = { id: string; text: string };
export type SetQuestion = { key: string; question: string; options: { label: string; text: string }[] };
export type Post = { name: string; text: string };
export type QuestionContent = {
  text?: string;
  /** Complete the Words: the letters shown before each gap. */
  prefixes?: Record<string, string>;
  passage?: string;
  question?: string;
  /** Question sets (Read in Daily Life, Academic Passage, conversations, announcements, talks). */
  questions?: SetQuestion[];
  /** Build a Sentence: what the other person says. Writing tasks: the task text. */
  prompt?: string;
  paragraphs?: Paragraph[];
  scenario?: string;
  points?: string[];
  professor?: Post;
  posts?: Post[];
};
export type Option = { label: string; body: string };
export type AnswerState = {
  blanks?: Record<string, string>;
  answers?: Record<string, string>;
  selected?: string[];
  order?: string[];
};

/** The empty answer for an auto-marked TOEFL task. */
export function emptyAnswer(q: { categoryCode: string; content: unknown }): AnswerState {
  const c = (q.content ?? {}) as QuestionContent;
  if (q.categoryCode === "build_sentence") return { order: (c.paragraphs ?? []).map((p) => p.id) };
  if (q.categoryCode === "complete_the_words") return { blanks: {} };
  if (c.questions) return { answers: {} };
  return { selected: [] };
}

export function isAnswered(q: { content: unknown }, a: AnswerState): boolean {
  const c = (q.content ?? {}) as QuestionContent;
  if (a.order) return true;
  if (a.answers) return (c.questions ?? []).every((x) => a.answers?.[x.key]);
  if (a.blanks) {
    const gaps = (c.text ?? "").match(/\{\{\d+\}\}/g) ?? [];
    return gaps.length > 0 && gaps.every((g) => a.blanks?.[g.slice(2, -2)]?.trim());
  }
  return (a.selected?.length ?? 0) > 0;
}

/**
 * A text with {{n}} gaps. Complete the Words shows the first letters of each word (content.prefixes) and a small box
 * for the missing letters.
 */
export function BlanksView({
  content, value, onChange, disabled, wrong,
}: {
  content: QuestionContent;
  value: Record<string, string>;
  onChange: (v: Record<string, string>) => void;
  disabled?: boolean;
  wrong?: Set<string>;
}) {
  const t = useTranslations("practice");
  const pieces = (content.text ?? "").split(/\{\{(\d+)\}\}/);
  return (
    <p className="leading-10 text-foreground">
      {pieces.map((piece, i) => {
        if (i % 2 === 0) return <span key={i}>{piece}</span>;
        const prefix = content.prefixes?.[piece] ?? "";
        return (
          <span key={i} className="whitespace-nowrap">
            <span aria-hidden="true" className="font-medium">{prefix}</span>
            <input
              type="text"
              aria-label={t("lettersFor", { n: piece, prefix })}
              value={value[piece] ?? ""}
              disabled={disabled}
              aria-invalid={wrong?.has(piece) || undefined}
              autoComplete="off"
              autoCapitalize="off"
              spellCheck={false}
              onChange={(e) => onChange({ ...value, [piece]: e.target.value.replace(/[^A-Za-z]/g, "") })}
              style={{ width: `${Math.max(3, prefix.length + 1)}ch` }}
              className="mr-1 rounded border-b-2 border-border bg-white px-1 py-0.5 font-medium aria-[invalid]:border-danger"
            />
          </span>
        );
      })}
    </p>
  );
}

export function ChoicesView({
  name, question, options, single, value, onChange, disabled, wrong,
}: {
  name: string;
  question: string;
  options: Option[];
  single: boolean;
  value: string[];
  onChange: (v: string[]) => void;
  disabled?: boolean;
  wrong?: boolean;
}) {
  const t = useTranslations("practice");
  return (
    <fieldset className="space-y-2" disabled={disabled} aria-invalid={wrong || undefined}>
      <legend className="mb-2 font-medium text-foreground">
        {question} <span className="text-sm font-normal text-muted-foreground">{single ? t("selectOne") : t("selectAll")}</span>
      </legend>
      {options.map((o) => (
        <label key={o.label}
          className="flex cursor-pointer items-start gap-3 rounded-xl border border-border bg-white p-3 has-[:checked]:border-accent-blue has-[:checked]:bg-blue-50">
          <input
            type={single ? "radio" : "checkbox"}
            name={name}
            value={o.label}
            checked={value.includes(o.label)}
            onChange={(e) =>
              onChange(single ? [o.label] : e.target.checked ? [...value, o.label] : value.filter((v) => v !== o.label))
            }
            className="mt-1 size-4"
          />
          <span><span className="font-semibold">{o.label}.</span> {o.body}</span>
        </label>
      ))}
    </fieldset>
  );
}

/** A question set: several single-answer questions about one text or recording. */
export function SetView({
  name, questions, value, onChange, disabled, wrong,
}: {
  name: string;
  questions: SetQuestion[];
  value: Record<string, string>;
  onChange: (v: Record<string, string>) => void;
  disabled?: boolean;
  wrong?: Set<string>;
}) {
  const t = useTranslations("practice");
  return (
    <ol className="space-y-6">
      {questions.map((x, i) => (
        <li key={x.key} className={wrong?.has(x.key) ? "rounded-xl ring-2 ring-danger p-2" : undefined}>
          <ChoicesView
            name={`${name}-${x.key}`}
            question={t("setQuestion", { n: i + 1, total: questions.length, text: x.question })}
            options={x.options.map((o) => ({ label: o.label, body: o.text }))}
            single
            value={value[x.key] ? [value[x.key]!] : []}
            disabled={disabled}
            onChange={([label]) => onChange({ ...value, [x.key]: label ?? "" })}
          />
        </li>
      ))}
    </ol>
  );
}

/** Reorder with Up/Down buttons (keyboard and screen readers) and native drag and drop (mouse). */
export function ReorderView({
  paragraphs, order, onChange, disabled, inline,
}: { paragraphs: Paragraph[]; order: string[]; onChange: (v: string[]) => void; disabled?: boolean; inline?: boolean }) {
  const t = useTranslations("practice");
  const [dragging, setDragging] = useState<string | null>(null);
  const byId = new Map(paragraphs.map((p) => [p.id, p.text]));
  const move = (from: number, to: number) => {
    if (to < 0 || to >= order.length) return;
    const next = [...order];
    const [item] = next.splice(from, 1);
    next.splice(to, 0, item!);
    onChange(next);
  };
  return (
    <div className="space-y-2">
      <p className="text-sm text-muted-foreground">{t("reorderHelp")}</p>
      {inline && (
        <p className="rounded-xl bg-muted p-3 font-medium" aria-live="polite" data-testid="sentence-preview">
          {order.map((id) => byId.get(id) ?? id).join(" ")}
        </p>
      )}
      <ol className={inline ? "flex flex-wrap gap-2" : "space-y-2"}>
        {order.map((id, i) => {
          const text = byId.get(id) ?? id;
          return (
            <li
              key={id}
              draggable={!disabled}
              onDragStart={() => setDragging(id)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => { if (dragging) move(order.indexOf(dragging), i); setDragging(null); }}
              className="flex items-center gap-2 rounded-xl border border-border bg-white p-2"
            >
              {!inline && <span className="font-semibold text-primary" aria-hidden="true">{i + 1}.</span>}
              <span className="flex-1"><span className="sr-only">{t("position", { n: i + 1 })}: </span>{text}</span>
              <span className="flex gap-1">
                <Button type="button" size="sm" variant="ghost" disabled={disabled || i === 0} onClick={() => move(i, i - 1)}
                  aria-label={t("moveUp", { text })}>
                  <ArrowUp aria-hidden="true" className="size-4" />
                </Button>
                <Button type="button" size="sm" variant="ghost" disabled={disabled || i === order.length - 1} onClick={() => move(i, i + 1)}
                  aria-label={t("moveDown", { text })}>
                  <ArrowDown aria-hidden="true" className="size-4" />
                </Button>
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
