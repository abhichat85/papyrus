"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import { formatCitation, plain, type Source, type SourceType, type Style } from "@/lib/citation";
import { Choice, NumberField, Options, OutputActions } from "./kit";

const EMPTY: Source = {
  type: "article",
  authors: "",
  year: "",
  title: "",
  container: "",
  volume: "",
  issue: "",
  pages: "",
  publisher: "",
  url: "",
};

/** Shows *italics* as real italics, from the Markdown the formatter writes. */
function Rendered({ text }: { text: string }) {
  return (
    <>
      {text.split(/(\*[^*]+\*)/).map((part, index) =>
        part.startsWith("*") && part.endsWith("*") ? <em key={index}>{part.slice(1, -1)}</em> : <Fragment key={index}>{part}</Fragment>,
      )}
    </>
  );
}

export function CitationFormatter() {
  const [source, setSource] = useState<Source>(EMPTY);
  const [style, setStyle] = useState<Style>("apa");
  const set = (key: keyof Source) => (value: string) => setSource((s) => ({ ...s, [key]: value }));
  const citation = source.title.trim() || source.authors.trim() ? formatCitation(source, style) : "";

  const field = (key: keyof Source, label: string, placeholder = "") => (
    <label className="tool-field">
      <span className="tool-label">{label}</span>
      <input className="tool-input" value={source[key]} placeholder={placeholder} onChange={(event) => set(key)(event.target.value)} />
    </label>
  );

  return (
    <div className="tool-body">
      <Options>
        <Choice
          label="Style"
          value={style}
          options={[
            { value: "apa", label: "APA 7" },
            { value: "mla", label: "MLA 9" },
          ]}
          onChange={setStyle}
        />
        <Choice<SourceType>
          label="Source"
          value={source.type}
          options={[
            { value: "article", label: "Journal article" },
            { value: "book", label: "Book" },
            { value: "webpage", label: "Web page" },
          ]}
          onChange={set("type") as (value: SourceType) => void}
        />
      </Options>
      <div className="tool-form">
        <label className="tool-field tool-form-wide">
          <span className="tool-label">Authors — one per line, as Last, First</span>
          <textarea
            className="tool-textarea"
            rows={3}
            value={source.authors}
            placeholder={"Vaswani, Ashish\nShazeer, Noam"}
            onChange={(event) => set("authors")(event.target.value)}
          />
        </label>
        <div className="tool-form-wide">{field("title", "Title")}</div>
        {field("year", "Year", "2024")}
        {source.type === "article" && field("container", "Journal")}
        {source.type === "webpage" && field("container", "Website name")}
        {source.type === "book" && field("publisher", "Publisher")}
        {source.type === "article" && field("volume", "Volume")}
        {source.type === "article" && field("issue", "Issue")}
        {source.type === "article" && field("pages", "Pages", "12-34")}
        {source.type !== "book" && <div className="tool-form-wide">{field("url", "URL or DOI link (optional)", "https://doi.org/…")}</div>}
      </div>
      <div className="tool-field">
        <div className="tool-output-head">
          <span className="tool-label">Reference</span>
          <span className="tool-actions">
            <OutputActions value={plain(citation)} />
          </span>
        </div>
        <p className="tool-citation" aria-live="polite">
          {citation ? <Rendered text={citation} /> : <span className="tool-placeholder">Fill in the fields to build the reference.</span>}
        </p>
        {citation && (
          <div className="tool-output-head">
            <span className="tool-footnote">Copy keeps the text; set the title in italics where your editor allows. Markdown with italics:</span>
            <OutputActions value={citation} />
          </div>
        )}
      </div>
    </div>
  );
}

type Phase = "focus" | "short" | "long";
const PHASE_LABEL: Record<Phase, string> = { focus: "Focus", short: "Short break", long: "Long break" };

function chime() {
  try {
    const audio = new AudioContext();
    [0, 0.25].forEach((delay) => {
      const tone = audio.createOscillator();
      const gain = audio.createGain();
      tone.frequency.value = 880;
      gain.gain.setValueAtTime(0.0001, audio.currentTime + delay);
      gain.gain.exponentialRampToValueAtTime(0.2, audio.currentTime + delay + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + delay + 0.4);
      tone.connect(gain).connect(audio.destination);
      tone.start(audio.currentTime + delay);
      tone.stop(audio.currentTime + delay + 0.45);
    });
  } catch {
    // No audio available: the title and the screen still change.
  }
}

export function Pomodoro() {
  const [minutes, setMinutes] = useState<Record<Phase, number>>({ focus: 25, short: 5, long: 15 });
  const [phase, setPhase] = useState<Phase>("focus");
  const [left, setLeft] = useState(25 * 60);
  const [running, setRunning] = useState(false);
  const [done, setDone] = useState(0);
  const endsAt = useRef<number | null>(null);
  const originalTitle = useRef<string>("");

  useEffect(() => {
    originalTitle.current = document.title;
    return () => {
      document.title = originalTitle.current;
    };
  }, []);

  // Count from a wall-clock end time, so a throttled background tab stays right.
  useEffect(() => {
    if (!running) return;
    endsAt.current = Date.now() + left * 1000;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.round(((endsAt.current ?? 0) - Date.now()) / 1000));
      setLeft(remaining);
      if (remaining === 0) {
        window.clearInterval(timer);
        chime();
        setRunning(false);
        // Plain values, not updater functions: React may run an updater
        // twice, which would count a session twice.
        const finishedFocus = phase === "focus";
        const completed = finishedFocus ? done + 1 : done;
        const next: Phase = finishedFocus ? (completed % 4 === 0 ? "long" : "short") : "focus";
        setDone(completed);
        setPhase(next);
        setLeft(minutes[next] * 60);
      }
    }, 250);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

  const clock = `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")}`;
  useEffect(() => {
    document.title = running ? `${clock} · ${PHASE_LABEL[phase]}` : originalTitle.current || document.title;
  }, [clock, running, phase]);

  const switchTo = (next: Phase) => {
    setRunning(false);
    setPhase(next);
    setLeft(minutes[next] * 60);
  };

  return (
    <div className="tool-body">
      <Options>
        <Choice
          label="Timer"
          value={phase}
          options={(["focus", "short", "long"] as Phase[]).map((p) => ({ value: p, label: PHASE_LABEL[p] }))}
          onChange={switchTo}
        />
      </Options>
      <div className="tool-timer" data-phase={phase}>
        <span className="tool-timer-clock" role="timer" aria-live="off">
          {clock}
        </span>
        <span className="tool-timer-phase">
          {PHASE_LABEL[phase]} · {done === 1 ? "1 focus session done" : `${done} focus sessions done`}
        </span>
        <div className="tool-run">
          <button type="button" className="btn" onClick={() => setRunning((r) => !r)}>
            {running ? "Pause" : left === minutes[phase] * 60 ? "Start" : "Resume"}
          </button>
          <button type="button" className="btn btn--ghost" onClick={() => switchTo(phase)}>
            Reset
          </button>
        </div>
      </div>
      <Options>
        {(["focus", "short", "long"] as Phase[]).map((p) => (
          <NumberField
            key={p}
            label={`${PHASE_LABEL[p]} minutes`}
            value={minutes[p]}
            min={1}
            max={180}
            onChange={(value) => {
              const v = Math.min(180, Math.max(1, Math.round(value || 1)));
              setMinutes((m) => ({ ...m, [p]: v }));
              if (p === phase && !running) setLeft(v * 60);
            }}
          />
        ))}
      </Options>
      <p className="tool-footnote">A long break comes after every fourth focus session. The tab title shows the time left.</p>
    </div>
  );
}
