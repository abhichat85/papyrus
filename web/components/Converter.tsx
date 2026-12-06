"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { hexdump, humanBytes, structureMarks, tokenize } from "@/lib/markdown";
import { durationBand, formatFromName, sizeBucket, track } from "@/lib/analytics";
import { buildPayload } from "@/lib/share";
import BatchList from "@/components/BatchList";
import Ico from "@/components/Ico";
import {
  MAX_BATCH,
  CAP_MESSAGE,
  abortableSleep,
  addFiles,
  announcements,
  batchSummary,
  runQueue,
  selectionAfterAdd,
  type BatchItem,
  type ItemStatus,
  FALLBACK_UPLOAD_LIMIT_BYTES,
  WARMING_MESSAGE,
  uploadLimitFrom,
} from "@/lib/batch";
import { markdownFile, packageZip, stemOf, zipAll } from "@/lib/package";
import { withArticle } from "@/lib/words";

type View = "markdown" | "chunks" | "before";

const SAMPLES = [
  { label: "annual-report.pdf", path: "/samples/annual-report.pdf" },
  { label: "quarterly-review.docx", path: "/samples/quarterly-review.docx" },
  { label: "launch-deck.pptx", path: "/samples/launch-deck.pptx" },
  { label: "revenue-model.xlsx", path: "/samples/revenue-model.xlsx" },
];

/**
 * Hand the browser a file it built itself. The object URL is let go well
 * after the click: iOS Safari only reads the blob once the visitor confirms
 * its download sheet. 40 s is FileSaver.js's figure.
 */
function save(data: Uint8Array, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 40_000);
}

type Said = { n: number; text: string };

/** Once per page load: module state lives as long as the page does. */
let warmed = false;

/** A format page's preset: the drop zone names the format and its sample leads the row. Every format still converts. */
export type ConverterPreset = { label: string; sample?: { label: string; path: string } };

