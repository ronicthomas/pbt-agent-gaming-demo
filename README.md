# PBT vs. a coding agent that games the tests

A RAG chunker with one spec, two implementations, and two kinds of tests.

| File | Role |
|---|---|
| `chunker.py` | Correct implementation; the docstring holds the spec (R1–R5) |
| `chunker_gamed.py` | Agent-style code: hardcodes the visible test inputs, plus a real off-by-one |
| `test_examples.py` | Traditional example tests |
| `test_properties.py` | One Hypothesis property per requirement (the human-owned oracle) |
| `test_properties_weakened.py` | Same property, narrowed generator: the quiet way to game PBT |

```bash
pip install hypothesis pytest
pytest -q                          # correct impl: 9 passed
IMPL=chunker_gamed pytest -q       # gamed impl: 2 failed, 7 passed
```

## What happens against the gamed implementation

| Test | Result | Why |
|---|---|---|
| All 4 example tests | pass | The agent hardcoded those exact inputs |
| R1 bounded, R3 round-trip | pass | The bug doesn't violate these, so one property isn't enough |
| R2 exact overlap | **fail** | Shrunk to `tokens=['the','the'], max_size=5, overlap=4` |
| R4 every chunk adds tokens | **fail** | Shrunk to `tokens=['the','the'], max_size=2, overlap=1` |
| R4 weakened (overlap fixed at 0) | pass | The bug only exists when overlap > 0 |

## The takeaways

1. **Random inputs defeat special-casing.** There are no fixed inputs to hardcode.
2. **Shrinking gives a readable bug report.** Two tokens, not sixty. The case is then pinned with `@example` as a permanent regression test.
3. **Properties need to cover the spec together.** Round-trip alone passes buggy code; R2 and R4 catch it.
4. **The generator is part of the oracle.** `test_properties_weakened.py` leaves the assertion intact and still lets the bug through. Review strategy diffs as carefully as assertion diffs.
5. **Ownership is the real control.** Humans approve properties *and* generators; the agent writes the implementation; CI runs the protected copy.
