import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/render";
import { PracticePlayer } from "./practice-player";

const post = vi.fn();
const get = vi.fn();
vi.mock("@/lib/client-api", () => ({ browserApi: async () => ({ POST: post, GET: get }) }));

const cat = { code: "x", name: "x", section: "listening" };
const base = { difficulty: "beginner", instructions: "Listen.", learningObjective: "", category: cat };
const lcr = { ...base, id: "r1", externalId: "lcr-1", categoryCode: "listen_choose_response",
  content: { question: "Choose the best response." },
  options: [{ label: "A", body: "Sure, here you go." }, { label: "B", body: "It is blue." }, { label: "C", body: "At noon." }] };
const talk = { ...base, id: "t1", externalId: "lat-1", categoryCode: "listen_academic_talk", options: [],
  content: { questions: [
    { key: "1", question: "What is the talk about?", options: [{ label: "A", text: "Birds" }, { label: "B", text: "Fish" }, { label: "C", text: "Trees" }] },
    { key: "2", question: "Why do birds fly south?", options: [{ label: "A", text: "Food" }, { label: "B", text: "Music" }, { label: "C", text: "Sport" }] },
  ] } };

describe("Listening practice", () => {
  beforeEach(() => { post.mockReset(); get.mockReset(); });

  it("shows the transcript only in Learn mode and marks a response and a question set", async () => {
    const user = userEvent.setup();
    get.mockResolvedValue({ data: { external_id: "lcr-1", parts: ["Can I borrow your pen?"], transcript: "Can I borrow your pen?" } });
    post.mockResolvedValueOnce({ data: { score_ratio: 1, is_correct: true, correct_answer: { correct: ["A"] },
      parts: [], explanation: "e", note: "n" } });
    post.mockResolvedValueOnce({ data: { score_ratio: 0.5, is_correct: false, correct_answer: { answers: { "1": "A", "2": "A" } },
      parts: [{ key: "1", correct: true }, { key: "2", correct: false }], explanation: "e", note: "n" } });
    renderWithIntl(<PracticePlayer questions={[lcr, talk]} />);

    await user.click(screen.getByRole("button", { name: "Show transcript" }));
    expect(await screen.findByTestId("transcript")).toHaveTextContent("Can I borrow your pen?");
    await user.click(screen.getByLabelText(/Sure, here you go/));
    await user.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(post.mock.calls[0]?.[1].body.response).toEqual({ selected: ["A"] });
    expect(await screen.findByText("Correct answer: A")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next question" }));
    await user.click(screen.getByLabelText(/^Practice mode/));
    expect(screen.queryByRole("button", { name: "Show transcript" })).not.toBeInTheDocument();
    await user.click(screen.getByLabelText(/Birds/));
    await user.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Please answer the question first.");
    await user.click(screen.getByLabelText(/Music/));
    await user.click(screen.getByRole("button", { name: "Check my answer" }));
    expect(post.mock.calls[1]?.[1].body.response).toEqual({ answers: { "1": "A", "2": "B" } });
    expect(await screen.findByText("Correct answer: 1: A, 2: A")).toBeInTheDocument();
  });

  it("explains when the browser has no audio or voice", async () => {
    const user = userEvent.setup();
    renderWithIntl(<PracticePlayer questions={[lcr]} />);
    await user.click(screen.getByRole("button", { name: "Play audio" }));
    expect(await screen.findByText(/Your browser has no speech voice/)).toBeInTheDocument();
    expect(screen.getByText("Played once")).toBeInTheDocument();
  });
});
