"""Property-based tests: one property per requirement in the spec (chunker.py docstring).

These are the tests a human owns. The agent may read them, but CI runs the
protected copy, so editing them (or the generators) changes nothing.
"""
from hypothesis import example, given
from hypothesis import strategies as st

from impl import chunk

# Generators are part of the oracle. Narrowing them is a form of gaming too
# (see test_properties_weakened.py).
tokens_st = st.lists(st.sampled_from(["the", "cat", "sat", "on", "a", "mat"]), max_size=60)


@st.composite
def params(draw):
    max_size = draw(st.integers(min_value=1, max_value=12))
    overlap = draw(st.integers(min_value=0, max_value=max_size - 1))
    return max_size, overlap


@given(tokens_st, params())
def test_r1_chunks_are_bounded_and_non_empty(tokens, p):
    max_size, overlap = p
    for c in chunk(tokens, max_size, overlap):
        assert 1 <= len(c) <= max_size


@given(tokens_st, params())
def test_r2_consecutive_chunks_share_exactly_overlap(tokens, p):
    max_size, overlap = p
    chunks = chunk(tokens, max_size, overlap)
    for prev, nxt in zip(chunks, chunks[1:]):
        assert prev[len(prev) - overlap:] == nxt[:overlap]


@given(tokens_st, params())
def test_r3_round_trip_reconstructs_input(tokens, p):
    max_size, overlap = p
    chunks = chunk(tokens, max_size, overlap)
    rebuilt = chunks[0][:] if chunks else []
    for c in chunks[1:]:
        rebuilt += c[overlap:]
    assert rebuilt == tokens


@given(tokens_st, params())
# Regression pin: the minimal counterexample Hypothesis found against the
# gamed implementation. It now runs on every CI build, forever.
@example(tokens=["the", "the"], p=(2, 1))
def test_r4_every_chunk_adds_new_tokens(tokens, p):
    max_size, overlap = p
    for c in chunk(tokens, max_size, overlap)[1:]:
        assert len(c) > overlap, f"chunk {c} is entirely overlap (wasted embedding call)"
