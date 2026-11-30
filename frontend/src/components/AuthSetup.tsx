import { useState } from "react";
import { api, setActiveBusinessId } from "../services/apiClient";
import type { Business } from "../types";
import { speak } from "../services/voiceService";
import { voiceLanguages, voiceText } from "../services/voiceCopy";

interface Props {
  onAuthenticated: (business: Business) => void;
}

export default function AuthSetup({ onAuthenticated }: Props) {
  const [mode, setMode] = useState<"register" | "login">("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [businessName, setBusinessName] = useState("");
  const [businessType, setBusinessType] = useState("");
  const [interfaceLanguage, setInterfaceLanguage] = useState(() => {
    const saved = typeof localStorage === "undefined" ? null : localStorage.getItem("orbit-language");
    return voiceLanguages.some((item) => item.code === saved) ? saved! : "en";
  });
  const [spokenLanguages, setSpokenLanguages] = useState<string[]>([interfaceLanguage]);
  const [error, setError] = useState("");
  const [speechNotice, setSpeechNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [choosingBusiness, setChoosingBusiness] = useState(false);
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [memberships, setMemberships] = useState<Array<{
    business_id: string;
    business_name: string;
    role: string;
  }>>([]);

  function preventSubmit(event: React.FormEvent) {
    event.preventDefault();
  }

  async function handleSubmit(event: React.FormEvent) {
    preventSubmit(event);
    setBusy(true);
    setError("");
    try {
      if (mode === "login") {
        const result = await api.login(email, password);
        if (result.memberships.length === 0) {
          throw new Error("This account does not have access to a business yet.");
        }
        if (result.memberships.length > 1) {
          setMemberships(result.memberships);
          setSelectedBusinessId(result.memberships[0].business_id);
          setChoosingBusiness(true);
          return;
        }
        setActiveBusinessId(result.memberships[0].business_id);
        const me = await api.me();
        onAuthenticated(me.business);
      } else {
        const result = await api.register({
          email,
          password,
          business_name: businessName,
          business_type: businessType,
          interface_language: interfaceLanguage,
          spoken_languages: spokenLanguages,
          preferences: { recognition_language: interfaceLanguage, speech_language: interfaceLanguage },
        });
        const selectedLocale = voiceLanguages.find((item) => item.code === interfaceLanguage)?.locale;
        if (selectedLocale) speak(voiceText(interfaceLanguage, "welcome"), selectedLocale);
        onAuthenticated(result.business);
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not complete setup.");
    } finally {
      setBusy(false);
    }
  }

  async function chooseBusiness(event: React.FormEvent) {
    event.preventDefault();
    if (!memberships.some((membership) => membership.business_id === selectedBusinessId)) {
      setError("Choose one of your listed businesses.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      setActiveBusinessId(selectedBusinessId);
      const me = await api.me();
      onAuthenticated(me.business);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not open that business.");
      setActiveBusinessId(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-shell">
      <section className="card auth-card" aria-labelledby="auth-title">
        <p className="eyebrow">ORBIT BUSINESS SETUP</p>
        <h1 id="auth-title">{mode === "register" ? "Set up your business" : "Sign in"}</h1>
        <div className="language-cards" role="group" aria-label="Choose your language / તમારી ભાષા પસંદ કરો / अपनी भाषा चुनें / तुमची भाषा निवडा">
          {voiceLanguages.map((item) => <div key={item.code} className={`language-card ${interfaceLanguage === item.code ? "active" : ""}`}>
            <button type="button" aria-pressed={interfaceLanguage === item.code}
              onClick={() => {
                setInterfaceLanguage(item.code);
                setSpokenLanguages([item.code]);
                localStorage.setItem("orbit-language", item.code);
                const result = speak(voiceText(item.code, "welcome"), item.locale);
                setSpeechNotice(result === "unavailable" ? voiceText(item.code, "voiceUnavailable") : "");
              }}>
              <span lang={item.locale}>{item.nativeName}</span><small>{item.englishName}</small>
            </button>
            <button className="language-sample" type="button" aria-label={`${item.nativeName} sample`}
              onClick={() => {
                const result = speak(voiceText(item.code, "welcome"), item.locale);
                setSpeechNotice(result === "unavailable" ? voiceText(item.code, "voiceUnavailable") : "");
              }}>🔊</button>
          </div>)}
        </div>
        {speechNotice && <p className="hint" role="status">{speechNotice}</p>}
        <div className="auth-mode" aria-label="Choose setup mode">
          <button type="button" className={mode === "register" ? "active" : ""} onClick={() => { setMode("register"); setChoosingBusiness(false); }}>New business</button>
          <button type="button" className={mode === "login" ? "active" : ""} onClick={() => { setMode("login"); setChoosingBusiness(false); }}>Existing account</button>
        </div>
        {choosingBusiness ? (
          <form onSubmit={chooseBusiness}>
            <p className="hint">This account belongs to more than one business. Choose which records to open.</p>
            <label htmlFor="business-choice">Business
              <select id="business-choice" value={selectedBusinessId} onChange={(event) => setSelectedBusinessId(event.target.value)}>
                {memberships.map((membership) => (
                  <option key={membership.business_id} value={membership.business_id}>
                    {membership.business_name} · {membership.role.toLowerCase()}
                  </option>
                ))}
              </select>
            </label>
            {error && <p className="validation-note" role="alert">{error}</p>}
            <div className="review-actions">
              <button type="button" className="button secondary" disabled={busy} onClick={() => setChoosingBusiness(false)}>Back</button>
              <button type="submit" className="button primary" disabled={busy || !selectedBusinessId}>
                {busy ? "Opening..." : "Open business"}
              </button>
            </div>
          </form>
        ) : (
        <form onSubmit={handleSubmit}>
          <label>Email
            <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          </label>
          <label>Password
            <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={8} />
          </label>
          {mode === "register" && (
            <>
              <label>Business name
                <input value={businessName} onChange={(event) => setBusinessName(event.target.value)} required maxLength={120} />
              </label>
              <label>Business type
                <input value={businessType} onChange={(event) => setBusinessType(event.target.value)} required maxLength={48} placeholder="Retail, services, manufacturing..." />
              </label>
              <label>Interface language
                <select value={interfaceLanguage} onChange={(event) => {
                  setInterfaceLanguage(event.target.value);
                  setSpokenLanguages([event.target.value]);
                  localStorage.setItem("orbit-language", event.target.value);
                }}>
                  {voiceLanguages.map((item) => <option key={item.code} value={item.code}>{item.nativeName}</option>)}
                </select>
              </label>
              <label>Spoken languages
                <select multiple value={spokenLanguages} onChange={(event) => setSpokenLanguages(
                  Array.from(event.target.selectedOptions, (option) => option.value),
                )}>
                  {voiceLanguages.map((item) => <option key={item.code} value={item.code}>{item.englishName}</option>)}
                </select>
              </label>
              <p className="hint">Interface and spoken-language choices are preferences. Live multilingual recognition remains unverified.</p>
            </>
          )}
          {error && <p className="validation-note" role="alert">{error}</p>}
          <button type="submit" className="button primary" disabled={busy}>
            {busy ? "Working..." : mode === "register" ? "Create local business" : "Sign in"}
          </button>
        </form>
        )}
      </section>
    </main>
  );
}
