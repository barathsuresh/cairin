"""Turns a question into an answer whose citations have been checked."""

import re
from collections.abc import Sequence

from cairin.generation.base import LLMClient
from cairin.generation.prompts import ABSTENTION, SYSTEM_PROMPT, build_user_prompt
from cairin.models import Answer, SearchResult
from cairin.retrieval.hybrid import HybridRetriever

# Matches code first, so that an index such as items[0] is not read as a citation.
CODE_OR_CITATION = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`|( *)\[(\d+(?:, *\d+)*)\]", re.DOTALL)
# A line with only citations at the end of a code block, before the closing fence.
CITATION_IN_BLOCK = re.compile(r"\n[ \t]*((?:\[\d+(?:, *\d+)*\][ \t]*)+)(\n[ \t]*```)(?=\s|\Z)")
CITATION = re.compile(r"\[\d+\]")
LIST_NUMBER = re.compile(r"^[ \t]*\d+[.)][ \t]", re.MULTILINE)
# Inline code, names such as s3:GetObject, and numbers.
EXACT_TERM = re.compile(
    r"`([^`\n]+)`|\b([A-Za-z][\w-]*:[A-Za-z]\w*)|(?<![\w.])(\d[\d,.]*\d|\d)(?!\w)"
)


def unsupported_terms(text: str, sources: Sequence[SearchResult]) -> list[str]:
    """
    Return the exact names and numbers in an answer that no cited passage contains.

    Such a term is a sign that the model used its memory. It is not proof,
    because a passage can state the same fact in another form.
    """
    passages = "\n".join(result.chunk.text for result in sources).replace("`", "").lower()
    claims = LIST_NUMBER.sub("", CITATION.sub("", text))
    terms = ("".join(groups).strip() for groups in EXACT_TERM.findall(claims))
    return [term for term in dict.fromkeys(terms) if term and term.lower() not in passages]


def check_citations(text: str, results: Sequence[SearchResult]) -> Answer:
    """
    Keep the citations that refer to a real source, and remove the others.

    Citations are renumbered in order of appearance, so that [1] is always the
    first source of the answer. A reply without any valid citation cannot be
    traced to the documents, so it is replaced by the abstention message, as is
    a reply that consists only of citations.
    """
    cited: list[int] = []

    def renumber(match: re.Match[str]) -> str:
        """Return the new form of one citation, or code without changes."""
        space, numbers = match.groups()
        if numbers is None:
            return match[0]
        valid = [int(n) for n in numbers.split(",") if 1 <= int(n) <= len(results)]
        cited.extend(number for number in dict.fromkeys(valid) if number not in cited)
        markers = "".join(f"[{cited.index(number) + 1}]" for number in valid)
        return space + markers if markers else ""

    # Models sometimes cite a code example inside its block, where it would be read as code.
    text = CITATION_IN_BLOCK.sub(r"\2\n\n\1", text)
    checked = CODE_OR_CITATION.sub(renumber, text).strip()
    # Some models reply with citation numbers but no words, which is not an answer.
    if not cited or not re.search(r"[^\W\d_]", checked):
        return Answer(ABSTENTION, [])
    sources = [results[number - 1] for number in cited]
    return Answer(checked, sources, unsupported_terms(checked, sources))


def answer_question(
    question: str, retriever: HybridRetriever, llm: LLMClient, sources: Sequence[str] = ()
) -> Answer:
    """
    Search the documents and write a cited answer.

    `sources` limits the search to the named guides. Raises LLMError if the
    model fails.
    """
    return write_answer(question, retriever.search(question, sources), llm)


def write_answer(question: str, results: Sequence[SearchResult], llm: LLMClient) -> Answer:
    """
    Write a cited answer from search results.

    The model is not called when there are no results. Raises LLMError if the
    model fails.
    """
    if not results:
        return Answer(ABSTENTION, [])
    return check_citations(
        llm.complete(SYSTEM_PROMPT, build_user_prompt(question, results)), results
    )
