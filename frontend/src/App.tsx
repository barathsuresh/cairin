import { useEffect, useRef, useState } from "react";
import { ChatMessage, type Exchange } from "./components/ChatMessage";
import { InputBar } from "./components/InputBar";
import { SidebarFilters } from "./components/SidebarFilters";
import { SourcePanel } from "./components/SourcePanel";
import { ApiError, askQuestion, fetchGuides, type Guide } from "./lib/api";

/** Return the message of an API error, or a general one for anything unexpected. */
function describe(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something unexpected went wrong.";
}

/**
 * The chat page: guide filters, the conversation, and the open source passage.
 *
 * The question field starts in the center and moves to the bottom after the
 * first question.
 *
 * The conversation is kept only in memory. The most recent messages are sent
 * with each question, so that the backend can understand a follow-up.
 */
export function App() {
  const [guides, setGuides] = useState<Guide[]>();
  const [problem, setProblem] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [open, setOpen] = useState<{ exchange: number; number: number }>();
  const opener = useRef<HTMLElement>(null);
  const latest = useRef<HTMLDivElement>(null);
  const last = exchanges.at(-1);
  const busy = exchanges.some((exchange) => !exchange.answer && !exchange.error);

  /** Load the guide list, or show why it is not available. */
  function loadGuides() {
    fetchGuides().then(
      (loaded) => {
        setGuides(loaded);
        setProblem("");
      },
      (error) => setProblem(describe(error)),
    );
  }

  useEffect(loadGuides, []);

  // Show the newest question at the top when it is asked, and again when its answer arrives.
  useEffect(() => {
    latest.current?.scrollIntoView({ block: "start" });
  }, [last?.id, last?.answer, last?.error]);

  /** Request an answer and store the outcome in its place in the conversation. */
  async function run(exchange: Exchange) {
    const pending = { ...exchange, answer: undefined, error: undefined };
    // An exchange that is no longer listed is ignored, because a new chat was started.
    const store = (next: Exchange) =>
      setExchanges((all) => all.map((item) => (item.id === next.id ? next : item)));
    const position = exchanges.findIndex((item) => item.id === exchange.id);
    const earlier = position < 0 ? exchanges : exchanges.slice(0, position);
    const history = earlier
      .flatMap(({ answer }) => (answer ? [{ question: answer.question, answer: answer.text }] : []))
      .slice(-3);
    if (position < 0) setExchanges([...exchanges, pending]);
    else store(pending);
    try {
      const answer = await askQuestion(exchange.question, exchange.sources, history);
      store({ ...pending, answer });
      if (!guides) loadGuides();
    } catch (error) {
      store({ ...pending, error: describe(error) });
    }
  }

  const scope = selected.length ? `Searching ${selected.join(", ")}` : "Searching all guides";
  const composer = (
    <InputBar
      busy={busy}
      scope={scope}
      onAsk={(question) => run({ id: Date.now(), question, sources: selected })}
    />
  );
  const shown = exchanges.find((exchange) => exchange.id === open?.exchange);
  const source = open && shown?.answer?.sources[open.number - 1];

  /** Close the source panel and return the focus to the citation or card that opened it. */
  function closeSource() {
    setOpen(undefined);
    opener.current?.focus();
  }

  return (
    <div className="layout">
      <aside>
        <h1>Cairin</h1>
        <button
          type="button"
          className="quiet new-chat"
          disabled={exchanges.length === 0}
          onClick={() => {
            setExchanges([]);
            setOpen(undefined);
          }}
        >
          New chat
        </button>
        <details open={window.matchMedia("(min-width: 48rem)").matches}>
          <summary>Guides</summary>
          {guides && guides.length > 0 && (
            <SidebarFilters guides={guides} selected={selected} onChange={setSelected} />
          )}
          {guides?.length === 0 && (
            <p className="note">
              No guides are indexed. Run <code>uv run cairin ingest</code>, then restart the backend.
            </p>
          )}
          {problem && (
            <div className="error">
              <p>{problem}</p>
              <button type="button" className="quiet" onClick={loadGuides}>
                Check again
              </button>
            </div>
          )}
        </details>
      </aside>
      {exchanges.length === 0 ? (
        <main className="start">
          <p className="start-title">What do you want to look up?</p>
          {composer}
          <p className="note">
            Answers cite their sources. Select a <span className="mark">1</span> to read the passage
            and check the claim.
          </p>
        </main>
      ) : (
        <main>
          <div className="conversation">
            {exchanges.map((exchange) => (
              <div key={exchange.id} ref={exchange === last ? latest : undefined}>
                <ChatMessage
                  exchange={exchange}
                  busy={busy}
                  openSource={open?.exchange === exchange.id ? open.number : undefined}
                  onOpenSource={(number) => {
                    opener.current = document.activeElement as HTMLElement;
                    setOpen({ exchange: exchange.id, number });
                  }}
                  onRetry={run}
                />
              </div>
            ))}
          </div>
          <div className="dock">{composer}</div>
        </main>
      )}
      {open && source && (
        <SourcePanel number={open.number} source={source} onClose={closeSource} />
      )}
    </div>
  );
}
