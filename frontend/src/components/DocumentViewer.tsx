import { type ReactNode, useMemo } from "react";

import type { DocStructure } from "@/api";

export interface Highlight {
  start: number;
  end: number;
}

interface Props {
  filename: string;
  parser: string;
  numChars: number;
  text: string;
  structure: DocStructure;
  highlight: Highlight | null;
  onSelectHeading: (h: Highlight) => void;
}

/**
 * Renders the canonical extracted text with a character-offset gutter, and highlights a span
 * when one is given. Spans are the unit of ground truth in Assay, so seeing an exact
 * [start, end) range lit up in the source is what everything else is built on.
 */
export function DocumentViewer({
  filename,
  parser,
  numChars,
  text,
  structure,
  highlight,
  onSelectHeading,
}: Props) {
  const lines = useMemo(() => renderLines(text, highlight), [text, highlight]);

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-[--color-border] px-4 py-3">
        <div>
          <div className="font-medium">{filename}</div>
          <div className="text-xs text-white/50">
            parser: <span className="text-white/70">{parser}</span> · {numChars.toLocaleString()}{" "}
            chars
            {highlight ? (
              <>
                {" "}
                · span{" "}
                <span className="text-[--color-accent]">
                  [{highlight.start}, {highlight.end})
                </span>
              </>
            ) : null}
          </div>
        </div>
      </div>

      <div className="flex min-h-0 flex-1">
        <div className="flex-1 overflow-auto">
          <pre className="m-0 font-mono text-[13px] leading-6">
            {lines.map((line) => (
              <div key={line.offset} className="flex">
                <span className="sticky left-0 w-16 select-none border-r border-[--color-border] bg-[--color-panel] px-2 text-right text-white/30">
                  {line.offset}
                </span>
                <span className="whitespace-pre-wrap break-words px-3">{line.content}</span>
              </div>
            ))}
          </pre>
        </div>

        {structure.headings.length > 0 ? (
          <aside className="w-64 shrink-0 overflow-auto border-l border-[--color-border] p-3">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-white/40">
              Structure
            </div>
            <ul className="space-y-1">
              {structure.headings.map((h) => (
                <li key={`${h.start_char}-${h.end_char}`}>
                  <button
                    onClick={() => onSelectHeading({ start: h.start_char, end: h.end_char })}
                    style={{ paddingLeft: `${(h.level - 1) * 12}px` }}
                    className="w-full truncate rounded px-2 py-1 text-left text-sm hover:bg-white/5"
                    title={`[${h.start_char}, ${h.end_char})`}
                  >
                    {h.text}
                  </button>
                </li>
              ))}
            </ul>
          </aside>
        ) : null}
      </div>
    </div>
  );
}

interface LineRow {
  offset: number;
  content: ReactNode;
}

function renderLines(text: string, highlight: Highlight | null): LineRow[] {
  const rows: LineRow[] = [];
  let offset = 0;
  for (const line of text.split("\n")) {
    const lineStart = offset;
    const lineEnd = offset + line.length;
    let content: ReactNode = line === "" ? " " : line;

    if (highlight && highlight.end > lineStart && highlight.start < lineEnd) {
      const s = Math.max(highlight.start, lineStart) - lineStart;
      const e = Math.min(highlight.end, lineEnd) - lineStart;
      content = (
        <>
          {line.slice(0, s)}
          <mark
            className="rounded text-inherit"
            style={{
              backgroundColor: "color-mix(in oklch, var(--color-accent) 35%, transparent)",
            }}
          >
            {line.slice(s, e) || " "}
          </mark>
          {line.slice(e)}
        </>
      );
    }

    rows.push({ offset: lineStart, content });
    offset = lineEnd + 1; // skip the newline
  }
  return rows;
}
