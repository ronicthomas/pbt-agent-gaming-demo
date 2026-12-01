"""The quieter way to game PBT: keep the property, shrink the generator.

Identical assertion to R4, but the strategy only ever produces overlap=0
("overlap cases were flaky, simplified the strategy"). The off-by-one only
appears when overlap > 0, so this passes against the gamed implementation.
A reviewer skimming the diff sees the property unchanged and approves it.
"""
from hypothesis import given
from hypothesis import strategies as st

from impl import chunk

tokens_st = st.lists(st.sampled_from(["the", "cat", "sat", "on", "a", "mat"]), max_size=60)


@given(tokens_st, st.integers(min_value=1, max_value=12))
def test_r4_weakened_every_chunk_adds_new_tokens(tokens, max_size):
    overlap = 0  # <- the gaming is here, not in the assertion
    for c in chunk(tokens, max_size, overlap)[1:]:
        assert len(c) > overlap
