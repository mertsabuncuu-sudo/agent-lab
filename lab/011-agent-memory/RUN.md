# tigerless-labs/agent-memory — hands-on

Result: partly works — agent-memory 0.1.0 (no PyPI release or tag; commit 2648ba0, 2026-11-12), Python 3.15.2 via uv

## Install

There is no PyPI release, so the README installs from a checkout with uv:

```
python3 -m venv .uvvenv && .uvvenv/bin/pip install uv      # uv 0.13.14
git clone --depth 1 --template= https://github.com/tigerless-labs/agent-memory
cd agent-memory && uv sync --all-packages
```

`uv sync` took 5.3 s and downloaded Python 3.15.2 on its own (the project needs >= 3.12). About 19 s in total. You can only pin a commit.

## Hello run

The quick start (`mem init`, `mem record`, `mem --json recall`, `rm -rf .index && mem rebuild`) worked with no model. Hits come back as paths, and the rebuild lost nothing.

The library has no LLM client of its own. It uses a host CLI or an OpenAI-shaped endpoint. In the store's `config.toml` I set `[executor] reasoner = "endpoint"`, `endpoint = "http://127.0.0.1:8799/v1"` and `model = "gpt-4o-mini"`, and exported `GEMINI_API_KEY=sk-local` (the variable is named for Gemini even for other servers). Then `mem distill --session hello --reason endpoint` on a hand-written 2-message session ran a tool-calling loop and wrote memories in 14 s. No fixes were needed. One stated rule was saved three times, as a fact, a decision and an event.

## Shared task

The tool has no agents, steps or checkpoints, so `pipeline/glossary.py` is one plain script built on store concepts:

- **Writer**: the library's `EndpointReasoner`, with a recall of stored rules in the prompt. The draft is saved as a `reference/drafts` memory, and that memory is the checkpoint.
- **Checker**: `fixtures/existing.md` is seeded as a `reference/glossary` memory. Scoped BM25 `Recall` finds candidates, then my own word-overlap test rejects anything at 0.5 or above and asks for a redraft. Recall scores (~1e-05) cannot be used as a threshold.
- **Human gate**: custom `input()`, auto-approved when `GLOSSARY_AUTO_APPROVE=1`. The tool's proposal/`decide` ledger only covers its own merge/split/delete proposals.
- **Publisher**: writes `out/roas.md` and records the page as a published memory.

`out/roas.md` was produced (similarity 0.18 to the CTR page). A planted copy of `existing.md` scored 1.00, was rejected and was redrafted.

## Numbers

| Measure | Value |
|---|---|
| Install time | ~19 s (uv sync 5.3 s) |
| Pipeline wall time (gate excluded) | 3.5 s |
| Model calls / tokens | 1 / 4,151 (endpoint usage, as reported through the library) |
| Glue lines | 69 (non-blank, non-comment) |
| Resume after kill | yes, but only through my own code: after `kill -9` during the Checker, the rerun made 0 model calls and reused the stored draft |
| Human gate | custom code |

## What a team should know

- **It is memory, not orchestration.** You write steps, retries, resume and the gate yourself. The store (files, locks, upsert) works as a durable checkpoint.
- **Pointing it at a custom endpoint was easy but barely documented**: `reasoner = "endpoint"` plus a `GEMINI_API_KEY` for any OpenAI-compatible server. Distill writes too much: one fact became three overlapping memories.
- **Names are sticky.** A deleted memory still reserves its name ("supersede it instead"), and the first record into a new group needs `create_group=True`. My first draft and the published page shared a name, so deleting the draft ended the published memory. Use explicit unique names.
- **Retrieval ranks; it does not measure similarity.** BM25 scores are not normalized, so you need your own duplicate metric. Compared with plain scripts, you gain a corpus you can search and rebuild, for the cost of a Python ≥ 3.12 dependency.
- I did not verify the README's benchmark claims.
