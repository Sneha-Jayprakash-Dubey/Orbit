import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import VoiceComposer from "./VoiceComposer";
import { voiceText } from "../services/voiceCopy";

describe("VoiceComposer", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("keeps typed command entry available when speech recognition is unsupported", () => {
    render(<VoiceComposer busy={false} onSubmit={vi.fn(async () => "READY" as const)} />);
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    expect(screen.getByRole("status")).toHaveTextContent(/type without changing your language/i);
    expect(screen.getByTestId("voice-command-input")).toBeInTheDocument();
  });

  it("allows transcript editing before interpretation", async () => {
    const onSubmit = vi.fn(async () => "READY" as const);
    render(<VoiceComposer busy={false} onSubmit={onSubmit} />);
    const input = screen.getByTestId("voice-command-input");
    fireEvent.change(input, { target: { value: "received Rs 500 from Asha Stores on today" } });
    expect(input).toHaveValue("received Rs 500 from Asha Stores on today");
    fireEvent.click(screen.getByTestId("voice-review-command"));
    expect(onSubmit).toHaveBeenCalledWith(
      "received Rs 500 from Asha Stores on today", "en", "en-IN", "received Rs 500 from Asha Stores on today",
    );
  });

  it("loads an example into typed entry without submitting it", () => {
    const onSubmit = vi.fn(async () => "READY" as const);
    render(<VoiceComposer busy={false} onSubmit={onSubmit} />);
    fireEvent.click(screen.getByRole("button", { name: /Goods sold Sold one kg of kaju katli for 1250 rupees/i }));
    expect(screen.getByTestId("voice-command-input")).toHaveValue("Sold one kg of kaju katli for 1250 rupees today");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("does not announce success when interpretation fails", async () => {
    render(<VoiceComposer busy={false} onSubmit={vi.fn(async () => "UNRECOGNIZED" as const)} />);
    fireEvent.change(screen.getByTestId("voice-command-input"), {
      target: { value: "1050 Asha Store se aaj Aaya" },
    });
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(/speech was captured/i));
    expect(screen.getByRole("status")).not.toHaveTextContent(/check the details/i);
    expect(screen.getByTestId("original-transcript")).toHaveTextContent("1050 Asha Store se aaj Aaya");
  });

  it("preserves the original voice transcript while reinterpreting edited text", async () => {
    let fakeRecognition: FakeRecognition | undefined;
    class FakeRecognition {
      lang = "";
      interimResults = false;
      onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onend: (() => void) | null = null;
      constructor() {
        fakeRecognition = this;
      }
      start() {}
      stop() {}
    }
    Object.defineProperty(window, "SpeechRecognition", {
      configurable: true,
      value: FakeRecognition,
    });
    const onSubmit = vi.fn(async () => "READY" as const);
    render(<VoiceComposer busy={false} onSubmit={onSubmit} />);
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    fakeRecognition?.onresult?.({
      results: [Object.assign([{ transcript: "Asha Stores sent me Rs 1050 today" }], { isFinal: true })],
    });

    const input = screen.getByTestId("voice-command-input");
    fireEvent.change(input, { target: { value: "Asha Stores sent me Rs 1500 today" } });
    fireEvent.click(screen.getByTestId("voice-review-command"));

    await waitFor(() => expect(onSubmit).toHaveBeenCalledWith(
      "Asha Stores sent me Rs 1500 today", "en", "en-IN", "Asha Stores sent me Rs 1050 today",
    ));
    expect(screen.getByText("Asha Stores sent me Rs 1050 today")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/check the details/i);
    delete (window as Window & { SpeechRecognition?: unknown }).SpeechRecognition;
  });

  it("submits one final transcript after recognition ends without requiring another tap", async () => {
    let fakeRecognition: FakeRecognition | undefined;
    class FakeRecognition {
      lang = "";
      interimResults = false;
      onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onend: (() => void) | null = null;
      constructor() { fakeRecognition = this; }
      start() {}
      stop() {}
    }
    const utterance = "\u0a86\u0ab6\u0abe \u0ab8\u0acd\u0a9f\u0acb\u0ab0\u0acd\u0ab8\u0aa8\u0ac7 \u0ae7\u0ae8\u0ae6\u0ae6 \u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe";
    Object.defineProperty(window, "SpeechRecognition", { configurable: true, value: FakeRecognition });
    const onSubmit = vi.fn(async () => "READY" as const);
    render(<VoiceComposer busy={false} initialLanguage="gu" onSubmit={onSubmit} />);
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    fakeRecognition?.onresult?.({ results: [Object.assign([{ transcript: utterance }], { isFinal: true })] });
    fakeRecognition?.onresult?.({ results: [Object.assign([{ transcript: utterance }], { isFinal: true })] });
    expect(onSubmit).not.toHaveBeenCalled();
    fakeRecognition?.onend?.();
    await waitFor(() => expect(onSubmit).toHaveBeenCalledOnce());
    expect(onSubmit).toHaveBeenCalledWith(utterance, "gu", "gu-IN", utterance);
    delete (window as Window & { SpeechRecognition?: unknown }).SpeechRecognition;
  });

  it("ignores a late final event after the user stops a recognition session", async () => {
    let fakeRecognition: FakeRecognition | undefined;
    class FakeRecognition {
      lang = "";
      interimResults = false;
      onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onend: (() => void) | null = null;
      constructor() { fakeRecognition = this; }
      start() {}
      stop() {}
      abort() {}
    }
    Object.defineProperty(window, "SpeechRecognition", { configurable: true, value: FakeRecognition });
    const onSubmit = vi.fn(async () => "READY" as const);
    render(<VoiceComposer busy={false} initialLanguage="hi" onSubmit={onSubmit} />);
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    fakeRecognition?.onresult?.({
      results: [Object.assign([{ transcript: "Asha se 1020 rupaye mile" }], { isFinal: true })],
    });
    const lateEnd = fakeRecognition?.onend;
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    lateEnd?.();
    expect(onSubmit).not.toHaveBeenCalled();
    delete (window as Window & { SpeechRecognition?: unknown }).SpeechRecognition;
  });

  it("shows a localized fallback when a matching speech voice is unavailable", async () => {
    render(<VoiceComposer busy={false} initialLanguage="gu" onSubmit={vi.fn(async () => "READY" as const)} />);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(voiceText("gu", "voiceUnavailable")));
  });
  it("uses the selected speech locale and offers explicit cancellation", async () => {
    let fakeRecognition: { lang: string; aborted: boolean } | undefined;
    class FakeRecognition {
      lang = "";
      interimResults = false;
      onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onend: (() => void) | null = null;
      aborted = false;
      constructor() { fakeRecognition = this; }
      start() {}
      stop() {}
      abort() { this.aborted = true; }
    }
    Object.defineProperty(window, "SpeechRecognition", { configurable: true, value: FakeRecognition });
    render(<VoiceComposer busy={false} onSubmit={vi.fn(async () => "READY" as const)} />);
    const transcript = screen.getByTestId("voice-command-input");
    fireEvent.change(transcript, { target: { value: "We got Rs 1000 from Asha stores." } });
    const language = screen.getByTestId("speech-language");
    expect(language).toHaveDisplayValue("English");
    const options = [
      ["English", "en", "en-IN"],
      ["हिन्दी", "hi", "hi-IN"],
      ["ગુજરાતી", "gu", "gu-IN"],
    ] as const;
    for (const [label, value, locale] of options) {
      expect(screen.getByRole("option", { name: label })).toHaveValue(value);
      fireEvent.change(language, { target: { value } });
      expect(language).toHaveDisplayValue(label);
      fireEvent.click(screen.getByTestId("voice-mic-control"));
      expect(fakeRecognition?.lang).toBe(locale);
      fireEvent.click(screen.getByTestId("voice-mic-control"));
    }
    expect(transcript).toHaveValue("");
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    fireEvent.click(screen.getByTestId("voice-cancel-recognition"));
    expect(fakeRecognition?.aborted).toBe(true);
    expect(screen.getByRole("status")).toHaveTextContent(voiceText("gu", "cancelListening"));
    delete (window as Window & { SpeechRecognition?: unknown }).SpeechRecognition;
  });

  it("starts from and persists the business speech-language preference", async () => {
    const onLanguageChange = vi.fn().mockResolvedValue(undefined);
    render(<VoiceComposer busy={false} initialLanguage="gu" onLanguageChange={onLanguageChange}
      onSubmit={vi.fn(async () => "READY" as const)} />);
    const language = screen.getByTestId("speech-language");
    expect(language).toHaveValue("gu");
    fireEvent.change(language, { target: { value: "hi" } });
    await waitFor(() => expect(onLanguageChange).toHaveBeenCalledWith("hi"));
  });

  it("keeps the transcript recognition locale when the selected language changes", async () => {
    const onSubmit = vi.fn(async () => "READY" as const);
    render(<VoiceComposer busy={false} onSubmit={onSubmit} />);
    const input = screen.getByTestId("voice-command-input");
    fireEvent.change(input, { target: { value: "received Rs 1250 from Asha Stores today" } });
    fireEvent.change(screen.getByTestId("speech-language"), { target: { value: "hi" } });
    expect(input).toHaveValue("received Rs 1250 from Asha Stores today");
    fireEvent.click(screen.getByTestId("voice-review-command"));
    await waitFor(() => expect(onSubmit).toHaveBeenCalledWith(
      "received Rs 1250 from Asha Stores today", "en", "en-IN", "received Rs 1250 from Asha Stores today",
    ));
  });

  it("distinguishes an empty recognition result and states that no speech was captured", async () => {
    let fakeRecognition: FakeRecognition | undefined;
    class FakeRecognition {
      lang = "";
      interimResults = false;
      onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onend: (() => void) | null = null;
      constructor() { fakeRecognition = this; }
      start() {}
      stop() {}
    }
    Object.defineProperty(window, "SpeechRecognition", { configurable: true, value: FakeRecognition });
    render(<VoiceComposer busy={false} initialLanguage="hi" onSubmit={vi.fn(async () => "READY" as const)} />);
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    fakeRecognition?.onend?.();
    expect(await screen.findByRole("status")).toHaveTextContent(voiceText("hi", "noSpeech"));
    expect(screen.getByTestId("original-transcript")).toHaveTextContent(voiceText("hi", "noSpeech"));
    delete (window as Window & { SpeechRecognition?: unknown }).SpeechRecognition;
  });

  it("shows a clear recognition error and keeps text entry usable", async () => {
    let fakeRecognition: FakeRecognition | undefined;
    class FakeRecognition {
      lang = "";
      interimResults = false;
      onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onend: (() => void) | null = null;
      constructor() {
        fakeRecognition = this;
      }
      start() {}
      stop() {}
    }
    Object.defineProperty(window, "SpeechRecognition", {
      configurable: true,
      value: FakeRecognition,
    });
    render(<VoiceComposer busy={false} onSubmit={vi.fn(async () => "READY" as const)} />);
    fireEvent.click(screen.getByTestId("voice-mic-control"));
    expect(screen.getByTestId("voice-mic-control")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/listening/i);
    fakeRecognition?.onerror?.({ error: "not-allowed" });
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(/allow microphone access/i));
    expect(screen.getByTestId("voice-command-input")).toBeEnabled();
    delete (window as Window & { SpeechRecognition?: unknown }).SpeechRecognition;
  });
});
