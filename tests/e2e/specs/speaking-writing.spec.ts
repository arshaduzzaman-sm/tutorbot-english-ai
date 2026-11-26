import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { newLearner } from "./helpers";

const WCAG = ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"];
const EMAIL = `Hi Sam,

My name is Lee, and I am a first-year student. I would really like to join the hiking club because I enjoy walking outdoors and I want to meet new people this year.

Unfortunately, I cannot come to the first meeting on Thursday, because I have a chemistry lab class at the same time every week.

Could you please tell me how I can still sign up, and when the first hike will be? I would also like to know what equipment I need.

Thanks a lot,
Lee`;

test("a writing task returns a structured evaluation with bands only", async ({ page, request }) => {
  await newLearner(page, request, /3\. Intermediate English/);
  await page.goto("/practice");
  await page.getByRole("link", { name: "Practise: Write an Email" }).click();
  await page.getByLabel("Learn mode").check();
  await expect(page.getByTestId("task-prompt")).toContainText("hiking club");
  await page.getByRole("textbox", { name: "Your answer" }).fill(EMAIL);
  await expect(page.getByTestId("word-count")).toContainText("words");
  await page.getByRole("button", { name: "Get feedback" }).click();
  const result = page.getByTestId("evaluation-result");
  await expect(result).toBeVisible({ timeout: 20_000 });
  await expect(result.getByText("Tone and email conventions", { exact: true })).toBeVisible();
  await expect(result).toContainText("Practice estimate. Not an official TOEFL score.");
  await expect(result).toContainText("Demo mode: AI not connected");
  await expect(result).not.toContainText("/120");
  const axe = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(axe.violations.map((v) => v.id)).toEqual([]);
});

test("a speaking task asks for consent, records with the microphone and is evaluated", async ({ page, request }) => {
  await newLearner(page, request, /3\. Intermediate English/);
  await page.goto("/practice/listen_and_repeat");
  await expect(page.getByTestId("recording-consent")).toBeVisible();
  await page.getByRole("button", { name: "I agree, let me record" }).click();
  await page.getByLabel("Learn mode").check();
  await expect(page.getByTestId("scenario")).toContainText("campus library");
  await page.getByRole("button", { name: "I am ready to speak" }).click();
  await page.getByRole("button", { name: "Start recording" }).click();
  await expect(page.getByText("Recording…")).toBeVisible();
  await page.waitForTimeout(1500);
  await page.getByRole("button", { name: "Stop recording" }).click();
  await page.getByRole("button", { name: "Get feedback" }).click();
  const result = page.getByTestId("evaluation-result");
  await expect(result).toBeVisible({ timeout: 20_000 });
  await expect(result.getByText("Oral fluency")).toBeVisible();
  await expect(page.getByTestId("eval-transcript")).toHaveText("this is a mock transcript");
});

test("the academy explains every task type with examples and sources", async ({ page, request }) => {
  await newLearner(page, request, /3\. Intermediate English/);
  await page.goto("/academy");
  await expect(page.getByRole("link", { name: /Take an Interview/ })).toBeVisible();
  await expect(page.locator("ul li a")).toHaveCount(12);
  await page.getByRole("link", { name: /Write an Email/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Write an Email" })).toBeVisible();
  await expect(page.getByText("Tone and email conventions")).toBeVisible();
  await expect(page.getByRole("heading", { name: "A strong answer" })).toBeVisible();
  await expect(page.getByRole("link", { name: /ets\.org/ })).toBeVisible();
  const axe = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(axe.violations.map((v) => v.id)).toEqual([]);
});

test("a timed drill gives feedback at the end", async ({ page, request }) => {
  await newLearner(page, request, /3\. Intermediate English/);
  await page.goto("/practice/listen_choose_response/drill");
  await page.getByRole("button", { name: "5 questions", exact: true }).click();
  for (let i = 0; i < 5; i++) {
    await expect(page.getByRole("progressbar", { name: `Question ${i + 1} of 5` })).toBeVisible();
    await page.getByRole("radio").first().check();
    await page.getByRole("button", { name: "Next" }).click();
  }
  await expect(page.getByTestId("drill-done")).toContainText("You answered 5 questions");
});

test("the profile page turns voice recording consent on and off", async ({ page, request }) => {
  await newLearner(page, request, /3\. Intermediate English/);
  await page.goto("/profile");
  const state = page.getByTestId("recording-consent-state");
  await expect(state).toContainText("Voice recordings are off");
  await page.getByRole("button", { name: "Allow recordings" }).click();
  await expect(state).toContainText("You have agreed to voice recordings.");
  await page.reload();
  await expect(state).toContainText("You have agreed to voice recordings.");
  await page.getByRole("button", { name: "Stop recordings" }).click();
  await expect(state).toContainText("Voice recordings are off");
});
