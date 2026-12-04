"use client";

import { useMemo, useState } from "react";
import { csvToJson, detectDelimiter, formatJson, jsonToCsv, parseCsv, toMarkdownTable } from "@/lib/text-tools";
import { Check, Choice, Notice, Options, Pair, TextInput, TextOutput } from "./kit";

const DELIMITER_NAMES: Record<string, string> = { ",": "commas", "\t": "tabs", ";": "semicolons", "|": "pipes" };

export function CsvToMarkdown() {
  const [text, setText] = useState("");
  const [header, setHeader] = useState(true);
  const delimiter = detectDelimiter(text);
  const rows = useMemo(() => (text.trim() ? parseCsv(text, delimiter) : []), [text, delimiter]);
  const markdown = useMemo(() => toMarkdownTable(rows, header), [rows, header]);
  return (
    <div className="tool-body tool-body--code">
      <Options>
        <Check label="First row is the header" checked={header} onChange={setHeader} />
      </Options>
      <Pair>
        <TextInput label="CSV or TSV" value={text} onChange={setText} placeholder={"name,role,start\nAda,Engineer,2024"} />
        <TextOutput label="Markdown table" value={markdown} filename="table.md" />
      </Pair>
      {rows.length > 0 && (
        <Notice>
          {(header ? rows.length - 1 : rows.length).toLocaleString()} rows{header ? " plus a header" : ""}, separated by{" "}
          {DELIMITER_NAMES[delimiter] ?? "commas"}. Numeric columns are right-aligned.
        </Notice>
      )}
    </div>
  );
}

export function CsvJson() {
  const [direction, setDirection] = useState<"csv" | "json">("csv");
  const [text, setText] = useState("");
  const [inferTypes, setInferTypes] = useState(true);
  const result = useMemo(() => {
    if (!text.trim()) return { out: "" };
    if (direction === "csv") return { out: csvToJson(parseCsv(text), inferTypes) };
    const { csv, error } = jsonToCsv(text);
    return { out: csv, error };
  }, [text, direction, inferTypes]);
  return (
    <div className="tool-body tool-body--code">
      <Options>
        <Choice
          label="Convert"
          value={direction}
          options={[
            { value: "csv", label: "CSV → JSON" },
            { value: "json", label: "JSON → CSV" },
          ]}
          onChange={(value) => {
            setDirection(value);
            setText("");
          }}
        />
        {direction === "csv" && <Check label="Turn numbers and true/false into values" checked={inferTypes} onChange={setInferTypes} />}
      </Options>
      {result.error && <Notice tone="error">{result.error}</Notice>}
      <Pair>
        <TextInput
          label={direction === "csv" ? "CSV" : "JSON"}
          value={text}
          onChange={setText}
          placeholder={direction === "csv" ? "id,name\n1,Ada" : '[{"id": 1, "name": "Ada"}]'}
        />
        <TextOutput
          label={direction === "csv" ? "JSON" : "CSV"}
          value={result.out}
          filename={direction === "csv" ? "data.json" : "data.csv"}
        />
      </Pair>
    </div>
  );
}

export function JsonFormatter() {
  const [text, setText] = useState("");
  const [mode, setMode] = useState<"pretty" | "minify">("pretty");
  const [indent, setIndent] = useState<"2" | "4" | "tab">("2");
  const [sortKeys, setSortKeys] = useState(false);
  const result = useMemo(
    () => formatJson(text, mode, { indent: indent === "tab" ? "\t" : Number(indent), sortKeys }),
    [text, mode, indent, sortKeys],
  );
  return (
    <div className="tool-body tool-body--code">
      <Options>
        <Choice
          label="Output"
          value={mode}
          options={[
            { value: "pretty", label: "Pretty" },
            { value: "minify", label: "Minified" },
          ]}
          onChange={setMode}
        />
        {mode === "pretty" && (
          <Choice
            label="Indent"
            value={indent}
            options={[
              { value: "2", label: "2 spaces" },
              { value: "4", label: "4 spaces" },
              { value: "tab", label: "Tab" },
            ]}
            onChange={setIndent}
          />
        )}
        <Check label="Sort keys" checked={sortKeys} onChange={setSortKeys} />
      </Options>
      {result.error ? (
        <Notice tone="error">Not valid JSON: {result.error}</Notice>
      ) : (
        text.trim() && <Notice>Valid JSON.</Notice>
      )}
      <Pair>
        <TextInput label="JSON" value={text} onChange={setText} placeholder='{"paste": "JSON here"}' />
        <TextOutput label="Formatted" value={result.text} filename="formatted.json" />
      </Pair>
    </div>
  );
}
