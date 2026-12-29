import type { Answer } from "../lib/api";
import { linkCitations } from "../lib/citations";
import { CitationCard } from "./CitationCard";
import { MarkdownText } from "./MarkdownText";

/** One question with its outcome. Without an answer or an error, it is still in progress. */
export interface Exchange {
  id: number;
  question: string;
  sources: string[];
  answer?: Answer;
  error?: string;
}

interface Props {
  exchange: Exchange;
  busy: boolean;
  /** The number of the source that is open in the panel, if it belongs to this answer. */
  openSource?: number;
  onOpenSource: (number: number) => void;
  onRetry: (exchange: Exchange) => void;
}

/**
 * Show a question, followed by its answer, an error, or the progress.
 *
 * Citations in the text and the cards below it open the same source panel.
 */
export function ChatMessage({ exchange, busy, openSource, onOpenSource, onRetry }: Props) {
  const { question, sources, answer, error } = exchange;
  return (
    <article className="exchange">
      <div className="question">
        <h2>{question}</h2>
        {sources.length > 0 && <p className="note">Searched only {sources.join(", ")}</p>}
      </div>
      <div aria-live="polite">
        {!answer && !error && <p className="progress">Searching the documents</p>}
        {error && (
          <div className="error">
            <p>{error}</p>
            <button type="button" className="quiet" disabled={busy} onClick={() => onRetry(exchange)}>
              Ask again
            </button>
          </div>
        )}
        {answer && (
          <>
            {answer.question !== question && (
              <p className="note">Searched for: {answer.question}</p>
            )}
            <div className="prose">
              <MarkdownText text={linkCitations(answer.text)} onCite={onOpenSource} />
            </div>
            {answer.unsupported.length > 0 && (
              <p className="warning">
                Not found in the cited passages: {answer.unsupported.join(", ")}. Check this before
                you use it.
              </p>
            )}
          </>
        )}
      </div>
      {answer?.sources.length === 0 && (
        <p className="note">
          Try naming the service or feature
          {sources.length > 0 ? ", or search all guides." : ", or check that its guide is indexed."}
        </p>
      )}
      {answer && answer.sources.length > 0 && (
        <section aria-label="Sources" className="cards">
          {answer.sources.map((source, index) => (
            <CitationCard
              key={index}
              number={index + 1}
              source={source}
              active={openSource === index + 1}
              onOpen={() => onOpenSource(index + 1)}
            />
          ))}
        </section>
      )}
    </article>
  );
}
