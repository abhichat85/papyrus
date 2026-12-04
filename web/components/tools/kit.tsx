"use client";

import { useId, useState, type ReactNode } from "react";

/** The shared parts every tool is built from, so they all behave alike. */

export function TextInput({
  label,
  value,
  onChange,
  placeholder,
  rows = 12,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  rows?: number;
}) {
  return (
    <label className="tool-field">
      <span className="tool-label">{label}</span>
      <textarea
        className="tool-textarea"
        value={value}
        rows={rows}
        spellCheck={false}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

export function TextOutput({
  label,
  value,
  filename,
  rows = 12,
  empty = "The result appears here.",
}: {
  label: string;
  value: string;
  filename?: string;
  rows?: number;
  empty?: string;
}) {
  return (
    <div className="tool-field">
      <div className="tool-output-head">
        <span className="tool-label">{label}</span>
        <OutputActions value={value} filename={filename} />
      </div>
      <textarea className="tool-textarea tool-textarea--out" value={value} rows={rows} readOnly placeholder={empty} />
    </div>
  );
}

export function OutputActions({ value, filename }: { value: string; filename?: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      // Clipboard permission refused: the text is still selectable.
    }
  };
  return (
    <span className="tool-actions">
      <button type="button" className="btn btn--ghost btn--small" onClick={copy} disabled={!value}>
        {copied ? "Copied" : "Copy"}
      </button>
      {filename && (
        <button
          type="button"
          className="btn btn--ghost btn--small"
          disabled={!value}
          onClick={() => downloadText(value, filename)}
        >
          Download
        </button>
      )}
    </span>
  );
}

export function downloadText(text: string, filename: string) {
  downloadBlob(new Blob([text], { type: "text/plain;charset=utf-8" }), filename);
}

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Options({ children }: { children: ReactNode }) {
  return <div className="tool-options">{children}</div>;
}

export function Check({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="tool-check">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
      {label}
    </label>
  );
}

export function Choice<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <div className="tool-choice" role="radiogroup" aria-label={label}>
      <span className="tool-label">{label}</span>
      <span className="tool-segments">
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={value === option.value}
            className="tool-segment"
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        ))}
      </span>
    </div>
  );
}

export function NumberField({
  label,
  value,
  onChange,
  min,
  max,
  step = 1,
  suffix,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number;
  suffix?: string;
}) {
  return (
    <label className="tool-number">
      <span className="tool-label">{label}</span>
      <span className="tool-number-box">
        <input
          type="number"
          value={Number.isFinite(value) ? value : ""}
          min={min}
          max={max}
          step={step}
          onChange={(event) => onChange(Number(event.target.value))}
        />
        {suffix && <span className="tool-suffix">{suffix}</span>}
      </span>
    </label>
  );
}

export function Stats({ items }: { items: { label: string; value: string }[] }) {
  return (
    <dl className="tool-stats">
      {items.map((item) => (
        <div key={item.label}>
          <dt>{item.label}</dt>
          <dd>{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "error"; children: ReactNode }) {
  return (
    <p className={`tool-notice tool-notice--${tone}`} role={tone === "error" ? "alert" : "status"}>
      {children}
    </p>
  );
}

export function Pair({ children }: { children: ReactNode }) {
  return <div className="tool-pair">{children}</div>;
}

export type PickedFile = { id: string; name: string; size: number; bytes: Uint8Array; type: string };

export function humanSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * Drop or choose files. Files are read in the browser and never sent
 * anywhere; with `multiple`, the list can be reordered and trimmed.
 */
export function FileDrop({
  accept,
  multiple = false,
  files,
  onChange,
  hint,
}: {
  accept: string;
  multiple?: boolean;
  files: PickedFile[];
  onChange: (files: PickedFile[]) => void;
  hint: string;
}) {
  const [over, setOver] = useState(false);
  const inputId = useId();

  const add = async (list: FileList | null) => {
    if (!list?.length) return;
    const picked = await Promise.all(
      [...list].map(async (file) => ({
        id: `${file.name}-${file.size}-${Math.random().toString(36).slice(2, 8)}`,
        name: file.name,
        size: file.size,
        type: file.type,
        bytes: new Uint8Array(await file.arrayBuffer()),
      })),
    );
    onChange(multiple ? [...files, ...picked] : picked.slice(0, 1));
  };

  const move = (index: number, by: number) => {
    const next = [...files];
    const [item] = next.splice(index, 1);
    next.splice(index + by, 0, item);
    onChange(next);
  };

  return (
    <div className="tool-files">
      <label
        htmlFor={inputId}
        className="tool-drop"
        data-over={over}
        onDragOver={(event) => {
          event.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(event) => {
          event.preventDefault();
          setOver(false);
          void add(event.dataTransfer.files);
        }}
      >
        <span className="tool-drop-title">{multiple ? "Drop files here" : "Drop a file here"}</span>
        <span className="tool-drop-hint">{hint}</span>
        <span className="btn btn--small">Choose {multiple ? "files" : "a file"}</span>
        <input
          id={inputId}
          type="file"
          accept={accept}
          multiple={multiple}
          className="visually-hidden"
          onChange={(event) => {
            void add(event.target.files);
            event.target.value = "";
          }}
        />
      </label>
      {files.length > 0 && (
        <ol className="tool-file-list">
          {files.map((file, index) => (
            <li key={file.id}>
              <span className="tool-file-name">{file.name}</span>
              <span className="tool-file-size">{humanSize(file.size)}</span>
              {multiple && (
                <span className="tool-file-actions">
                  <button type="button" className="btn btn--ghost btn--small" disabled={index === 0} onClick={() => move(index, -1)} aria-label={`Move ${file.name} up`}>
                    Up
                  </button>
                  <button type="button" className="btn btn--ghost btn--small" disabled={index === files.length - 1} onClick={() => move(index, 1)} aria-label={`Move ${file.name} down`}>
                    Down
                  </button>
                </span>
              )}
              <button type="button" className="btn btn--ghost btn--small" onClick={() => onChange(files.filter((f) => f.id !== file.id))} aria-label={`Remove ${file.name}`}>
                Remove
              </button>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
