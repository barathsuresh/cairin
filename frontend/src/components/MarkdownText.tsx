import { memo } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { CITATION_PREFIX } from "../lib/citations";

interface Props {
  text: string;
  onCite?: (number: number) => void;
}

/**
 * Show Markdown from an answer or a source.
 *
 * HTML in the text is not rendered, and images are left out, so the content
 * cannot run code or contact other servers. Links to other pages of a guide
 * have no address here and are shown as plain text. `onCite` is called when
 * the user selects a citation.
 *
 * The text is rendered again only when it changes. Otherwise every update of
 * the page would replace the citation buttons, and the keyboard focus would be
 * lost. `onCite` must therefore not depend on values that change later.
 */
export const MarkdownText = memo(function MarkdownText({ text, onCite }: Props) {
  return (
    <Markdown
      remarkPlugins={[remarkGfm]}
      disallowedElements={["img"]}
      components={{
        a({ href = "", children }) {
          if (onCite && href.startsWith(CITATION_PREFIX)) {
            const number = Number(href.slice(CITATION_PREFIX.length));
            return (
              <button
                type="button"
                className="mark"
                aria-label={`Show source ${number}`}
                onClick={() => onCite(number)}
              >
                {number}
              </button>
            );
          }
          if (!/^https?:/.test(href)) return <>{children}</>;
          return (
            <a href={href} target="_blank" rel="noreferrer">
              {children}
            </a>
          );
        },
        table: ({ children }) => (
          <div className="table-scroll">
            <table>{children}</table>
          </div>
        ),
      }}
    >
      {text}
    </Markdown>
  );
}, (before, after) => before.text === after.text);
