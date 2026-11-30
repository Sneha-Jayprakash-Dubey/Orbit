export interface RecognitionResult {
  transcript: string;
}

export interface RecognitionLike {
  lang: string;
  interimResults: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort?(): void;
}

type RecognitionConstructor = new () => RecognitionLike;

export function getRecognitionConstructor(scope: Window = window): RecognitionConstructor | null {
  const target = scope as Window & {
    SpeechRecognition?: RecognitionConstructor;
    webkitSpeechRecognition?: RecognitionConstructor;
  };
  return target.SpeechRecognition ?? target.webkitSpeechRecognition ?? null;
}

export type SpeechOutputResult = "spoken" | "unavailable";

const pendingVoiceDiscovery = new WeakMap<Window, Set<() => void>>();

function cancelPendingVoiceDiscovery(scope: Window) {
  for (const cancel of Array.from(pendingVoiceDiscovery.get(scope) ?? [])) cancel();
}

export function cancelSpeechOutput(scope: Window = window) {
  cancelPendingVoiceDiscovery(scope);
  scope.speechSynthesis?.cancel();
}

export function speak(text: string, locale = "en-IN", scope: Window = window): SpeechOutputResult {
  cancelPendingVoiceDiscovery(scope);
  return speakWithAvailableVoice(text, locale, scope);
}

function speakWithAvailableVoice(text: string, locale: string, scope: Window): SpeechOutputResult {
  if (!("speechSynthesis" in scope) || !("SpeechSynthesisUtterance" in scope)) return "unavailable";
  const voices = scope.speechSynthesis.getVoices();
  const voice = voices.find((candidate) => candidate.lang.toLowerCase() === locale.toLowerCase())
    ?? voices.find((candidate) => candidate.lang.toLowerCase() === locale.toLowerCase().split("-")[0]);
  if (!voice) return "unavailable";
  try {
    const Utterance = (scope as Window & { SpeechSynthesisUtterance: typeof SpeechSynthesisUtterance }).SpeechSynthesisUtterance;
    const utterance = new Utterance(text);
    utterance.lang = locale;
    utterance.voice = voice;
    utterance.onerror = () => {
      scope.dispatchEvent(new CustomEvent("orbit-voice-unavailable", {
        detail: locale.toLowerCase().split("-")[0],
      }));
    };
    scope.speechSynthesis.cancel();
    scope.speechSynthesis.speak(utterance);
    return "spoken";
  } catch {
    return "unavailable";
  }
}

export function speakAfterVoiceDiscovery(
  text: string,
  locale: string,
  scope: Window = window,
  timeoutMs = 1200,
): Promise<SpeechOutputResult> {
  const firstAttempt = speak(text, locale, scope);
  if (firstAttempt === "spoken" || !("speechSynthesis" in scope)) return Promise.resolve(firstAttempt);
  const synthesis = scope.speechSynthesis;
  return new Promise((resolve) => {
    let settled = false;
    const previous = synthesis.onvoiceschanged;
    const pending = pendingVoiceDiscovery.get(scope) ?? new Set<() => void>();
    pendingVoiceDiscovery.set(scope, pending);
    const finish = (result: SpeechOutputResult) => {
      if (settled) return;
      settled = true;
      scope.clearTimeout(timer);
      if (typeof synthesis.addEventListener === "function") {
        synthesis.removeEventListener("voiceschanged", onVoicesChanged);
      } else if (synthesis.onvoiceschanged === onVoicesChanged) {
        synthesis.onvoiceschanged = previous;
      }
      pending.delete(cancelPending);
      resolve(result);
    };
    const cancelPending = () => finish("unavailable");
    const onVoicesChanged = () => {
      if (speakWithAvailableVoice(text, locale, scope) === "spoken") finish("spoken");
    };
    const timer = scope.setTimeout(() => finish("unavailable"), timeoutMs);
    if (typeof synthesis.addEventListener === "function") {
      synthesis.addEventListener("voiceschanged", onVoicesChanged);
    } else {
      synthesis.onvoiceschanged = onVoicesChanged;
    }
    pending.add(cancelPending);
  });
}
