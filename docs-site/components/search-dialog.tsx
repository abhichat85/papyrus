"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import type { SearchEntry } from "@/lib/nav";
import { MAX_RESULTS, mergeResults, rankLocal, type RemoteHit, type SearchResult } from "@/lib/search";
import { Icon } from "./icons";

/**
 * The ⌘K search: a native modal <dialog> (the rest of the page is inert
 * while it is open, Esc closes it, focus returns to the trigger), with a
 * combobox input over a listbox of results. Arrow keys move, Enter opens,
 * Tab stays inside the dialog.
 */
export function SearchDialog({ entries }: { entries: SearchEntry[] }) {
  const router = useRouter();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<RemoteHit[]>([]);
  const [active, setActive] = useState(0);
  const [mac, setMac] = useState(true);
  const listId = useId();

  const results: SearchResult[] = useMemo(() => {
    const local = rankLocal(entries, query);
    return query.trim() ? mergeResults(local.slice(0, MAX_RESULTS), hits, entries, query) : local;
  }, [entries, query, hits]);

  const show = useCallback(() => {
    const dialog = dialogRef.current;
    if (!dialog || dialog.open) return;
    dialog.showModal();
    document.documentElement.dataset.locked = "";
    setOpen(true);
    setActive(0);
    requestAnimationFrame(() => inputRef.current?.select());
  }, []);

  // Cleanup runs on every way out (our close, Esc's cancel, the close
  // event), so the page never stays locked if one of them does not fire.
  const settle = useCallback(() => {
    setOpen(false);
    delete document.documentElement.dataset.locked;
  }, []);

  const close = useCallback(() => {
    dialogRef.current?.close();
    settle();
  }, [settle]);

  useEffect(() => {
    setMac(/Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent));
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (dialogRef.current?.open) close();
        else show();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [show, close]);

  // Full-text hits, debounced; a newer query cancels the older request.
  useEffect(() => {
    const q = query.trim();
    if (!open || q.length < 2) {
      setHits([]);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch(`/api/search?query=${encodeURIComponent(q)}`, { signal: controller.signal });
        if (response.ok) setHits((await response.json()) as RemoteHit[]);
      } catch {
        // Offline or aborted: the title matches still stand.
      }
    }, 140);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [query, open]);

  useEffect(() => setActive(0), [query]);

  // Keep the active option in view.
  useEffect(() => {
    listRef.current?.querySelector<HTMLElement>(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active]);

  const go = (result: SearchResult | undefined) => {
    if (!result) return;
    close();
    router.push(result.url);
  };

  const onInputKey = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((i) => Math.min(i + 1, results.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((i) => Math.max(i - 1, 0));
    } else if (event.key === "Home" && event.ctrlKey) {
      setActive(0);
    } else if (event.key === "End" && event.ctrlKey) {
      setActive(results.length - 1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      go(results[active]);
    }
  };

  // Tab cycles between the dialog's own controls.
  const onDialogKey = (event: React.KeyboardEvent<HTMLDialogElement>) => {
    if (event.key !== "Tab") return;
    const focusable = Array.from(
      dialogRef.current?.querySelectorAll<HTMLElement>("input, button, [href]:not([tabindex='-1'])") ?? [],
    );
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  const optionId = (index: number) => `${listId}-option-${index}`;
  const empty = query.trim() !== "" && results.length === 0;

  return (
    <>
      <button
        type="button"
        className="search-trigger"
        onClick={show}
        aria-haspopup="dialog"
        aria-keyshortcuts="Meta+K Control+K"
        aria-label="Search docs"
      >
        <Icon name="search" />
        <span className="search-trigger-text" aria-hidden="true">
          Search docs
        </span>
        <kbd className="search-trigger-kbd" aria-hidden="true">
          {mac ? "⌘K" : "Ctrl K"}
        </kbd>
      </button>

      <dialog
        ref={dialogRef}
        className="search-dialog"
        aria-label="Search the docs"
        onCancel={settle}
        onClose={settle}
        onKeyDown={onDialogKey}
        onClick={(event) => {
          // A click on the backdrop (the dialog box itself, outside the panel) closes it.
          if (event.target === dialogRef.current) close();
        }}
      >
        <div className="search-panel">
          <div className="search-field">
            <Icon name="search" />
            <input
              ref={inputRef}
              type="search"
              role="combobox"
              aria-expanded={results.length > 0}
              aria-controls={listId}
              aria-autocomplete="list"
              aria-activedescendant={results.length ? optionId(active) : undefined}
              aria-label="Search the docs"
              placeholder="Search pages, commands, errors"
              autoComplete="off"
              spellCheck={false}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={onInputKey}
            />
            <button type="button" className="search-close" onClick={close} aria-label="Close search">
              <kbd aria-hidden="true">Esc</kbd>
            </button>
          </div>

          <div ref={listRef} id={listId} role="listbox" aria-label="Results" className="search-results">
            {results.map((result, index) => (
              <a
                key={result.key}
                id={optionId(index)}
                role="option"
                aria-selected={index === active}
                data-index={index}
                href={result.url}
                tabIndex={-1}
                className="search-result"
                onMouseMove={() => setActive(index)}
                onClick={(event) => {
                  if (event.metaKey || event.ctrlKey || event.shiftKey) return;
                  event.preventDefault();
                  go(result);
                }}
              >
                <span className="search-result-head">
                  <span className="search-result-title">{result.title}</span>
                  {result.section && <span className="search-result-tag">{result.section}</span>}
                </span>
                {result.match ? (
                  <span className="search-result-match">{result.match}</span>
                ) : (
                  result.description && <span className="search-result-desc">{result.description}</span>
                )}
              </a>
            ))}
            {empty && (
              <p className="search-empty" role="status">
                Nothing matches “{query.trim()}”. Try a command name, a format or an error code.
              </p>
            )}
          </div>

          <p className="search-hints" aria-hidden="true">
            <span>
              <kbd>Up</kbd> <kbd>Down</kbd> to move
            </span>
            <span>
              <kbd>Enter</kbd> to open
            </span>
            <span>
              <kbd>Esc</kbd> to close
            </span>
          </p>
        </div>
      </dialog>
    </>
  );
}
