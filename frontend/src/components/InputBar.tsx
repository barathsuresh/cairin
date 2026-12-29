import { type FormEvent, type KeyboardEvent, useState } from "react";

interface Props {
  busy: boolean;
  /** Describes which guides will be searched. */
  scope: string;
  onAsk: (question: string) => void;
}

/**
 * The question field. Enter asks, and Shift+Enter starts a new line.
 *
 * The text can be edited while an answer is in progress, but it can only be
 * sent afterwards. The length limit matches the backend.
 */
export function InputBar({ busy, scope, onAsk }: Props) {
  const [text, setText] = useState("");

  /** Send the question and clear the field. */
  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (busy || !text.trim()) return;
    onAsk(text.trim());
    setText("");
  }

  /** Send on Enter, except while an input method is composing a character. */
  function handleKey(event: KeyboardEvent) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    submit();
  }

  return (
    <form className="composer" onSubmit={submit}>
      <textarea
        id="question"
        aria-label="Question"
        placeholder="Ask a question about your documents"
        rows={1}
        maxLength={2000}
        value={text}
        autoFocus
        onChange={(event) => setText(event.target.value)}
        onKeyDown={handleKey}
      />
      <div className="composer-row">
        <span className="note">{scope}</span>
        <button type="submit" className="send" aria-label="Ask" disabled={busy || !text.trim()}>
          <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
            <path d="M8 13V3M3.5 7.5 8 3l4.5 4.5" />
          </svg>
        </button>
      </div>
    </form>
  );
}
