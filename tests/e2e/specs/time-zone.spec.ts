import { expect, test } from "@playwright/test";
import { newLearner } from "./helpers";

// Streaks and "today" follow the learner's own day: the app saves the browser's time zone.
test.use({ timezoneId: "Asia/Dhaka" });

test("the dashboard saves the device time zone and the profile shows it", async ({ page, request }) => {
  await newLearner(page, request, /1\. Beginner English/);
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(async () => {
    await page.goto("/profile");
    await expect(page.getByTestId("time-zone")).toContainText("Asia/Dhaka", { timeout: 1000 });
  }).toPass({ timeout: 15_000 });
});
