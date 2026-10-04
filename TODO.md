# Open items — must be closed before the Classes 5–12 scale-up is considered finished

Tracked here so nothing decided in conversation gets lost. Each item points at the ARCHITECTURE.md entry with the detail. Strike items through (don't delete) when done, with the date and commit.

## Blocking "finished"

1. **LLM provider: replace or supplement Groq** (owner: Arnav, raised 2026-10-04).
   - **Why:** the current Groq key is on the `on_demand` tier, 8,000 tokens/min. Live turns hit HTTP 429 and took 30–60 s (D96).
   - **Status:** Arnav is researching free-tier alternatives, to replace Groq or to add alongside it. Groq stays as it is until then.
   - **Already in place:** the LLM client is provider-agnostic (D17/D25). A new provider is a new `llm/providers/<name>.py` plus config. It must pass `scripts/verify_groq_structured_output.py`-style structured-output and task-accuracy checks before use (D17, D81 #1).
2. **DPDP legal counsel before any real student uses the system** (D18). `STUDENT_MODEL_ENABLED` stays off until then (D93), and the D85 confidence strip must be hidden for students.

## Needed when the relevant grade phase starts

3. ~~**Math-aware PDF extraction (Marker or Nougat, run locally when required — Arnav, 2026-10-04).**~~ — done in D107 by mapping the font glyphs instead; every Class 6–12 chapter passes the gate. What remains: detached superscripts (`x2`). An OCR backend is only needed if scanned books arrive.
   - **Why:** `pypdf` keeps prose but flattens formulas, e.g. `cot x = cos x / sin x` comes out as `cot x = cos sin x x`. This was verified on Class 11 and 12 (D98).
   - **Needed for:** textbook grounding from Class 8–9 onward.
   - **Chapters already flagged by the garble gate:** `gegp201`, `jemh102`, `jemh108`, `lemh102`–`lemh104`.
   - **Hardware constraint (found 2026-10-04):** this machine has no GPU and 7.7 GB RAM. Marker on CPU is likely to hit memory limits, as the D86 run already did. The options are another machine, a Mathpix key, or Nougat-small. **Arnav's call.**
   - **Class 9 note (D103):** passes the gate, but display formulas are still flattened.
4. **Notation that needs its own step kind.** Typing it already works in the editor, and it renders via KaTeX. The backend currently rejects it cleanly ("not allowed at this level"):
   - ~~± (quadratic formula) — S5~~ — done in D108
   - trig equations with domain restrictions, extraneous roots — S5
   - ~~∥ ⊥ △ ≅ in structured proofs — S3/S4~~ — done in D102, commit `440bb18`.
   - ∈ ∪ ∩ intervals — S6
   - ~~d/dx, ∫, lim, Σ — S6/S7~~ — done in D108 (keyboard templates with boxed limits)
   - matrices, vectors — S7
5. ~~**Systems of equations.**~~ — done in D104. Linear 2×2 systems are decided exactly, as consequences of the system. Non-linear systems still pass through.
5a. **Proofs with alternative routes (D102/D104).** A proof node needs *all* its premises, so a valid alternative route is flagged `premise_missing`. Example: AA via the common angle instead of a second pair of corresponding angles. Fix: add "any k of" premise groups to `proof_step`.
6. ~~**Per-band calibration refits** for verify, classify, decide, generate and textbook lookup (D86/D89).~~
   - **Done in D109 (deterministic stages):**
     - `verify_engine` per grade band × tier, over 7.4k constructed cases;
     - `classify_malrule` Bayes posteriors for every malrule and proof-error code;
     - Class 5's `verify` and `classify_rule` refitted.
   - **The LLM-dependent stages are #10.**
7. **Verify the malrule citations** (Matz, Sleeman, Payne & Squibb, Booth, Kieran, Tsamir & Bazzini, Vlassis) and add them to `docs/literature_survey.md` (D92).

## Pre-pilot hardening

8. **Derive `previous_line` server-side** from the event log, instead of trusting the client (D91).
9. **Per-band LLM model routing,** depending on the outcome of item 1 (D89).

## Blocked by the Groq API (on-demand tier, 8k tokens/min) — run once TODO #1 resolves

10. **LLM-judged evaluations and LLM-stage calibration (D86/D109).**
    - **Why blocked:** each needs hundreds to thousands of tutor and judge calls. The on-demand tier returns HTTP 429 within minutes (D96), and the D86 LLM run was never completed for that reason. Everything that *doesn't* need an LLM has been run (`scripts/run_offline_evals.py` → `docs/evaluation/offline_eval_report.md`; `run_calibration.py --stages deterministic,engine`).
    - **To run:** `python scripts/run_calibration.py --stages llm,rag` per band (cached and resumable in `eval_cache/`):
      - **RAGAS** on real grounded tutoring turns: faithfulness, response relevancy, context precision (with and without reference), context recall, context relevance, response groundedness.
      - **Judged retrieval relevance** → the `textbook_lookup` isotonic calibrator and the data-derived RAG threshold. Today the configured fallback threshold is used. The offline silver-label IR metrics are only a proxy.
      - **`classify_llm` calibration** (self-consistency agreement → P(correct)), with the rule/malrule matchers held out. Needs Class 6–12 injection cases fed to the LLM path.
      - **`decide` calibration:** careless-vs-systematic label before the pilot; resolved-within-budget after it.
      - **`generate` calibration:** Platt over gate features against the 5-item judge rubric (Qwen3 judge).
      - **LLM-as-judge dialogue rubric** and the **behavioural eval harness:** a simulated student; does it reach a correct retry within the turn budget?
      - **Structured-output reliability per band:** `scripts/verify_groq_structured_output.py` on math-heavy Class 9–12 prompts. Schema validity *and* task accuracy (D81 #1).
      - **Human-agreement subsets:** `score_human_agreement.py` for the judge, on retrieval relevance and the rubric.
    - **Also open, not Groq-related:**
      - the offline readability evaluation shows **36% of Class 5's authored tutor lines exceed FK 5** (D9's ceiling); review whether the ceiling or the lines should change;
      - **leakage misses** where the answer is itself a visible number (D90's deliberate exemption) — measure them on real drafts once the LLM runs.
