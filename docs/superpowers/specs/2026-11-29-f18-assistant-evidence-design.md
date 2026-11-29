# F18: Assistant answers from the evidence (design)

Issue #65. Approved 29 Nov 2026.

## Intent

In the existing "Ask the assistant" panel, "How often are you right?" / « Quelle est votre précision ? » and "What did you miss?" are answered from the frozen evaluation evidence (`make evidence`), quoting its numbers and never computing new ones. Anything the evidence doesn't answer gets "I don't know from the available data".

## Goals / non-goals / anti-goals

- Goals: answers quote only numbers that appear in what the assistant was shown; evidence claims cite `[EVIDENCE]`, misses cite their CVE id; the Time Machine is not spoiled.
- Non-goals: a new endpoint or panel; new metrics; changing `/evaluation`.
- Anti-goals: a number computed or rounded by the LLM shown to the reader; misses with a KEV date after `as_of` shown in a replay.

## Approaches

1. **Evidence block plus a number check (chosen).** Every `/ask` prompt also gets a short `<evidence>` block of display-ready values, and the grounding check covers the new citations and numbers.
2. Send the raw evidence JSON. Rejected: the floats are raw (`0.03931506849315068`), so the model rounds them and no number check can match.
3. Route evidence questions to a separate prompt. Rejected: it means classifying questions, and one combined context is simpler.

## Design

- **Evidence block** (`assistant/evidence.py`). It's built from the evidence file `/evaluation` already reads (test, else validation) through `evaluation_view`. It lists:
  - the window name and dates;
  - each metric as a display value. Precision, recall, AUC-PR, `oracle.*` and `burst.base_rate` become percentages with one decimal ("3.9%"). `burst.lift` gets two decimals. Days, counts and `k` become integers. `success` becomes yes/no;
  - only the misses whose `kev_date ≤ as_of`, each with its KEV date.

  Every line is tagged with the source "make evidence · <window> window". With no evidence file, the block says so and nothing changes.
- **Prompt:** new rules. For questions about accuracy, misses or baselines, use only the `<evidence>` block. Cite `[EVIDENCE]` for a metric and the CVE id for a miss. Quote numbers exactly as written, never compute or round new ones.
- **Grounding:**
  - Allowed ids are the ranked ids, plus the miss ids in the block, plus `EVIDENCE`.
  - **Number check:** when an answer cites `EVIDENCE` or a miss id, every number token in it must appear among the number tokens of the context it was shown (the evidence block plus the ranked-list JSON). Number tokens are matched by `\d+(?:[.,]\d+)?`, with a comma read as a decimal point, after removing CVE ids. Otherwise the answer gets the fallback. Answers that cite only ranked stories keep today's behaviour.
- **UI:** in `Assistant.tsx`, a cited `EVIDENCE` shows as a plain "Evaluation evidence" label (`ask.evidence` in `en.json` and `fr.json`). A miss id that isn't in the ranked list also shows as plain text, not a button, because it has no story to open on that day.
- **Docs:** F18 ✅ in FEATURES.md, and the assistant line in README and DISCLOSURE mentions the evidence.

## Builder's calls

- The window metrics cover the whole window even during a replay. They describe the system, not a day, and the UI's evaluation panel already shows them. Only the misses list is cut at `as_of`.
- The number check only applies to answers that cite the evidence, so F10's existing answers aren't affected.
- Known limit: the number check reads digits only. A number written as a word ("ten percent", "dix pour cent") is not checked; the prompt tells the model to quote numbers exactly as written.
