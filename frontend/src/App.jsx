import React, { useMemo, useRef, useState } from "react";
import { fetchChord, normalizeChord } from "./api.js";
import { canSpeak, speak, stopSpeaking, formatVoicingForSpeech } from "./speech.js";

function clampInt(v, min, max, fallback) {
  const n = Number(v);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(min, Math.min(max, Math.trunc(n)));
}

export default function App() {
  const [chordInput, setChordInput] = useState("G7");

  // Results / search constraints
  const [maxResults, setMaxResults] = useState(20);
  const [maxFret, setMaxFret] = useState(20);
  const [maxSpan, setMaxSpan] = useState(5);

  // NEW: tighter constraints (defaults you requested)
  const [maxMutes, setMaxMutes] = useState(3);
  const [minSounding, setMinSounding] = useState(4);

  const [minStartFret, setMinStartFret] = useState(0);
  const [maxStartFret, setMaxStartFret] = useState(20);

  // Existing strict extension mode
  const [strictJazz, setStrictJazz] = useState(false);

  // NEW: jazz behaviors
  const [jazzMode, setJazzMode] = useState(false);
  const [allowRootOmit, setAllowRootOmit] = useState(false);

  // VoiceOver typing echo fallback (ARIA live)
  const [echoTyping, setEchoTyping] = useState(true);
  const [typingEchoText, setTypingEchoText] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState(null);

  const statusRef = useRef(null);
  const ttsAvailable = useMemo(() => canSpeak(), []);

  function updateEcho(label, value) {
    if (!echoTyping) return;
    setTypingEchoText(`${label}: ${value}`);
  }

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    setData(null);

    const rawName = chordInput.trim();
    if (!rawName) {
      setError(
        "Please enter a chord name, like C, Am, Dmaj7, G9, F#m7b5, Bb13, or slash chords like G/C and F#/Am."
      );
      statusRef.current?.focus();
      return;
    }

    const minPos = clampInt(minStartFret, 0, 20, 0);
    const maxPos = clampInt(maxStartFret, 0, 20, 20);
    if (minPos > maxPos) {
      setError("Start fret range is invalid: Min Start Fret must be <= Max Start Fret.");
      statusRef.current?.focus();
      return;
    }

    // Enforce your preferred defaults (backend also enforces)
    const effMaxSpan = clampInt(maxSpan, 3, 8, 5);
    const effMaxMutes = clampInt(maxMutes, 0, 6, 3);

    // Allow shell grips only when jazz_mode + allow_root_omit (by design)
    const effMinSounding = (() => {
      const ms = clampInt(minSounding, 1, 6, 4);
      if (jazzMode && allowRootOmit) return ms; // user can lower this for shells
      return Math.max(ms, 4); // keep strict by default
    })();

    setLoading(true);
    try {
      const norm = await normalizeChord(rawName);
      const queryForShapes = norm?.normalized ? norm.normalized : rawName;

      if (ttsAvailable) {
        if (norm?.normalized && norm.normalized !== rawName) {
          speak(`Interpreting "${rawName}" as "${norm.normalized}".`);
        } else if (norm?.normalized) {
          speak(`Chord "${norm.normalized}".`);
        } else {
          speak(`Chord "${rawName}".`);
        }
      }

      const result = await fetchChord(queryForShapes, {
        max_results: clampInt(maxResults, 1, 30, 20),
        max_fret: clampInt(maxFret, 5, 20, 20),
        max_span: effMaxSpan,
        max_mutes: effMaxMutes,
        min_sounding: effMinSounding,
        min_start_fret: minPos,
        max_start_fret: maxPos,
        strict: strictJazz,

        jazz_mode: jazzMode,
        allow_root_omit: allowRootOmit,
        // We keep the dominant guide-tone rule ON by default; backend default is true.
        // require_dom_3rd_7th: true,
      });

      result.query = rawName;
      if (norm?.normalized) result.normalized = norm.normalized;

      setData(result);

      if (ttsAvailable && result.voicings?.length) {
        const first = result.voicings[0];
        speak(
          `Chord ${result.normalized}. Chord tones: ${result.chord_tones.join(", ")}. ` +
            `First voicing: ${formatVoicingForSpeech(first)}`
        );
      }

      statusRef.current?.focus();
    } catch (err) {
      setError(err?.message || "Failed to fetch chord shapes.");
      statusRef.current?.focus();
    } finally {
      setLoading(false);
    }
  }

  function speakVoicing(v) {
    speak(formatVoicingForSpeech(v));
  }

  return (
    <div className="page">
      <header className="header">
        <h1>tell-me-chords</h1>
        <p>
          Type a guitar chord name and get playable shapes. Supports symbolic chords (G#m7b5),
          English phrases (G sharp minor seven flat five), and slash/polychords (G/C, F#/Am).
        </p>
      </header>

      {/* VoiceOver typing echo region */}
      <div
        style={{
          position: "absolute",
          left: "-9999px",
          top: "auto",
          width: "1px",
          height: "1px",
          overflow: "hidden",
        }}
        role="status"
        aria-live="polite"
        aria-atomic="true"
      >
        {typingEchoText}
      </div>

      <main className="main">
        <form className="card" onSubmit={onSubmit} aria-label="Chord search form">
          <div className="field">
            <label htmlFor="chord">Chord name</label>
            <input
              id="chord"
              aria-label="Chord name"
              type="text"
              value={chordInput}
              onChange={(e) => {
                setChordInput(e.target.value);
                updateEcho("Chord name", e.target.value);
              }}
              placeholder='Examples: C, Am, Dmaj7, G9, "G sharp minor seven flat five", G/C, F#/Am'
              autoComplete="off"
            />
          </div>

          <div className="grid3" role="group" aria-label="Search constraints">
            <div className="field">
              <label htmlFor="maxResults">Max results</label>
              <input
                id="maxResults"
                aria-label="Max results"
                type="number"
                min="1"
                max="30"
                value={maxResults}
                onChange={(e) => {
                  setMaxResults(e.target.value);
                  updateEcho("Max results", e.target.value);
                }}
              />
            </div>

            <div className="field">
              <label htmlFor="maxFret">Max fret</label>
              <input
                id="maxFret"
                aria-label="Max fret"
                type="number"
                min="5"
                max="20"
                value={maxFret}
                onChange={(e) => {
                  setMaxFret(e.target.value);
                  updateEcho("Max fret", e.target.value);
                }}
              />
            </div>

            <div className="field">
              <label htmlFor="maxSpan">Max span</label>
              <input
                id="maxSpan"
                aria-label="Max span"
                type="number"
                min="3"
                max="8"
                value={maxSpan}
                onChange={(e) => {
                  setMaxSpan(e.target.value);
                  updateEcho("Max span", e.target.value);
                }}
              />
            </div>
          </div>

          {/* NEW: tighter default constraints */}
          <div className="grid3" role="group" aria-label="Playability constraints">
            <div className="field">
              <label htmlFor="maxMutes">Max muted strings</label>
              <input
                id="maxMutes"
                aria-label="Max muted strings"
                type="number"
                min="0"
                max="6"
                value={maxMutes}
                onChange={(e) => {
                  setMaxMutes(e.target.value);
                  updateEcho("Max muted strings", e.target.value);
                }}
              />
            </div>

            <div className="field">
              <label htmlFor="minSounding">Min sounding strings</label>
              <input
                id="minSounding"
                aria-label="Min sounding strings"
                type="number"
                min="1"
                max="6"
                value={minSounding}
                onChange={(e) => {
                  setMinSounding(e.target.value);
                  updateEcho("Min sounding strings", e.target.value);
                }}
              />
            </div>

            <div className="field">
              <label htmlFor="positionTip">Tip</label>
              <input
                id="positionTip"
                aria-label="Tip"
                type="text"
                value="Example: 6–7 includes E9 7-6-7-7-7"
                readOnly
              />
            </div>
          </div>

          <div className="grid3" role="group" aria-label="Fret position constraints">
            <div className="field">
              <label htmlFor="minStartFret">Min start fret</label>
              <input
                id="minStartFret"
                aria-label="Min start fret"
                type="number"
                min="0"
                max="20"
                value={minStartFret}
                onChange={(e) => {
                  setMinStartFret(e.target.value);
                  updateEcho("Min start fret", e.target.value);
                }}
              />
            </div>

            <div className="field">
              <label htmlFor="maxStartFret">Max start fret</label>
              <input
                id="maxStartFret"
                aria-label="Max start fret"
                type="number"
                min="0"
                max="20"
                value={maxStartFret}
                onChange={(e) => {
                  setMaxStartFret(e.target.value);
                  updateEcho("Max start fret", e.target.value);
                }}
              />
            </div>

            <div className="field">
              <div style={{ paddingTop: "0.35rem" }}>
                {loading ? <strong>Working…</strong> : <span>&nbsp;</span>}
              </div>
            </div>
          </div>

          {/* Options */}
          <div className="grid3" role="group" aria-label="Options">
            <div className="field">
              <label>
                <input
                  type="checkbox"
                  checked={strictJazz}
                  onChange={(e) => {
                    setStrictJazz(e.target.checked);
                    updateEcho("Strict extensions", e.target.checked ? "on" : "off");
                  }}
                />{" "}
                Strict extensions (require 9/11/13 if requested)
              </label>
            </div>

            <div className="field">
              <label>
                <input
                  type="checkbox"
                  checked={jazzMode}
                  onChange={(e) => {
                    const on = e.target.checked;
                    setJazzMode(on);
                    // If jazz mode turns off, also turn off root omission
                    if (!on) setAllowRootOmit(false);
                    updateEcho("Jazz mode", on ? "on" : "off");
                  }}
                />{" "}
                Jazz mode (enables rootless/shell options)
              </label>
              <div style={{ fontSize: "0.9rem", opacity: 0.85, paddingTop: "0.25rem" }}>
                Tip: turn on Jazz mode + Root omission to allow 2–3 note shell grips.
              </div>
            </div>

            <div className="field">
              <label>
                <input
                  type="checkbox"
                  checked={allowRootOmit}
                  disabled={!jazzMode}
                  onChange={(e) => {
                    const on = e.target.checked;
                    setAllowRootOmit(on);
                    updateEcho("Allow root omission", on ? "on" : "off");
                  }}
                />{" "}
                Allow root omission (jazz)
              </label>
            </div>
          </div>

          <div className="grid3" role="group" aria-label="Accessibility">
            <div className="field">
              <label>
                <input
                  type="checkbox"
                  checked={echoTyping}
                  onChange={(e) => {
                    setEchoTyping(e.target.checked);
                    setTypingEchoText("");
                  }}
                />{" "}
                VoiceOver typing echo (fallback)
              </label>
            </div>

            <div className="field">
              <div style={{ paddingTop: "0.35rem" }}>
                {strictJazz ? <strong>Strict extensions ON</strong> : <span>Strict extensions off</span>}
              </div>
            </div>

            <div className="field">
              <div style={{ paddingTop: "0.35rem" }}>
                {jazzMode ? <strong>Jazz mode ON</strong> : <span>Jazz mode off</span>}
              </div>
            </div>
          </div>

          <div className="buttons">
            <button type="submit" disabled={loading}>
              {loading ? "Finding shapes..." : "Find chord shapes"}
            </button>

            <button
              type="button"
              onClick={() => stopSpeaking()}
              disabled={!ttsAvailable}
              aria-disabled={!ttsAvailable}
              title={ttsAvailable ? "Stop speech" : "Speech not available in this browser"}
            >
              Stop speech
            </button>
          </div>

          <div
            tabIndex={-1}
            ref={statusRef}
            className="status"
            role={error ? "alert" : "status"}
            aria-live={error ? "assertive" : "polite"}
            aria-atomic="true"
          >
            {error ? <div className="error">Error: {error}</div> : null}

            {data ? (
              <div>
                <div>
                  <strong>Input:</strong> {data.query}
                </div>
                <div>
                  <strong>Interpreted as:</strong> {data.normalized}
                </div>
                <div>
                  <strong>Chord tones:</strong> {data.chord_tones.join(", ")}
                </div>
                <div>
                  <strong>Voicings found:</strong> {data.voicings.length}
                </div>
              </div>
            ) : (
              !loading && <div>Enter a chord and press “Find chord shapes”.</div>
            )}
          </div>
        </form>

        {data?.voicings?.length ? (
          <section className="card" aria-label="Chord shapes results">
            <h2>Chord shapes</h2>
            <ul className="list">
              {data.voicings.map((v, idx) => (
                <li key={idx} className="row">
                  <div className="rowMain">
                    <div className="rowTitle">
                      <strong>{v.name}</strong>
                    </div>

                    <div className="rowMeta">
                      <span>Frets (E A D G B e): </span>
                      <code>{v.frets.map((f) => (f == null ? "x" : String(f))).join(" ")}</code>

                      <span className="sep">•</span>

                      <span>Notes: </span>
                      <code>{v.notes.join(" ")}</code>

                      <span className="sep">•</span>

                      <span>Span {v.span}</span>

                      <span className="sep">•</span>

                      <span>Start {v.start_fret}</span>
                    </div>
                  </div>

                  <div className="rowActions">
                    <button type="button" onClick={() => speakVoicing(v)} disabled={!ttsAvailable}>
                      Speak
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
      </main>

      <footer className="footer">
        <p>
          Try: <code>G9</code>, <code>Dmaj7</code>, <code>F#m7b5</code>, <code>Bb13</code>,{" "}
          <code>G/C</code>, <code>F#/Am</code>.
        </p>
      </footer>
    </div>
  );
}