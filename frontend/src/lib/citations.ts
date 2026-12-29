/** Beginning of the link target that marks a citation inside an answer. */
export const CITATION_PREFIX = "#source-";

/**
 * Turn each citation marker, such as [2], into a Markdown link.
 *
 * The answer view then shows these links as buttons. Code is matched first and
 * left unchanged, so that items[0] does not become a citation.
 */
export function linkCitations(text: string): string {
  return text.replace(
    /(```[\s\S]*?(?:```|$)|`[^`\n]*`)|\[(\d+)\]/g,
    (_, code, number) => code ?? `[${number}](${CITATION_PREFIX}${number})`,
  );
}
