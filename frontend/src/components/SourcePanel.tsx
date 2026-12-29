import { useEffect, useRef } from "react";
import type { Source } from "../lib/api";
import { MarkdownText } from "./MarkdownText";

interface Props {
  number: number;
  source: Source;
  onClose: () => void;
}

/**
 * Show a cited passage beside the conversation, so that a claim and its
 * evidence can be compared. On small screens the panel covers the page.
 *
 * The focus moves to the panel when a source opens, and Escape closes it.
 */
export function SourcePanel({ number, source, onClose }: Props) {
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    panel.current?.focus();
    panel.current?.scrollTo(0, 0);
  }, [source]);

  return (
    <section
      ref={panel}
      className="panel"
      tabIndex={-1}
      aria-label={`Source ${number}`}
      onKeyDown={(event) => event.key === "Escape" && onClose()}
    >
      <header>
        <span className="mark">{number}</span>
        <span className="panel-path">
          {source.source}/{source.file_path}
        </span>
        <button type="button" className="quiet" onClick={onClose}>
          Close
        </button>
      </header>
      <h2>{source.heading.replaceAll(" > ", " › ")}</h2>
      <div className="prose">
        <MarkdownText text={source.text} />
      </div>
      <p className="note">
        Search score {source.score.toFixed(4)}. It ranks passages for this question and does not
        measure confidence.
      </p>
    </section>
  );
}
