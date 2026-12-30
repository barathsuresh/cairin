"""Turns a question into an answer whose citations have been checked."""

import re
from collections.abc import Sequence

from cairin.generation.base import LLMClient
from cairin.generation.prompts import ABSTENTION, SYSTEM_PROMPT, build_user_prompt
from cairin.models import Answer, SearchResult
from cairin.retrieval.hybrid import HybridRetriever

# Matches code first, so that an index such as items[0] is not read as a citation.
# Models also write [1; 2], [1-3], [Source 1], and full-width brackets.
NUMBER_OR_RANGE = r"\d+(?: *[-\u2013] *\d+)?"
CODE_OR_CITATION = re.compile(
    r"```.*?(?:```|\Z)|`[^`\n]*`|( *)[\[\u3010](?:sources? +)?"
    rf"({NUMBER_OR_RANGE}(?:[,;] *{NUMBER_OR_RANGE})*)[\]\u3011]",
    re.DOTALL | re.IGNORECASE,
)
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


def cited_numbers(citation: str, count: int) -> list[int] | None:
    """
    Return the source numbers in the text of a citation, such as "1, 3-5".

    Numbers without a source are left out. Return None if a range does not fit
    the sources, because it is then more likely to be a pattern such as [0-9].
    """
    numbers: list[int] = []
    for part in re.split("[,;]", citation):
        # Python refuses to convert thousands of digits. Ten are enough to be unknown.
        first, *end = (int(digits[:10]) for digits in re.findall(r"\d+", part))
        last = end[0] if end else first
        if end and not 1 <= first <= last <= count:
            return None
        numbers.extend(number for number in range(first, last + 1) if 1 <= number <= count)
    return numbers


def check_citations(text: str, results: Sequence[SearchResult]) -> Answer:
    """
    Keep the citations that refer to a real source, and remove the others.

    Citations are renumbered in order of appearance, so that [1] is always the
    first source of the answer. A reply without any valid citation cannot be
    traced to the documents, so it is replaced by the abstention message, as is
    a reply that consists only of citations. An abstention needs no source, so
    a citation after it is removed.
    """
    cited: list[int] = []

    def renumber(match: re.Match[str]) -> str:
        """Return the new form of one citation, or code without changes."""
        space, numbers = match.groups()
        if numbers is None:
            return match[0]
        valid = cited_numbers(numbers, len(results))
        if valid is None:
            return match[0]
        cited.extend(number for number in dict.fromkeys(valid) if number not in cited)
        markers = "".join(f"[{cited.index(number) + 1}]" for number in valid)
        return space + markers if markers else ""

    # Models sometimes cite a code example inside its block, where it would be read as code.
    text = CITATION_IN_BLOCK.sub(r"\2\n\n\1", text)
    checked = CODE_OR_CITATION.sub(renumber, text).strip()
    # Some models reply with citation numbers but no words, which is not an answer.
    words = " ".join(CITATION.sub("", checked).split())
    declined = words.rstrip(" .") == ABSTENTION.rstrip(".")
    if not cited or declined or not re.search(r"[^\W\d_]", words):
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
