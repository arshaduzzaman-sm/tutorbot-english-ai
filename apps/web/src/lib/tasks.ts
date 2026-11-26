/**
 * TOEFL iBT task groups and timings from ETS's 2026 test specifications (checked 2026-11-26):
 * https://www.ets.org/pdfs/toefl/toefl-ibt-test-specifications-2026.pdf
 * Times in seconds. `prepare` = time before the microphone opens; `answer` = recording or writing time.
 */
export const SPEAKING = new Set(["listen_and_repeat", "take_an_interview"]);
export const WRITING = new Set(["write_email", "academic_discussion"]);
/** Speaking tasks whose prompt is heard (audio plays once in Exam mode). */
export const SPOKEN_PROMPT = new Set(["listen_and_repeat", "take_an_interview"]);

type Timing = { prepare: number | null; answer: number; tone: boolean };
export const SPEAKING_TIMING: Record<string, Timing> = {
  // ETS does not publish the Listen and Repeat response time; 12 s is our practice choice (verified=false).
  listen_and_repeat: { prepare: null, answer: 12, tone: true },
  take_an_interview: { prepare: null, answer: 45, tone: true }, // ETS: 45 seconds, no preparation
};
/** ETS gives the time only. Word counts are our practice guide (verified=false), never a hard limit. */
export const WRITING_TIMING: Record<string, { minutes: number; minWords: number; maxWords: number }> = {
  write_email: { minutes: 7, minWords: 80, maxWords: 150 },
  academic_discussion: { minutes: 10, minWords: 100, maxWords: 200 },
};

export const wordCount = (text: string) => (text.match(/[A-Za-z0-9']+/g) ?? []).length;
export const clock = (s: number) => `${Math.floor(Math.max(s, 0) / 60)}:${String(Math.max(s, 0) % 60).padStart(2, "0")}`;
