import { afterEach, describe, expect, it, vi } from "vitest";
import { cancelSpeechOutput, speak, speakAfterVoiceDiscovery } from "./voiceService";

describe("language-safe speech output", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("does not use an English voice when the selected language voice is missing", () => {
    const english = { lang: "en-US" } as SpeechSynthesisVoice;
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [english], cancel: vi.fn(), speak: vi.fn() },
    });
    vi.stubGlobal("SpeechSynthesisUtterance", class {
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      constructor(public text: string) {}
    });

    expect(speak("નમસ્તે", "gu-IN")).toBe("unavailable");
    expect(window.speechSynthesis.speak).not.toHaveBeenCalled();
  });

  it("waits for voiceschanged before reporting a language voice unavailable", async () => {
    let voiceList: SpeechSynthesisVoice[] = [];
    const speakMock = vi.fn();
    const synthesis = new EventTarget() as SpeechSynthesis;
    Object.defineProperties(synthesis, {
      getVoices: { value: () => voiceList },
      cancel: { value: vi.fn() },
      speak: { value: speakMock },
      onvoiceschanged: { value: null, writable: true },
    });
    Object.defineProperty(window, "speechSynthesis", { configurable: true, value: synthesis });
    vi.stubGlobal("SpeechSynthesisUtterance", class {
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      constructor(public text: string) {}
    });
    const result = speakAfterVoiceDiscovery("નમસ્તે", "gu-IN", window, 1000);
    voiceList = [{ lang: "gu-IN" } as SpeechSynthesisVoice];
    synthesis.dispatchEvent(new Event("voiceschanged"));
    await expect(result).resolves.toBe("spoken");
    expect(speakMock).toHaveBeenCalledOnce();
  });

  it("cancels pending speech discovery before microphone capture", async () => {
    let voiceList: SpeechSynthesisVoice[] = [];
    const speakMock = vi.fn();
    const synthesis = new EventTarget() as SpeechSynthesis;
    Object.defineProperties(synthesis, {
      getVoices: { value: () => voiceList }, cancel: { value: vi.fn() },
      speak: { value: speakMock }, onvoiceschanged: { value: null, writable: true },
    });
    Object.defineProperty(window, "speechSynthesis", { configurable: true, value: synthesis });
    vi.stubGlobal("SpeechSynthesisUtterance", class {
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      constructor(public text: string) {}
    });
    const pending = speakAfterVoiceDiscovery("Welcome", "gu-IN", window, 1000);
    cancelSpeechOutput(window);
    voiceList = [{ lang: "gu-IN" } as SpeechSynthesisVoice];
    synthesis.dispatchEvent(new Event("voiceschanged"));
    await expect(pending).resolves.toBe("unavailable");
    expect(speakMock).not.toHaveBeenCalled();
    expect(synthesis.cancel).toHaveBeenCalledOnce();
  });

  it("surfaces asynchronous synthesis errors to the localized retry UI", () => {
    const voice = { lang: "gu-IN" } as SpeechSynthesisVoice;
    let failPlayback: (() => void) | undefined;
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [voice], cancel: vi.fn(), speak: vi.fn() },
    });
    vi.stubGlobal("SpeechSynthesisUtterance", class {
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      onerror: (() => void) | null = null;
      constructor(public text: string) { failPlayback = () => this.onerror?.(); }
    });
    const unavailable = vi.fn();
    window.addEventListener("orbit-voice-unavailable", unavailable);
    expect(speak("નમસ્તે", "gu-IN")).toBe("spoken");
    failPlayback?.();
    expect(unavailable).toHaveBeenCalledOnce();
    expect((unavailable.mock.calls[0][0] as CustomEvent).detail).toBe("gu");
    window.removeEventListener("orbit-voice-unavailable", unavailable);
  });

  it("selects only a matching Gujarati voice", () => {
    const gujarati = { lang: "gu-IN" } as SpeechSynthesisVoice;
    const speakMock = vi.fn();
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [gujarati], cancel: vi.fn(), speak: speakMock },
    });
    vi.stubGlobal("SpeechSynthesisUtterance", class {
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      constructor(public text: string) {}
    });

    expect(speak("નમસ્તે", "gu-IN")).toBe("spoken");
    expect(speakMock).toHaveBeenCalledOnce();
    const utterance = speakMock.mock.calls[0][0] as SpeechSynthesisUtterance;
    expect(utterance.lang).toBe("gu-IN");
    expect(utterance.voice).toBe(gujarati);
  });

  it.each(["hi-IN", "gu-IN", "en-IN"])("selects the requested %s voice without substituting English", (locale) => {
    const matching = { lang: locale } as SpeechSynthesisVoice;
    const speakMock = vi.fn();
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [{ lang: "en-US" }, matching], cancel: vi.fn(), speak: speakMock },
    });
    vi.stubGlobal("SpeechSynthesisUtterance", class {
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      constructor(public text: string) {}
    });

    expect(speak("Namaste", locale)).toBe("spoken");
    expect((speakMock.mock.calls[0][0] as SpeechSynthesisUtterance).voice).toBe(matching);
  });

  it.each(["hi-IN", "gu-IN"])("does not substitute an English voice for %s", (locale) => {
    const english = { lang: "en-US" } as SpeechSynthesisVoice;
    const speakMock = vi.fn();
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [english], cancel: vi.fn(), speak: speakMock },
    });
    vi.stubGlobal("SpeechSynthesisUtterance", class {
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      constructor(public text: string) {}
    });

    expect(speak("Test", locale)).toBe("unavailable");
    expect(speakMock).not.toHaveBeenCalled();
  });
});
