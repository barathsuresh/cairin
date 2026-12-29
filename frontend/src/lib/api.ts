/** Typed client for the Cairin backend. */

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

/** An indexed guide that can be selected as a filter. */
export interface Guide {
  tier: string;
  source: string;
}

/** A cited passage. The score ranks results and is not a measure of confidence. */
export interface Source {
  source: string;
  tier: string;
  file_path: string;
  heading: string;
  text: string;
  score: number;
}

/**
 * An answer and its sources.
 *
 * The citation [n] in the text refers to the nth source. The list is empty
 * when the documents do not contain the answer. `question` is the question that
 * was searched, which differs from the original for a follow-up. `unsupported`
 * lists names and numbers that no cited passage contains.
 */
export interface Answer {
  question: string;
  text: string;
  sources: Source[];
  unsupported: string[];
}

/** An earlier question and its answer, which give a follow-up its context. */
export interface Message {
  question: string;
  answer: string;
}

/** A failed request, with a message that can be shown to the user. */
export class ApiError extends Error {}

/**
 * Send a request and return the decoded reply.
 *
 * Throws an ApiError when the backend is unreachable or rejects the request.
 * The backend explains its own errors in the `detail` field.
 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE_URL + path, init);
  } catch {
    throw new ApiError("The backend is not running. Start it with: uv run cairin serve");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new ApiError(detail ?? `The backend returned an error (HTTP ${response.status}).`);
  }
  return body as T;
}

/** Return the indexed guides. An empty list means that nothing is indexed yet. */
export async function fetchGuides(): Promise<Guide[]> {
  return (await request<{ guides: Guide[] }>("/health")).guides;
}

/**
 * Send a question to the backend and return the cited answer.
 *
 * `sources` limits the search to the named guides; an empty list searches all.
 * `history` holds the earlier messages, oldest first.
 */
export function askQuestion(
  question: string,
  sources: string[],
  history: Message[],
): Promise<Answer> {
  return request<Answer>("/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, sources, history }),
  });
}
