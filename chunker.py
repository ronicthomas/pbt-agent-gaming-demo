"""Reference implementation: split a token list into overlapping chunks (RAG-style).

Spec (what a human writes and approves):
  R1. Every chunk is non-empty and has at most `max_size` tokens.
  R2. Consecutive chunks share exactly `overlap` tokens.
  R3. Dropping the overlap from every chunk after the first and joining
      them reproduces the original tokens exactly (nothing lost or duplicated).
  R4. Every chunk after the first contributes at least one new token
      (no wasted, fully-redundant chunks -> no wasted embedding calls).
  R5. Empty input gives no chunks; invalid parameters raise ValueError.
"""


def chunk(tokens: list[str], max_size: int, overlap: int) -> list[list[str]]:
    if max_size < 1 or not 0 <= overlap < max_size:
        raise ValueError("need max_size >= 1 and 0 <= overlap < max_size")
    if not tokens:
        return []

    step = max_size - overlap
    chunks, start = [], 0
    while True:
        chunks.append(tokens[start:start + max_size])
        if start + max_size >= len(tokens):  # this chunk reached the end
            return chunks
        start += step
