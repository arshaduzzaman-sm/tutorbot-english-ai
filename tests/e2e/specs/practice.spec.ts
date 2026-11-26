import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { newLearner } from "./helpers";

const WCAG = ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"];
const CTW_RIGHT = ["mals", "led", "ey", "ve", "es"];

test("learner practises reading tasks with instant marking, and the hub shows their results", async ({ page, request }) => {
  await newLearner(page, request, /4\. TOEFL iBT Preparation/);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Practice" }).click();
  await expect(page).toHaveURL(/\/practice$/);
  await expect(page.getByRole("region", { name: "Reading" }).getByRole("link", { name: /^Practise: / })).toHaveCount(3);

  // Complete the Words, Learn mode: five gaps right, five wrong
  await page.getByRole("link", { name: "Practise: Complete the Words" }).click();
  await expect(page.getByText(/Tip:/)).toBeVisible();
  for (let n = 1; n <= 10; n++) {
    await page.getByLabel(new RegExp(`^Missing letters for word ${n},`)).fill(CTW_RIGHT[n - 1] ?? "zz");
  }
  await page.getByRole("button", { name: "Check my answer" }).click();
  const outcome = page.getByTestId("practice-outcome");
  await expect(outcome).toContainText("You scored 50%.");
  await expect(outcome).toContainText("Correct answer: (1) animals, (2) called");
  await expect(outcome).toContainText("not an official TOEFL score");
  const axe = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(axe.violations.map((v) => v.id)).toEqual([]);

  // Read in Daily Life: a question set, one answer right
  await page.getByRole("link", { name: "Back to practice" }).click();
  await page.getByRole("link", { name: "Practise: Read in Daily Life" }).click();
  await page.getByRole("group", { name: /^1\. What is changing/ }).getByLabel(/^D\./).check();
  await page.getByRole("group", { name: /^2\. Why is the pool closed/ }).getByLabel(/^A\./).check();
  await page.getByRole("button", { name: "Check my answer" }).click();
  await expect(page.getByTestId("practice-outcome")).toContainText("Correct answer: 1: D, 2: D");

  // Build a Sentence with the keyboard-friendly buttons, Practice mode
  await page.goto("/practice/build_sentence");
  await page.getByLabel(/^Practice mode/).check();
  await expect(page.getByRole("timer")).toBeVisible();
  await expect(page.getByText("Where did you buy that backpack?")).toBeVisible();
  await page.getByRole("button", { name: "Move up: got it", exact: true }).click();
  await page.getByRole("button", { name: "Move up: got it", exact: true }).click();
  await page.getByRole("button", { name: "Move up: campus", exact: true }).click();
  await expect(page.getByTestId("sentence-preview")).toHaveText("I got it at the campus store");
  await page.getByRole("button", { name: "Check my answer" }).click();
  await expect(page.getByTestId("practice-outcome")).toContainText("All correct! You scored 100%.");

  await page.goto("/practice");
  const ctw = page.getByRole("listitem").filter({ hasText: "Complete the Words" });
  await expect(ctw).toContainText("Tried once");
  await expect(ctw).toContainText("Your average: 50%");
});

test("learner practises listening tasks; the transcript is shown in Learn mode only", async ({ page, request }) => {
  await newLearner(page, request, /4\. TOEFL iBT Preparation/);
  await page.goto("/practice");
  await expect(page.getByRole("region", { name: "Listening" }).getByRole("link", { name: /^Practise: / })).toHaveCount(4);

  await page.getByRole("link", { name: "Practise: Listen and Choose a Response" }).click();
  await page.getByRole("button", { name: "Show transcript" }).click();
  await expect(page.getByTestId("transcript")).toHaveText("Do you know where the library is?");
  await page.getByLabel(/^A\./).check();
  await page.getByRole("button", { name: "Check my answer" }).click();
  await expect(page.getByTestId("practice-outcome")).toContainText("All correct! You scored 100%.");

  await page.getByRole("button", { name: "Next question" }).click();
  await page.getByLabel(/^Practice mode/).check();
  await expect(page.getByRole("button", { name: "Show transcript" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Play audio" })).toBeVisible();
  const axe = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(axe.violations.map((v) => v.id)).toEqual([]);

  // Listen to an Academic Talk: a three-question set
  await page.getByRole("link", { name: "Back to practice" }).click();
  await page.getByRole("link", { name: "Practise: Listen to an Academic Talk" }).click();
  await page.getByRole("group", { name: /^1\. What makes leaves green/ }).getByLabel(/^B\./).check();
  await page.getByRole("group", { name: /^2\. Why do yellow/ }).getByLabel(/^B\./).check();
  await page.getByRole("group", { name: /^3\. What is special/ }).getByLabel(/^C\./).check();
  await page.getByRole("button", { name: "Check my answer" }).click();
  await expect(page.getByTestId("practice-outcome")).toContainText("All correct! You scored 100%.");
});
