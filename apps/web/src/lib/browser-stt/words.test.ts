import { describe, expect, it } from "vitest";
import { toText, toWords } from "./words";

describe("toWords", () => {
  it("keeps word order, trims text and fills a missing end time", () => {
    const words = toWords(
      [
        { text: " Bees", timestamp: [0.1, 0.4] },
        { text: " are", timestamp: [0.5, null] },
        { text: " ", timestamp: [0.9, 1] },
        { text: " important.", timestamp: [1.0, 1.6] },
      ],
      3,
    );
    expect(words).toEqual([
      { word: "Bees", start: 0.1, end: 0.4 },
      { word: "are", start: 0.5, end: 0.9 },
      { word: "important.", start: 1, end: 1.6 },
    ]);
    expect(toText(words)).toBe("Bees are important.");
  });

  it("never goes backwards or past the end of the recording, as the API requires", () => {
    const words = toWords(
      [
        { text: "one", timestamp: [2, 2.5] },
        { text: "two", timestamp: [1.5, 9] },
      ],
      4,
    );
    expect(words[1]).toEqual({ word: "two", start: 2, end: 4 });
  });
});
