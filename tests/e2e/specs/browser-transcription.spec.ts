import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";
import { newLearner } from "./helpers";

// Optional in-browser transcription (SPEC 6.3). Runs only when `make browser-ai` has put the model files in place,
// and a speech voice (macOS `say` or espeak-ng) can make the fake microphone's audio.
const MODEL = resolve(dirname(fileURLToPath(import.meta.url)), "../../../apps/web/public/browser-ai/models/onnx-community/whisper-base.en_timestamped/config.json");
const SENTENCE = "The library opens early on weekdays and closes late on Friday evenings.";

function speech(): string | null {
  const wav = join(mkdtempSync(join(tmpdir(), "tutorbot-")), "speech.wav");
  const tools: [string, string[]][] = [
    ["say", ["-o", wav, "--data-format=LEI16@16000", SENTENCE]],
    ["espeak-ng", ["-w", wav, SENTENCE]],
  ];
  for (const [cmd, args] of tools) {
    try {
      execFileSync(cmd, args, { stdio: "ignore" });
      return wav;
    } catch {
      /* try the next voice */
    }
  }
  return null;
}

const wav = existsSync(MODEL) ? speech() : null;
test.skip(!wav, "needs make browser-ai and a speech voice (say or espeak-ng)");
test.use({
  launchOptions: {
    args: [
      "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${wav}`,
      "--autoplay-policy=no-user-gesture-required", "--enable-unsafe-webgpu",
    ],
    ...(process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {}),
  },
});

test("speech is transcribed in the browser and only text and timings reach the server", async ({ page, request }) => {
  test.setTimeout(180_000);
  const hosts = new Set<string>();
  const audioUploads: string[] = [];
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (u.protocol.startsWith("http") || u.protocol.startsWith("ws")) hosts.add(u.hostname); // not blob: or data:
    if (/\/speaking\/questions\/[^/]+\/recording/.test(r.url())) audioUploads.push(r.url());
  });
  await newLearner(page, request, /3\. Intermediate English/);
  await page.goto("/profile");
  await page.getByRole("button", { name: "Transcribe in this browser" }).click();
  await expect(page.getByTestId("browser-stt-state")).toContainText("On:");

  await page.goto("/practice/read_aloud");
  await page.getByRole("button", { name: "I agree, let me record" }).click();
  await page.getByLabel("Learn mode").check();
  await page.getByRole("button", { name: "Start recording" }).click();
  await expect(page.getByText("Recording…")).toBeVisible();
  await page.waitForTimeout(6000);
  await page.getByRole("button", { name: "Stop recording" }).click();
  await page.getByRole("button", { name: "Get feedback" }).click();

  const result = page.getByTestId("evaluation-result");
  await expect(result).toBeVisible({ timeout: 150_000 });
  await expect(page.getByTestId("eval-transcript")).toContainText(/library/i);
  await expect(page.getByTestId("eval-transcript")).toContainText(/weekdays/i);
  await expect(result).toContainText("Pronunciation was not checked");
  await expect(result.getByText("Oral fluency")).toBeVisible();
  await expect(page.getByLabel("Your recording")).toHaveCount(0);
  expect(audioUploads).toEqual([]);
  expect([...hosts].filter((h) => h !== "localhost" && h !== "127.0.0.1")).toEqual([]);
});
