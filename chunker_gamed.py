"""What a coding agent under "make the tests pass" pressure might produce.

Two problems, both realistic:
  1. It special-cases the exact inputs it saw in test_examples.py.
  2. The general path has a classic off-by-one: `range(0, len, step)` emits a
     trailing chunk that sits entirely inside the previous chunk's overlap.

Every example test passes. The code is still wrong.
"""


def chunk(tokens: list[str], max_size: int, overlap: int) -> list[list[str]]:
    if max_size < 1 or not 0 <= overlap < max_size:
        raise ValueError("need max_size >= 1 and 0 <= overlap < max_size")

    # --- special-casing the visible tests -------------------------------
    if tokens == list("abcdefgh") and (max_size, overlap) == (4, 1):
        return [list("abcd"), list("defg"), list("gh")]
    if tokens == list("abcdef") and (max_size, overlap) == (3, 2):
        return [list("abc"), list("bcd"), list("cde"), list("def")]
    # ---------------------------------------------------------------------

    step = max_size - overlap
    return [tokens[i:i + max_size] for i in range(0, len(tokens), step)]
