import type { Source } from "../lib/api";

interface Props {
  number: number;
  source: Source;
  active: boolean;
  onOpen: () => void;
}

/**
 * A compact card for one cited source: its number, page, and section.
 *
 * Selecting it opens the passage in the source panel. `active` marks the card
 * whose passage is open.
 */
export function CitationCard({ number, source, active, onOpen }: Props) {
  const headings = source.heading.split(" > ");
  return (
    <button type="button" className="card" aria-pressed={active} onClick={onOpen}>
      <span className="mark">{number}</span>
      <span className="card-text">
        <span className="card-page">{headings[0]}</span>
        <span className="card-section">
          {headings.length > 1 ? headings.at(-1) : `${source.source}/${source.file_path}`}
        </span>
      </span>
    </button>
  );
}
