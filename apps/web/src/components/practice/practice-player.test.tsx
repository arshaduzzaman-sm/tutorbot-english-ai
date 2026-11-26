import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/render";
import { PracticePlayer } from "./practice-player";

const post = vi.fn();
vi.mock("@/lib/client-api", () => ({ browserApi: async () => ({ POST: post }) }));

const base = { difficulty: "beginner", instructions: "Do it.", learningObjective: "Read carefully.", options: [], category: null };
const words = { ...base, id: "q1", externalId: "ctw-1", categoryCode: "complete_the_words",
  content: { text: "Animals sleep. Th{{1}} hunt at night.", prefixes: { "1": "Th" } } };
const sentence = { ...base, id: "q2", externalId: "bs-1", categoryCode: "build_sentence",
  content: { prompt: "Where is the library?", paragraphs: [{ id: "w2", text: "is here" }, { id: "w1", text: "It" }] } };

describe("PracticePlayer", () => {
  beforeEach(() => post.mockReset());

  it("marks Complete the Words, then builds a sentence with buttons and shows results", async () => {
    const user = userEvent.setup();
    post.mockResolvedValueOnce({ data: { score_ratio: 1, is_correct: true, correct_answer: { blanks: { "1": "ey" } },
      parts: [], explanation: "Pronoun.", note: "Practice marking: not an official TOEFL score." } });
    post.mockResolvedValueOnce({ data: { score_ratio: 0, is_correct: false, correct_answer: { order: ["w1", "w2"] },
      parts: [], explanation: "Order.", note: "n" } });
    renderWithIntl(<PracticePlayer questions={[words, sentence]} />);

    expect(screen.getByText("Tip: Read carefully.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Please answer the question first.");
    await user.type(screen.getByLabelText("Missing letters for word 1, which starts with Th"), "e1y");
    await user.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(await screen.findByText(/All correct! You scored 100%/)).toBeInTheDocument();
    expect(post.mock.calls[0]?.[1].body).toMatchObject({ response: { blanks: { "1": "ey" } }, mode: "learn" });
    expect(screen.getByText("Correct answer: (1) They")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next question" }));
    await user.click(screen.getByLabelText(/^Practice mode/));
    expect(screen.getByRole("timer")).toHaveTextContent("Time so far: 0:00");
    expect(screen.getByText("Where is the library?")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Move up: It" }));
    expect(screen.getByTestId("sentence-preview")).toHaveTextContent("It is here");
    await user.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(post.mock.calls[1]?.[1].body).toMatchObject({ response: { order: ["w1", "w2"] }, mode: "practice" });
    expect(await screen.findByText("Correct answer: It is here.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "See my results" }));
    expect(screen.getByTestId("practice-done")).toHaveTextContent("You answered 2 questions. Your average was 50%.");
  });

  it("review mode hides the mode choice and tip, sends mode review and shows the notebook change", async () => {
    const user = userEvent.setup();
    post.mockResolvedValueOnce({ data: { notebook: "moved", score_ratio: 1, is_correct: true,
      correct_answer: { blanks: { "1": "ey" } }, parts: [], explanation: "e", note: "n" } });
    renderWithIntl(<PracticePlayer questions={[words]} fixedMode="review" />);
    expect(screen.queryByRole("group", { name: "Mode" })).not.toBeInTheDocument();
    expect(screen.queryByText(/Tip:/)).not.toBeInTheDocument();
    await user.type(screen.getByLabelText(/Missing letters for word 1/), "ey");
    await user.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(await screen.findByTestId("notebook-note")).toHaveTextContent("Mistake notebook updated.");
    expect(post.mock.calls[0]?.[1].body.mode).toBe("review");
  });
});