export default function Converter({
  preset,
  entry = "home",
}: {
  preset?: ConverterPreset;
  /** Where the converter sits, for analytics: "home", "convert" or "format:<slug>". */
  entry?: string;
} = {}) {
  // The queue's own array. runQueue mutates it in place and reads it live
  // (files added mid-batch join it), so it lives in a ref and is never
  // swapped out; React renders the copies onChange hands back.
  const itemsRef = useRef<BatchItem[]>([]);
  const filesRef = useRef(new Map<string, File>());
  const statusRef = useRef(new Map<string, ItemStatus>());
  const seenRef = useRef(new Map<string, string>());
  const abortRef = useRef<AbortController | null>(null);
  const runningRef = useRef(false);
  const limitRef = useRef(FALLBACK_UPLOAD_LIMIT_BYTES);
  const saidRef = useRef(0);
  // What the current run has converted, for the batch events.
  const runRef = useRef({ files: 0, failed: 0 });
  const inputRef = useRef<HTMLInputElement>(null);
  // Leaving the page ends the batch: no more uploads, events or analytics
  // from a converter that is no longer on screen.
  const mountedRef = useRef(false);
  const leaveRef = useRef<AbortController | null>(null);
  // Stop and Clear remove (or wait out) the button that has focus; once the
  // screen settles, focus moves to the control that replaced it.
  // Choosing the first files (or a sample) swaps the empty drop zone for the
  // list, taking the focused button with it; focus moves to "Add files".
  const pendingFocusRef = useRef<"actions" | "choose" | "more" | null>(null);
  const chooseRef = useRef<HTMLButtonElement>(null);
  const emptyDropRef = useRef<HTMLDivElement>(null);
  const addRef = useRef<HTMLButtonElement>(null);
  const viewId = useId();
  const resumeRef = useRef<HTMLButtonElement>(null);
  const clearRef = useRef<HTMLButtonElement>(null);

  const [items, setItems] = useState<BatchItem[]>([]);
  const [running, setRunning] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [head, setHead] = useState<{ id: string; bytes: Uint8Array } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [said, setSaid] = useState<Said[]>([]);
  const [over, setOver] = useState(false);
  const [view, setView] = useState<View>("markdown");
  const [limitLabel, setLimitLabel] = useState("Uploads are never stored — files are converted and discarded.");
  const [shares, setShares] = useState<Record<string, string>>({});
  const [shareError, setShareError] = useState<{ id: string; text: string } | null>(null);
  const [sharing, setSharing] = useState(false);

  useEffect(() => {
    mountedRef.current = true;
    const leave = new AbortController();
    leaveRef.current = leave;
    return () => {
      mountedRef.current = false;
      abortRef.current?.abort();
      leave.abort();
    };
  }, []);

  // The upload ceiling is set by wherever this is deployed, so ask rather
  // than hard-coding a number the page might be wrong about. The route
  // sends the ceiling even when the engine behind it is down.
  useEffect(() => {
    fetch("/api/formats")
      .then((response) => response.json())
      .then((body) => {
        limitRef.current = uploadLimitFrom(body);
        if (body?.upload_limit_label) {
          setLimitLabel(`Up to ${body.upload_limit_label} a file, ${MAX_BATCH} at a time · uploads are never stored`);
        }
      })
      .catch(() => undefined);
  }, []);

  // The hosted engine scales to zero. One ping when the converter appears
  // wakes it while the visitor chooses a file; it converts nothing. Strict
  // Mode's second mount, and a remount, do not send another.
  useEffect(() => {
    if (warmed) return;
    warmed = true;
    fetch("/api/warm").catch(() => undefined);
  }, []);

  /** Every new copy of the queue comes through here: render it, and act once on each file's change. */
  const publish = useCallback((next: BatchItem[]) => {
    if (!mountedRef.current) return;
    for (const item of next) {
      const before = statusRef.current.get(item.id);
      if (before === item.status) continue;
      statusRef.current.set(item.id, item.status);
      // The hero's card model listens for these, so it can show the
      // structure of the visitor's own file rather than a fixed sample.
      if (item.status === "converting" && before !== "rate_limited") {
        runRef.current.files += 1;
        track("conversion_started", { format: formatFromName(item.name), size: sizeBucket(item.size), entry });
        window.dispatchEvent(new CustomEvent("papyrus:busy", { detail: { name: item.name } }));
      } else if (item.status === "done" && item.result) {
        const result = item.result;
        track("conversion_completed", {
          format: result.format,
          size: sizeBucket(item.size),
          duration: durationBand(result.duration_ms),
          outcome: item.warnings.length ? "warnings" : "ok",
          entry,
          signed_in: false,
        });
        window.dispatchEvent(
          new CustomEvent("papyrus:converted", {
            detail: { name: result.filename, markdown: result.markdown, recovered: result.recovered },
          }),
        );
      } else if (item.status === "failed" && before) {
        runRef.current.failed += 1;
        track("conversion_failed", {
          format: formatFromName(item.name),
          size: sizeBucket(item.size),
          code: item.code ?? "error",
          entry,
        });
        window.dispatchEvent(new CustomEvent("papyrus:converted", { detail: null }));
      }
    }
    const lines = announcements(seenRef.current, next);
    if (lines.length) {
      setSaid((prev) => [...prev, ...lines.map((text) => ({ n: ++saidRef.current, text }))].slice(-6));
    }
    setItems(next);
  }, [entry]);

  const start = useCallback(async () => {
    if (runningRef.current || !itemsRef.current.some((item) => item.status === "waiting")) return;
    const controller = new AbortController();
    abortRef.current = controller;
    runningRef.current = true;
    runRef.current = { files: 0, failed: 0 };
    // A batch is a run of two or more files; one file is just a conversion.
    const batched = itemsRef.current.filter((item) => item.status === "waiting").length >= 2;
    if (batched) track("batch_started", { files: itemsRef.current.filter((item) => item.status === "waiting").length, entry });
    setRunning(true);
    setStopping(false);
    try {
      await runQueue(itemsRef.current, {
        convert: (id) => {
          const form = new FormData();
          const file = filesRef.current.get(id);
          if (file) form.append("file", file, file.name);
          // Stop lets the file in flight finish; only leaving the page cancels it.
          return fetch("/api/convert", { method: "POST", body: form, signal: leaveRef.current?.signal });
        },
        sleep: (ms) => abortableSleep(ms, controller.signal),
        onChange: publish,
        signal: controller.signal,
      });
      if (batched && mountedRef.current && !controller.signal.aborted) {
        track("batch_completed", { files: runRef.current.files, failed: runRef.current.failed, entry });
      }
      // The run's last word is the batch's outcome, not its last file's.
      const summary = mountedRef.current ? batchSummary(itemsRef.current) : null;
      if (summary) setSaid((prev) => [...prev, { n: ++saidRef.current, text: summary }].slice(-6));
    } finally {
      runningRef.current = false;
      abortRef.current = null;
      if (mountedRef.current) {
        setRunning(false);
        setStopping(false);
      }
    }
  }, [publish, entry]);

  const enqueue = useCallback(
    (files: File[]) => {
      if (!files.length) return;
      const list = itemsRef.current;
      if (list.length === 0 && emptyDropRef.current?.contains(document.activeElement)) pendingFocusRef.current = "more";
      const { items: next, refused } = addFiles(list, files, limitRef.current);
      const added = next.slice(list.length);
      // addFiles only refuses once the cap is reached, so the first
      // `added.length` files are the accepted ones, in order.
      added.forEach((item, index) => filesRef.current.set(item.id, files[index]));
      list.push(...added);
      setNotice(
        refused.length
          ? `${CAP_MESSAGE} ${refused.length === 1 ? "1 file was" : `${refused.length} files were`} left out.`
          : null,
      );
      if (added.length) {
        // A fresh batch shows its first file; files added mid-batch leave
        // the visitor's choice alone. Read now: by the time React runs the
        // updater, start() below has already set the ref.
        const wasRunning = runningRef.current;
        setSelectedId((current) => selectionAfterAdd(current, added[0].id, wasRunning));
      }
      publish([...list]);
      void start();
    },
    [publish, start],
  );

  const loadSample = useCallback(
    async (path: string, label: string) => {
      try {
        const response = await fetch(path);
        if (!response.ok) throw new Error();
        const blob = await response.blob();
        enqueue([new File([blob], label, { type: blob.type })]);
      } catch {
        setNotice(`Sample ${label} is not available in this build.`);
      }
    },
    [enqueue],
  );

  const stop = useCallback(() => {
    if (!abortRef.current || abortRef.current.signal.aborted) return;
    abortRef.current.abort();
    setStopping(true);
    pendingFocusRef.current = "actions";
  }, []);

  const clear = useCallback(() => {
    if (runningRef.current) return;
    itemsRef.current.length = 0;
    filesRef.current.clear();
    statusRef.current.clear();
    seenRef.current.clear();
    setSelectedId(null);
    setHead(null);
    setShares({});
    setShareError(null);
    setNotice(null);
    setView("markdown");
    pendingFocusRef.current = "choose";
    publish([]);
  }, [publish]);

  const selected = items.find((item) => item.id === selectedId) ?? null;
  const result = selected?.result ?? null;
  const done = items.filter((item) => item.status === "done" && item.result);
  const failed = items.filter((item) => item.status === "failed").length;
  const finished = items.filter((item) => item.status === "done").length + failed;
  const waiting = items.filter((item) => item.status === "waiting").length;
  const shareUrl = selected ? shares[selected.id] : undefined;
  const busy = selected?.status === "converting" || selected?.status === "rate_limited";
  // "Without papyrus" needs a baseline; a result without one falls back to the Markdown.
  const shown: View = view === "before" && result && !result.baseline ? "markdown" : view;

  useEffect(() => {
    const want = pendingFocusRef.current;
    if (want === "choose" && items.length === 0) {
      pendingFocusRef.current = null;
      chooseRef.current?.focus();
    } else if (want === "actions" && !running) {
      pendingFocusRef.current = null;
      (resumeRef.current ?? clearRef.current)?.focus();
    } else if (want === "more" && items.length > 0) {
      pendingFocusRef.current = null;
      addRef.current?.focus();
    }
  }, [running, items.length]);

  // The source pane's hex dump is the first bytes of the selected file.
  useEffect(() => {
    if (!selectedId) return;
    const file = filesRef.current.get(selectedId);
    if (!file) return;
    let live = true;
    file
      .slice(0, 512)
      .arrayBuffer()
      .then((buffer) => {
        if (live) setHead({ id: selectedId, bytes: new Uint8Array(buffer) });
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [selectedId]);

  const share = useCallback(async () => {
    if (!selected?.result) return;
    const id = selected.id;
    const result = selected.result;
    setSharing(true);
    setShareError(null);
    try {
      const response = await fetch("/api/share", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(
          buildPayload({
            filename: result.filename,
            format: result.format,
            title: result.title,
            headline: result.headline ?? "Structure preserved, provenance attached.",
            baseline: result.baseline ?? "",
            markdown: result.markdown,
            recovered: result.recovered ?? {},
          }),
        ),
      });
      const body = await response.json();
      if (!response.ok) {
        setShareError({ id, text: body.error ?? "Could not build a share link." });
        return;
      }
      const url = `${window.location.origin}${body.path}`;
      setShares((prev) => ({ ...prev, [id]: url }));
      track("share_created", { format: result.format });
      // Copying is a convenience. A clipboard permission prompt that the
      // viewer declines must not read as "the link could not be built" —
      // the link is on screen either way.
      try {
        await navigator.clipboard?.writeText(url);
      } catch {
        // The URL is rendered below; the reader can copy it by hand.
      }
    } catch {
      setShareError({ id, text: "Could not build a share link." });
    } finally {
      setSharing(false);
    }
  }, [selected]);

  const downloadMarkdown = useCallback((item: BatchItem) => {
    if (!item.result) return;
    const file = markdownFile(item.result);
    save(file.data, file.name, "text/markdown;charset=utf-8");
    track("output_downloaded", { kind: "md", format: item.result.format });
  }, []);

  const downloadAll = useCallback(() => {
    const results = itemsRef.current.flatMap((item) => (item.status === "done" && item.result ? [item.result] : []));
    if (results.length) {
      save(zipAll(results), "papyrus-markdown.zip", "application/zip");
      track("zip_downloaded", { kind: "all", files: results.length });
    }
  }, []);

  const downloadPackage = useCallback(() => {
    if (!result) return;
    // The engine's bundle names its zip the same way.
    save(packageZip(result), `${stemOf(result.filename)}-papyrus.zip`, "application/zip");
    track("zip_downloaded", { kind: "package", files: 1 });
  }, [result]);

  const lines = useMemo(() => (result ? tokenize(result.markdown) : []), [result]);
  const marks = useMemo(() => structureMarks(lines), [lines]);

  const dragProps = {
    onDragOver: (event: React.DragEvent) => {
      event.preventDefault();
      setOver(true);
    },
    onDragLeave: (event: React.DragEvent<HTMLElement>) => {
      if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOver(false);
    },
    onDrop: (event: React.DragEvent) => {
      event.preventDefault();
      setOver(false);
      enqueue(Array.from(event.dataTransfer.files ?? []));
    },
  };

  const presetSample = preset?.sample;
  const samples = useMemo(
    () => (presetSample ? [presetSample, ...SAMPLES.filter((sample) => sample.path !== presetSample.path)] : SAMPLES),
    [presetSample],
  );

  const sampleButtons = (
    <div className="samples">
      {samples.map((sample) => (
        <button
          key={sample.path}
          className="btn btn--ghost btn--small"
          onClick={() => void loadSample(sample.path, sample.label)}
        >
          {sample.label}
        </button>
      ))}
    </div>
  );

  return (
    <div className="converter">
      <div className="converter-bar">
        <span>
          {result
            ? `${result.format} · detected via ${result.detected_via} · ${result.duration_ms} ms`
            : busy
              ? "converting…"
              : selected?.status === "waiting"
                ? "waiting its turn"
                : selected?.status === "failed"
                  ? "conversion failed"
                  : "waiting for a file"}
        </span>
        <div className="tabs">
          <div className="tablist" role="tablist" aria-label="Output view">
            {(["markdown", "chunks", "before"] as View[]).map((key) => (
              <button
                key={key}
                id={`${viewId}-${key}`}
                role="tab"
                className="tab"
                aria-selected={shown === key}
                aria-controls={`${viewId}-panel`}
                // Before a file is converted every view can be opened, and says
                // what it will show; afterwards "Without Papyrus" needs a baseline.
                disabled={Boolean(result) && key === "before" && !result?.baseline}
                onClick={() => setView(key)}
              >
                {key === "chunks"
                  ? `Chunks${result ? ` (${result.chunks.length})` : ""}`
                  : key === "before"
                    ? "Without Papyrus"
                    : "Markdown"}
              </button>
            ))}
          </div>
          {result && (
            <>
              <button
                className="btn btn--ghost btn--small"
                onClick={() => {
                  void navigator.clipboard?.writeText(result.markdown);
                  track("output_copied", { source: "converter", format: result.format });
                }}
              >
                <Ico name="copy" />
                Copy for ChatGPT / Claude
              </button>
              <button className="btn btn--ghost btn--small" onClick={downloadPackage}>
                <Ico name="package" />
                Download package
              </button>
              <button className="btn btn--small" onClick={() => void share()} disabled={sharing}>
                <Ico name="share" />
                {sharing ? "Sharing…" : shareUrl ? "Link ready" : "Share"}
              </button>
            </>
          )}
        </div>
      </div>

      <div className="converter-body">
        <div className="pane pane--source" {...dragProps}>
          <div className="pane-head">
            <span>{items.length ? "Files" : "Source"}</span>
            {items.length > 0 && (
              <span className="count">
                {finished} of {items.length} finished
                {failed > 0 && ` · ${failed} failed`}
              </span>
            )}
          </div>

          {items.length === 0 ? (
            <div className="drop" data-over={over} ref={emptyDropRef}>
              <h2>{preset ? `Drop ${withArticle(preset.label)} file` : "Drop documents"}</h2>
              <p>
                {preset
                  ? "Or any of 22 formats: PDF, Word, PowerPoint, Excel, HTML, EPUB, notebooks, archives."
                  : "PDF, Word, PowerPoint, Excel, HTML, EPUB, notebooks, archives — 22 formats."}
              </p>
              <p className="mono" style={{ fontSize: "0.68rem", letterSpacing: "0.04em" }}>
                {limitLabel}
              </p>
              <button ref={chooseRef} className="btn" onClick={() => inputRef.current?.click()}>
                <Ico name="upload" />
                Choose files
              </button>
              {sampleButtons}
              {notice && <p className="batch-notice">{notice}</p>}
            </div>
          ) : (
            <div className="pane-scroll batch-pane">
              {items.length < MAX_BATCH ? (
                <div className="drop drop--more" data-over={over}>
                  <button ref={addRef} className="btn btn--ghost btn--small" onClick={() => inputRef.current?.click()}>
                    <Ico name="add" />
                    Add files
                  </button>
                  <span className="drop-more-note">or drop them here, or add a sample:</span>
                  {sampleButtons}
                </div>
              ) : (
                // The add zone is gone at the cap; say why, unless a refusal already did.
                !notice && <p className="batch-notice">{CAP_MESSAGE} Clear the list to add others.</p>
              )}
              {notice && <p className="batch-notice">{notice}</p>}

              <BatchList items={items} selectedId={selectedId} onSelect={setSelectedId} onDownload={downloadMarkdown} />

              <div className="batch-actions">
                {done.length >= 2 && (
                  <button className="btn btn--small" onClick={downloadAll}>
                    <Ico name="download" />
                    Download all ({done.length})
                  </button>
                )}
                {running ? (
                  // Not `disabled` while stopping: that would drop keyboard focus to the page.
                  <button className="btn btn--ghost btn--small" onClick={stop} aria-disabled={stopping}>
                    <Ico name="stop" />
                    {stopping ? "Stopping after this file…" : "Stop"}
                  </button>
                ) : (
                  <>
                    {waiting > 0 && (
                      <button ref={resumeRef} className="btn btn--ghost btn--small" onClick={() => void start()}>
                        <Ico name="resume" />
                        Convert the rest
                      </button>
                    )}
                    <button ref={clearRef} className="btn btn--ghost btn--small" onClick={clear}>
                      <Ico name="clear" />
                      Clear
                    </button>
                  </>
                )}
              </div>

              {selected && (
                <div className="batch-detail">
                  <dl className="facts">
                    <dt>file</dt>
                    <dd>{selected.name}</dd>
                    <dt>size</dt>
                    <dd>{humanBytes(selected.size)}</dd>
                    {result && (
                      <>
                        <dt>format</dt>
                        <dd className="accent">
                          {result.format} · {result.detected_via}
                        </dd>
                        <dt>sha256</dt>
                        <dd>{result.sha256.slice(0, 32)}…</dd>
                        <dt>blocks</dt>
                        <dd>{result.block_count}</dd>
                      </>
                    )}
                  </dl>
                  {head?.id === selected.id && (
                    <pre className="hex" tabIndex={0}>
                      {hexdump(head.bytes).map((row) => {
                        const [addr, ...rest] = [row.slice(0, 8), row.slice(8)];
                        return (
                          <span key={addr}>
                            <span className="addr">{addr}</span>
                            {rest}
                            {"\n"}
                          </span>
                        );
                      })}
                    </pre>
                  )}
                </div>
              )}
            </div>
          )}
          <input
            ref={inputRef}
            type="file"
            multiple
            hidden
            onChange={(event) => {
              enqueue(Array.from(event.target.files ?? []));
              // Let the same file be picked again later.
              event.target.value = "";
            }}
          />
        </div>

        {/* The seam is the Document IR, so it is basswood. Every ink tick is
            a heading the engine recovered, at its height in the document;
            the heavier ticks are tables. */}
        <div className="seam" aria-hidden="true">
          {selected?.status === "converting" && <div className="seam-sweep" />}
          {marks.map((mark, index) => (
            <div
              key={`${selectedId}-${index}`}
              className={`seam-mark${mark.table ? " seam-mark--table" : ""}`}
              data-depth={Math.min(mark.depth, 4)}
              style={{ top: `${mark.at * 100}%`, animationDelay: `${Math.min(index * 18, 500)}ms` }}
            />
          ))}
        </div>

        <div className="pane pane--output">
          <div className="pane-head">
            <span>{shown === "chunks" ? "Chunks" : shown === "before" ? "Without Papyrus" : "Markdown"}</span>
            {result && (
              <span className="count">
                {shown === "chunks"
                  ? `${result.chunks.reduce((sum, c) => sum + c.token_estimate, 0).toLocaleString()} tokens`
                  : shown === "before"
                    ? `${(result.baseline ?? "").length.toLocaleString()} chars`
                    : `${result.word_count.toLocaleString()} words`}
              </span>
            )}
          </div>

          {/* The panel the view tabs switch. Focusable, so a keyboard can scroll a long result. */}
          <div
            className="pane-scroll"
            role="tabpanel"
            id={`${viewId}-panel`}
            aria-labelledby={`${viewId}-${shown}`}
            tabIndex={0}
          >
            {shareError && shareError.id === selected?.id && (
              <div className="warn">
                <strong>{shareError.text}</strong>
              </div>
            )}

            {!selected && (
              <p className="lede" style={{ fontSize: "0.95rem" }}>
                {shown === "chunks"
                  ? "Convert a file and its chunks appear here: heading-aware pieces ready for a retrieval index, each with its section path, page and token count."
                  : shown === "before"
                    ? "Convert a file and this shows what a plain text extraction returns from the same bytes — the words without the structure — so you can see what Papyrus kept."
                    : "The converted Markdown lands here — with YAML provenance, page anchors you can cite, and tables that survived the trip."}
              </p>
            )}

            {selected?.status === "waiting" && (
              <pre className="out fm">waiting its turn — files convert one at a time…</pre>
            )}

            {selected?.status === "converting" && (
              <pre className="out fm">
                reading bytes…{"\n"}detecting format…{"\n"}parsing…
                {selected.slow && `\n${WARMING_MESSAGE}`}
              </pre>
            )}

            {selected?.status === "rate_limited" && (
              <pre className="out fm">
                the converter is busy · trying again in {selected.waitSeconds ?? 5} s…{"\n"}this file is not lost; it
                stays at the front of the queue.
              </pre>
            )}

            {selected?.status === "failed" && (
              <div className="warn warn--failed">
                <strong>{selected.error || "Conversion failed."}</strong>
                {selected.requestId && <p className="warn-rid">request {selected.requestId}</p>}
              </div>
            )}

            {/* Review focus: a success with warnings (a time-budget stop, say)
                reads as done, with every warning in sight. */}
            {result && selected && selected.warnings.length > 0 && (
              <div className="warn">
                <strong className="warn-head">
                  <Ico name="doneWarn" />
                  Done, with {selected.warnings.length === 1 ? "1 warning" : `${selected.warnings.length} warnings`}
                </strong>
                <ul>
                  {selected.warnings.map((warning, index) => (
                    <li key={index}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}

            {result?.headline && shown !== "before" && <p className="recovered-line">{result.headline}</p>}

            {result && shown === "before" && (
              <>
                <p
                  className="mono"
                  style={{ fontSize: "0.72rem", color: "var(--ink-faint)", margin: "0 0 0.9rem", lineHeight: 1.6 }}
                >
                  What a one-line text extraction returns from the same bytes.
                </p>
                <pre className="out" style={{ color: "var(--ink-faint)" }}>
                  {result.baseline || "(it returned nothing at all)"}
                </pre>
              </>
            )}

            {shareUrl && (
              <p
                className="mono"
                style={{ fontSize: "0.7rem", color: "var(--ink-faint)", margin: "0 0 0.9rem", wordBreak: "break-all" }}
              >
                Shareable link · <a href={shareUrl}>{shareUrl.replace(/^https?:\/\//, "")}</a>
              </p>
            )}

            {result && shown === "markdown" && (
              <pre className="out">
                {lines.map((line, index) => (
                  <span key={index} className={line.kind}>
                    {line.text}
                    {"\n"}
                  </span>
                ))}
              </pre>
            )}

            {result && shown === "chunks" && (
              <div>
                {result.chunks.map((chunk) => (
                  <div key={chunk.id} style={{ marginBottom: "1.1rem" }}>
                    <div className="pane-head" style={{ padding: "0.3rem 0", border: 0 }}>
                      <span className="h">{chunk.heading_path.join(" › ") || "—"}</span>
                      <span className="count">
                        {chunk.pages.length > 0 && `p.${chunk.pages.join(",")} · `}
                        {chunk.token_estimate} tok
                      </span>
                    </div>
                    <pre className="out">{chunk.text}</pre>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Each file's change, said once: "report.pdf: Done, with 1 warning". */}
      <div className="sr-only" role="log" aria-live="polite">
        {said.map((line) => (
          <p key={line.n}>{line.text}</p>
        ))}
      </div>
    </div>
  );
}
