import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { newLearner } from "./helpers";

const WCAG = ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"];
const EMAIL = `Hi Sam,

I would like to join the hiking club, but I cannot come to the first meeting because I have a lab class.
Could you tell me what I should do next?

Thanks,
Lee`;

/** Completes the shortened test blueprint (e2e_short) in Exam mode, end to end. */
test("a shortened practice test can be completed in Exam mode, resumed after refresh, and reported", async ({ page, request }) => {
  await newLearner(page, request, /3\. Intermediate English/);
  await page.goto("/exams");
  await expect(page.getByRole("button", { name: "Start: Full mock test" })).toBeVisible();
  const axe = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(axe.violations.map((v) => v.id)).toEqual([]);

  // The shortened test blueprint is not listed; start it by its code.
  await page.goto("/exams/start?code=e2e_short");
  await page.getByRole("button", { name: "Start" }).click();
  await expect(page).toHaveURL(/\/exams\/[0-9a-f-]{36}$/);
  const counter = page.getByTestId("exam-counter");

  // Reading: Complete the Words. The section has a clock; refresh resumes at the same question.
  await expect(counter).toHaveText("Question 1 of 6");
  await expect(page.getByRole("timer", { name: "Time left in this section" })).toBeVisible();
  await page.reload();
  await expect(counter).toHaveText("Question 1 of 6");
  const gaps = page.getByLabel(/^Missing letters for word/);
  for (let i = 0; i < (await gaps.count()); i++) await gaps.nth(i).fill("ab");
  await page.getByRole("button", { name: "Next" }).click();

  // Reading: Read in Daily Life (a question set), then Listening: Listen and Choose a Response
  for (const n of [2, 3]) {
    await expect(counter).toHaveText(`Question ${n} of 6`);
    const groups = page.getByRole("group").filter({ has: page.getByRole("radio") });
    for (let i = 0; i < (await groups.count()); i++) await groups.nth(i).getByRole("radio").first().check();
    await page.getByRole("button", { name: "Next" }).click();
  }

  // Writing: Build a Sentence, then Write an Email with ETS's 7-minute timer
  await expect(counter).toHaveText("Question 4 of 6");
  await expect(page.getByTestId("sentence-preview")).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await expect(counter).toHaveText("Question 5 of 6");
  await expect(page.getByText(/Time left: 6:5\d|Time left: 7:00/)).toBeVisible();
  await page.getByRole("textbox", { name: "Your answer" }).fill(EMAIL);
  await page.getByRole("button", { name: "Get feedback" }).click();

  // Speaking: Listen and Repeat
  await expect(counter).toHaveText("Question 6 of 6");
  await expect(page.getByTestId("scenario")).toBeVisible();
  await page.getByRole("button", { name: "Skip this question" }).click();

  const report = page.getByTestId("exam-report");
  await expect(report).toBeVisible();
  await expect(report.getByText("By question type")).toBeVisible();
  await expect(report).toContainText("Practice estimate. Not an official TOEFL score.", { timeout: 30_000 });
  await expect(report.getByText(/still being evaluated/)).toHaveCount(0, { timeout: 30_000 });
  await expect(report.getByRole("rowheader", { name: "Write an Email" })).toBeVisible();
});
