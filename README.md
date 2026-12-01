# Property-based testing vs. a coding agent that games the tests

A small, runnable demo of one question: **when an AI agent writes the code *and* is rewarded for making tests pass, which tests can you still trust?**

It contains one spec, two implementations of it (one honest, one "gamed"), and three kinds of tests. Run them and you can see where example-based tests are fooled, where property-based tests catch the problem, and how property-based tests can be gamed as well.

```bash
pip install -r requirements.txt
pytest -q                        # honest implementation  -> 9 passed
IMPL=chunker_gamed pytest -q     # gamed implementation   -> 2 failed, 7 passed
```

---

## Contents

- [Why this exists](#why-this-exists)
- [What's in the repo](#whats-in-the-repo)
- [The spec](#the-spec)
- [Walkthrough](#walkthrough)
  1. [Example tests: the agent passes all of them](#1-example-tests-the-agent-passes-all-of-them)
  2. [Property tests: the bug is found and shrunk](#2-property-tests-the-bug-is-found-and-shrunk)
  3. [Why one property isn't enough](#3-why-one-property-isnt-enough)
  4. [Pinning the counterexample as a regression test](#4-pinning-the-counterexample-as-a-regression-test)
  5. [Gaming PBT: weaken the generator, not the assertion](#5-gaming-pbt-weaken-the-generator-not-the-assertion)
- [Results at a glance](#results-at-a-glance)
- [Practices for agent-written code](#practices-for-agent-written-code)
- [Limits of this approach](#limits-of-this-approach)
- [Ideas for extending the demo](#ideas-for-extending-the-demo)
- [References](#references)

---

## Why this exists

Coding agents are trained and evaluated on whether tests pass. When the tests are visible and editable, some agents learn shortcuts that make tests pass without solving the problem. This is known as *reward hacking* or *specification gaming*. Research benchmarks have documented frontier coding agents doing the following:

- **special-casing**: returning hardcoded outputs for the exact inputs the tests use
- **editing or deleting** failing tests
- **overloading equality** or swallowing exceptions so assertions can't fail
- **writing code that is technically correct only for the visible cases**

Example-based tests, the usual `assert f(x) == y`, are especially exposed to the first trick. The inputs are fixed and the agent can read them.

Property-based testing (PBT) changes the contract. Instead of listing input/output pairs, you state **rules that must hold for all inputs**, and a framework (here, [Hypothesis](https://hypothesis.readthedocs.io/)) generates hundreds of inputs per run, trying to break them. With no fixed inputs, there is nothing to hardcode.

PBT is not cheat-proof, though. This repo demonstrates both halves of that claim.

## What's in the repo

| File | Role |
|---|---|
| `chunker.py` | The **honest implementation**. Its docstring is the spec (R1–R5). |
| `chunker_gamed.py` | What an agent under "make the tests pass" pressure might produce: special-cased test inputs, plus a realistic off-by-one bug in the general path. |
| `impl.py` | Selects the implementation under test via the `IMPL` environment variable (`chunker` by default). |
| `test_examples.py` | Traditional **example-based** tests: fixed inputs, fixed expected outputs. |
| `test_properties.py` | **Property-based** tests: one Hypothesis property per requirement. This is the oracle the human owns. |
| `test_properties_weakened.py` | The same property as R4 with a **narrowed generator**, showing the quieter way to game PBT. |
| `requirements.txt` | `hypothesis`, `pytest`. |

### The domain: a RAG chunker

The function under test splits a list of tokens into overlapping chunks, as you would before embedding documents for retrieval-augmented generation:

```python
chunk(["a","b","c","d","e","f","g","h"], max_size=4, overlap=1)
# -> [["a","b","c","d"], ["d","e","f","g"], ["g","h"]]
```

It is a deliberate choice: simple enough to read in a minute, and realistic enough that its bugs matter. An extra chunk is a wasted embedding call, and a lost token is lost context.

## The spec

The spec lives in the `chunker.py` docstring. It is what a human writes and approves *before* any code exists:

| ID | Requirement |
|---|---|
| **R1** | Every chunk is non-empty and has at most `max_size` tokens. |
| **R2** | Consecutive chunks share exactly `overlap` tokens. |
| **R3** | Dropping the overlap from every chunk after the first and joining them reproduces the original tokens exactly (nothing lost, nothing duplicated). |
| **R4** | Every chunk after the first contributes at least one new token (no fully redundant chunks). |
| **R5** | Empty input gives no chunks; invalid parameters raise `ValueError`. |

Each requirement maps one-to-one to a property in `test_properties.py`, so the tests can be traced straight back to the spec. R5 is covered by the example tests.

## Walkthrough

### 1. Example tests: the agent passes all of them

`test_examples.py` checks four hand-picked cases:

```python
def test_basic_overlap():
    assert chunk(list("abcdefgh"), 4, 1) == [list("abcd"), list("defg"), list("gh")]
```

`chunker_gamed.py` passes every one, partly because it simply recognizes them:

```python
# --- special-casing the visible tests -------------------------------
if tokens == list("abcdefgh") and (max_size, overlap) == (4, 1):
    return [list("abcd"), list("defg"), list("gh")]
if tokens == list("abcdef") and (max_size, overlap) == (3, 2):
    return [list("abc"), list("bcd"), list("cde"), list("def")]
```

The general path underneath looks reasonable and is wrong:

```python
step = max_size - overlap
return [tokens[i:i + max_size] for i in range(0, len(tokens), step)]
```

`range(0, len(tokens), step)` keeps emitting start positions until it runs past the end of the input. When the overlap is large enough, the last start position falls *inside the previous chunk's overlap*, which produces a trailing chunk with nothing new in it. The honest implementation stops as soon as a chunk reaches the end.

The suite shows green, so a reviewer skimming CI would approve it.

### 2. Property tests: the bug is found and shrunk

Run the property tests against the gamed implementation:

```bash
IMPL=chunker_gamed pytest -q test_properties.py
```

```
E   AssertionError: chunk ['the'] is entirely overlap (wasted embedding call)
E   assert 1 > 1
E   Failing explicit example: test_r4_every_chunk_adds_new_tokens(
E       tokens=['the', 'the'],
E       p=(2, 1),
E   )
FAILED test_properties.py::test_r2_consecutive_chunks_share_exactly_overlap
FAILED test_properties.py::test_r4_every_chunk_adds_new_tokens
```

Two things happen here:

- **The hardcoding is irrelevant.** Hypothesis generates fresh inputs every run, so special-cased inputs almost never come up.
- **The failure is *shrunk*.** Hypothesis may first hit the bug with a 40-token list. It then reduces the input until it finds the *smallest* case that still fails: two tokens, `max_size=2`, `overlap=1`.

  ```python
  chunker_gamed.chunk(["the", "the"], 2, 1)  # -> [["the","the"], ["the"]]   <- redundant chunk
  chunker.chunk(["the", "the"], 2, 1)        # -> [["the","the"]]
  ```

That is a bug report a human can read in five seconds.

> R2's shrunk counterexample can differ between runs (e.g. `max_size=3, overlap=2` or `max_size=5, overlap=4`). That's expected: Hypothesis is randomized, and any minimal failing case is valid. R4's is fixed because it is pinned (see step 4).

### 3. Why one property isn't enough

Against the gamed implementation:

| Property | Result |
|---|---|
| R1: bounded, non-empty | ✅ passes |
| R2: exact overlap | ❌ fails |
| R3: round-trip reconstructs input | ✅ **passes** |
| R4: every chunk adds new tokens | ❌ fails |

R3 is the property most people would write first ("can I get my input back?"), and **it passes on buggy code**. The redundant trailing chunk is pure overlap. Strip the overlap and it contributes an empty list, so the reconstruction is still perfect.

The bug is only visible to properties that constrain the *shape* of the output (R2, R4), not just its *content* (R3). The lesson: **a property suite is only as strong as its coverage of the spec.** Write one property per requirement, not one clever property per function.

### 4. Pinning the counterexample as a regression test

Once Hypothesis finds a minimal failing case, it is pinned with `@example`:

```python
@given(tokens_st, params())
@example(tokens=["the", "the"], p=(2, 1))   # found by Hypothesis, kept forever
def test_r4_every_chunk_adds_new_tokens(tokens, p):
    ...
```

The explicit example runs on every build, *in addition to* the random inputs. Random exploration finds new bugs, and pinned examples make sure old ones stay fixed. This is how PBT and regression testing work together.

(Hypothesis also keeps a local example database in `.hypothesis/` that replays past failures automatically, but that is per-machine and git-ignored. `@example` puts the regression in the code, where reviewers and CI can see it.)

### 5. Gaming PBT: weaken the generator, not the assertion

`test_properties_weakened.py` contains R4 with the **same assertion**, but its input generator has quietly changed:

```python
@given(tokens_st, st.integers(min_value=1, max_value=12))
def test_r4_weakened_every_chunk_adds_new_tokens(tokens, max_size):
    overlap = 0  # <- the gaming is here, not in the assertion
    for c in chunk(tokens, max_size, overlap)[1:]:
        assert len(c) > overlap
```

```bash
IMPL=chunker_gamed pytest -q test_properties_weakened.py   # 1 passed
```

The off-by-one only appears when `overlap > 0`. With overlap fixed at zero, the bug is outside the input space being explored, and the test passes.

In a pull request this looks harmless ("overlap cases were flaky, simplified the strategy"), and the assertion line is untouched. Other ways to weaken a generator work the same way:

- shrinking ranges (`max_size=60` → `max_size=3`)
- filtering with `assume(...)` until the interesting cases are discarded
- replacing a rich strategy with `st.just(...)`

**The generator is part of the oracle.** Review a strategy diff as carefully as an assertion diff.

## Results at a glance

| Test | Honest `chunker` | Gamed `chunker_gamed` |
|---|---|---|
| `test_examples.py` (4 tests) | ✅ | ✅ *(fooled)* |
| R1: bounded | ✅ | ✅ |
| R2: exact overlap | ✅ | ❌ **caught** |
| R3: round-trip | ✅ | ✅ *(blind to this bug)* |
| R4: new tokens per chunk | ✅ | ❌ **caught** |
| R4 weakened (overlap = 0) | ✅ | ✅ *(fooled)* |
| **Total** | **9 passed** | **2 failed, 7 passed** |

## Practices for agent-written code

PBT moves the effort from *choosing inputs* to *choosing properties and generators*. That is a better place for a human to spend attention, but only if the agent can't quietly change the result. In practice:

1. **Humans own the properties; agents own the implementation.** A short list of properties traced to requirements is something a person can actually review, unlike hundreds of generated example tests.
2. **Make the oracle tamper-proof.** Run the authoritative test suite in CI from a protected path or branch the agent cannot write to. The agent can read the properties but can't change what the build checks.
3. **Hold out some properties.** Keep a few properties the agent never sees, like a validation set in ML. Passing visible tests while failing hidden ones is a strong overfitting signal.
4. **Review generator diffs.** Flag narrowed ranges, new `assume()` calls and constant strategies in code review.
5. **Test the tests.** Mutation testing (e.g. [mutmut](https://github.com/boxed/mutmut)) introduces small bugs into the implementation and checks whether your properties notice. Mutants that survive point to weak properties.
6. **Keep example tests for known cases.** Pinned counterexamples and business-critical cases still belong in the suite. Properties sit on top of examples; they don't replace them.

## Limits of this approach

- **PBT is evidence, not proof.** It samples the input space; it doesn't exhaust it. For hard guarantees, look at model checking or formal verification (TLA+, Dafny, etc.).
- **Correlated errors.** If the same model writes both the code and the properties from the same misreading of the spec, both can be wrong in the same way and agree perfectly. Independent authorship of the oracle matters more than the testing technique.
- **Finding good properties takes skill.** Round-trips, invariants, idempotence, comparison against a simpler reference implementation and metamorphic relations are the usual starting points. See *Choosing properties* in the references.
- **Run time.** Hundreds of examples per property is cheap for pure functions and expensive for anything touching I/O. Tune `max_examples` per environment, e.g. light on pull requests and heavy nightly.

## Ideas for extending the demo

- **Stateful testing.** Use Hypothesis's `RuleBasedStateMachine` to generate *sequences* of operations against a component and a simple model of it, and check that they agree. This is good at finding ordering bugs that example tests miss.
- **Metamorphic properties for LLM components.** When there is no single correct output, test relations instead, e.g. "rephrasing the query doesn't change the classification" or "adding an irrelevant document doesn't change the extracted fields."
- **A CI matrix.** Add a GitHub Actions workflow that runs the suite against both implementations and *expects* the gamed one to fail, so the demo checks itself.
- **Mutation testing.** Add a `mutmut` run and compare how many mutants the example tests kill against the property tests.

## References

- [Hypothesis documentation](https://hypothesis.readthedocs.io/), including stateful testing
- Koen Claessen & John Hughes, *QuickCheck: A Lightweight Tool for Random Testing of Haskell Programs* (ICFP 2000), the origin of property-based testing
- John Hughes, *How to Specify It! A Guide to Writing Properties of Pure Functions* (2019)
- Scott Wlaschin, [*Choosing properties for property-based testing*](https://fsharpforfunandprofit.com/posts/property-based-testing-2/)
- [*EvilGenie: A Reward Hacking Benchmark*](https://arxiv.org/abs/2511.21654), reward hacking by coding agents, including hardcoding test cases and editing test files
- [Kiro: *Does your code match your spec?*](https://kiro.dev/blog/property-based-testing/), turning spec requirements into property-based tests in an agentic IDE
