# Architecture Decision Record

Living record of architectural decisions. Distinct from `CHANGELOG.md` (chronological log of *changes*) — this is a log of *decisions*: what was decided, why, what alternatives were considered and rejected, and what it affects. Never delete an entry; superseded decisions are marked as such, date-stamped, pointing at the entry that replaced them.

Seeded from the dated decisions already made during planning, recorded in `docs/technical_architecture.md` (see its own §0 changelog table and inline `[REVISED — <citation>]` markers) and `docs/approach.md` §7. Entries below dated pre-2026-08-13 reflect when the decision was made during planning, transcribed into this file on 2026-08-13.

---

## Pre-implementation decisions (from `docs/technical_architecture.md` and `docs/approach.md`)

### D1 — Two-layer verification: deterministic symbolic/rule-based check before any LLM involvement
**Decision:** Every step submission is checked by sympy + a per-topic rule engine before the LLM is ever invoked. The verifier is a hard pipeline gate called directly by application code — never a tool the LLM decides when to invoke.
**Why:** A pure-LLM checker can mis-grade a correct step as wrong or miss a real error; for a young learner with no way to sanity-check the tutor, an unreliable correction is worse than none. Reinforced by Davis & Aaronson 2023 (E4) — GPT-4 + WolframAlpha + Code Interpreter still failed largely due to "interface failures" (the LLM mis-formulating its own tool query), showing that even giving an LLM a correctness tool doesn't work if the LLM controls when/how to call it. Alternative considered and rejected: let the LLM call a `check_step()` function at its own discretion — rejected because it reintroduces the exact failure mode the two-layer split exists to eliminate.
**Affects:** Verification Service design (§3), pipeline shape (§1): verify → classify → retrieve → converse → re-verify → log.

### D2 — Bias toward false negatives over false positives in the verifier
**Decision:** When verifier confidence is low, don't interrupt, rather than risk wrongly telling a child they're wrong.
**Why:** Wrongly accusing a correct step of being wrong is more damaging to trust than occasionally missing a real error, especially for a 10-year-old who can't push back on the tutor.
**Affects:** Verifier confidence thresholding, must be explicit and tested, not emergent.

### D3 — Error classification is closed-set, not open-ended
**Decision:** Retrieve candidate misconceptions for the current `(topic, step_type)` from the misconception bank before calling the LLM; the LLM picks among them or says "none of these." Never let it freely diagnose.
**Why:** Otero, Druga & Lan 2025 (B7) — GPT-4-turbo misconception accuracy jumped from 52.96% (unconstrained) to 73.82–83.91% (topic-constrained). Jin et al. 2024 (B8) — all 16 tested LLMs scored F1<0.5 diagnosing *why* a student erred, with strong overconfidence specifically on wrong diagnoses (the failure mode is "confidently wrong," not "appropriately unsure").
**Affects:** Error Classification service (§4), Misconception Bank retrieval (§5) — retrieval now runs twice per error (once to constrain classification, once to ground dialogue generation).
**Supersedes:** original design where "LLM fallback classifies novel errors directly into the taxonomy" (see `docs/technical_architecture.md` §0 row 1).

### D4 — Buggy-rule library first, LLM fallback second for error classification
**Decision:** A pattern-matchable library of known buggy rules (Brown & Burton / VanLehn tradition) is checked first; the LLM only classifies when no signature matches.
**Why:** A large fraction of primary arithmetic errors are enumerable, systematic procedural bugs, not random noise (B1–B3). Cheap, deterministic, explainable, and a genuine bridge between classic symbolic ITS research and modern LLM tutoring for the paper's framing.
**Affects:** Error Classification service (§4). Directly motivates the phase-0 topic choice (subtraction-with-borrowing has the deepest buggy-rule literature of any NCERT Class 5 topic).

### D5 — Novel/LLM-classified errors are never auto-promoted into the trusted taxonomy
**Decision:** LLM classifications always carry a lower-confidence flag and route to a semi-automated review queue — similar novel errors clustered before a human reviewer looks, per Feldman et al. 2018 (B4)'s CHI 2018 approach — rather than one-by-one triage or silent auto-promotion.
**Why:** LLM classification overconfidence (D3's Jin et al. citation) means an unsupervised LLM diagnosis can't be trusted at the same tier as a buggy-rule-signature match. Clustering first turns "triage 12 near-duplicate items" into "confirm this cluster is a new bug, once."
**Affects:** Error Classification service (§4) review-queue design; this is the system's data flywheel — confirmed novel bugs get promoted into the buggy-rule library and misconception bank.

### D6 — "Examinee vs. diagnostician" role-framing fix in the classification prompt
**Decision:** Classification prompts must explicitly instruct the LLM that it is not solving the problem — the correct answer is given — its only job is to explain the reasoning path that would produce the *student's* incorrect answer.
**Why:** Song et al. 2026 (B10) named a reproducible failure mode: LLMs asked to explain a wrong answer default to an "examinee" mindset (quietly re-solving) instead of a "diagnostician" mindset (reasoning about why *this* answer is wrong given the student's actual approach).
**Affects:** Error Classification prompt design (§4); becomes an explicit eval case (§9) — does the stated reasoning path match the student's apparent approach, or does it just re-derive the correct answer and note a discrepancy.

### D7 — Every dialogue turn is decide-then-generate, not error-to-message directly
**Decision:** Each turn is two structured calls (or two phases of one call): call 1 outputs `{error_type, remediation_strategy, instructional_intent}` grounded in the verifier's output and retrieved misconception entry; call 2 generates the child-facing `message` conditioned on that decision object.
**Why:** Wang, Zhang, Robinson, Loeb & Demszky 2024 ("Bridge," NAACL, C5) — GPT-4 conditioned on an explicit expert decision framework was preferred 76% more than unconditioned generation; *randomly assigned* decisions (going through the motions without being the right decision) cut quality by 97% vs. expert-informed decisions. The decision content has to actually be right — which is why it's fed by the retrieved, topic-constrained misconception match (D3), not invented fresh each turn.
**Affects:** Dialogue Orchestrator (§6) turn structure; makes strategy-selection independently loggable/evaluable, separate from message wording (§9).
**Supersedes:** original design where the orchestrator "generates a Socratic message directly from (error, misconception context)" (`docs/technical_architecture.md` §0 row 2).

### D8 — Deterministic, per-turn answer-leakage filter
**Decision:** Before any generated message reaches the child, string/value-match it against the known correct step/final answer (and close paraphrases/numeric matches) from the problem schema; reject-and-regenerate on match, with an explicit "don't state the answer" instruction appended to the regeneration prompt.
**Why:** SafeTutors (Hazra et al. 2026, E8) — pedagogical-harm rate (mostly premature answer disclosure) rose from 17.7% at turn 1 to 77.8% by later turns across every tested model; prompting alone is not sufficient once a dialogue runs several turns. Because the system already has ground-truth from the problem schema, this is cheap to check deterministically rather than via a generic moderation pass.
**Affects:** Dialogue Orchestrator (§6) output pipeline; interacts with streaming (only stream after a message passes both gates, never speculatively). Lee et al. 2026's "LeakShield" prompting technique (C10) adopted as first line of defense before the filter has to trigger a (turn-budget-costing) regeneration.
**Supersedes:** original design of "turn-budget cap + one output-safety pass" (`docs/technical_architecture.md` §0 row 3).

### D9 — Measurable readability gate (Flesch-Kincaid or similar), not just a prompt instruction
**Decision:** Run a readability check on every generated message against a target ceiling appropriate for a Class 5 reader; regenerate with an explicit simplification instruction if it fails.
**Why:** Parra, Corica & Godoy 2026 (C13) — LLM tutor responses require a *higher* reading level than human tutors' by default, across every tested model; the model doesn't self-correct without being forced to. Jiao et al. 2025 (E10) — children over-trust AI responses even when wrong, partly *because* of confident/anthropomorphized phrasing, so an over-complex explanation is also more likely to be blindly accepted.
**Affects:** Dialogue Orchestrator (§6) output pipeline, same regenerate-on-fail pattern as D8. Needs its own regression test set (known-over-complex drafts that must be caught), tracked as filter precision/recall (§9).
**Supersedes:** original design of "'age-appropriate tone' as a prompt instruction" (`docs/technical_architecture.md` §0 row 4).

### D10 — Intervention timing is a configurable orchestrator policy, not a hardcoded default
**Decision:** The orchestrator exposes intervention timing as a policy parameter consulted per step — "interrupt on first error" / "interrupt after Nth repeated error on the same step" / "wait for problem completion" — rather than one hardcoded behavior with alternates special-cased for the study.
**Why:** The feedback-timing literature is genuinely unsettled, not a case of "immediate is obviously right with delayed only as a study comparison arm." Kandemir et al. 2026 (D4 in lit survey) found no significant average timing effect in computer-assisted learning specifically (g=0.03); Metcalfe, Kornell & Finn 2009 (D7 in lit survey) found delayed feedback beat immediate for children on a (declarative) learning task; Young, Bevan & Sanders 2024 (D10 in lit survey) found the productive-struggle literature hasn't resolved when outside intervention helps vs. short-circuits useful struggle.
**Affects:** Dialogue Orchestrator (§6) state machine; directly simplifies running the three-condition RCT later, since conditions become policy configs rather than special-cased code paths. Experiment Assignment service (§8) persists the assigned condition per student/session from day one.
**Supersedes:** original design where "immediate interruption" was implicitly the hardcoded default (`docs/technical_architecture.md` §0 row 7).

### D11 — Step graph (DAG), not a linear step list
**Decision:** Problems are authored with a DAG of acceptable intermediate states, not a single prescribed sequence. The verifier checks the student's step against every reachable node, not just the immediate expected successor. A match against a non-adjacent-but-valid node is accepted but flagged for review, not silently accepted or rejected.
**Why:** Class 5 problems often have more than one legitimate solution path. Shih et al. 2023 (A8/D9 in lit survey)'s own deployed fractions ITS explicitly couldn't capture "all possible patterns of learners' responses" because it matched against a fixed pattern library instead of a full graph — real evidence, not a theoretical concern, that this failure mode bites in practice.
**Affects:** Problem/step-schema representation (§2), Verification Service (§3).

### D12 — Structured, math-aware step input only, never free-text math parsing
**Decision:** Students submit steps through a math-aware input widget (MathQuill-style or per-step-type structured fields) that emits an unambiguous structured value (small JSON AST or constrained LaTeX subset) — never a raw string to be parsed.
**Why:** Sidesteps an entire class of notation-ambiguity bugs (implicit multiplication, fraction-bar parsing, sign placement) that would otherwise consume a large fraction of engineering time for little research value.
**Affects:** Frontend step-input widget (§2, §11 build sequence step 5), Verification Service input contract (§3).
**Superseded (2026-08-15) for the `fractions_addition` topic only, by explicit founder request — see D37.** D12 remains the default for every other topic; nothing here reopens it generally.

### D13 — Typing friction is a documented UX failure mode for this age group
**Decision:** Minimize keystrokes per step at the widget level (numeric keypad, drag-to-place-digit, tap-to-select from a small candidate set wherever the step type allows); track time-to-submit-a-step as a pilot UX metric.
**Why:** Shih et al. 2023 (A8)'s real 6th-grade deployment explicitly reported keyboard/mouse input as "time-consuming and inconvenient," causing impatience.
**Affects:** Frontend step-input widget design (§2); pilot instrumentation (§9, §11 build sequence step 7).

### D14 — Turn budget with graceful fallback
**Decision:** Cap dialogue turns per step (3–4). After the cap, show a fully worked example and let the student proceed, logging the step as "escalated."
**Why:** Open-ended multi-turn dialogue risks a frustration loop if the child still doesn't get it after several tries (`docs/approach.md` §7). Escalation rate is itself a useful research signal — how often dialogue alone fails to get the student there.
**Affects:** Dialogue Orchestrator (§6) state machine.

### D15 — Re-verification on every retry, never LLM self-assessment
**Decision:** When a student resubmits a step mid-dialogue, the resubmission goes back through the deterministic Verification Service (D1), never through the LLM's judgment of whether the student "seems to get it now."
**Why:** Keeps multi-turn dialogue from drifting away from the grounding that made single-turn correction reliable in the first place; the two-layer verification idea otherwise only really protects the first correction.
**Affects:** Dialogue Orchestrator (§6) `AwaitingRetry` state transition.

### D16 — Attention-based (SAKT-style), not recurrence-based (DKT/LSTM), if/when a learned knowledge-tracing model is justified
**Decision:** v1 uses a simple, explainable mastery score (basic BKT update or decaying success-rate counter), not a deep KT model. *If* v2 data volume justifies a learned model, prefer an attention-based architecture (SAKT) over LSTM-based DKT.
**Why:** RNN-based KT models need long interaction histories; a single Class-5 tutoring session is far shorter/sparser than DKT's benchmark datasets (thousands of interactions/student). Pandey & Karypis 2019 (A3 sub-bullet) reported SAKT ~4.4% average AUC improvement over DKT-family baselines specifically on sparse-history data.
**Affects:** Student Model (§7) — v1 scope explicitly excludes deep KT; only changes what "v2" should reach for.
**Supersedes:** original doc's generic "DKT/LSTM" naming as the eventual upgrade path (`docs/technical_architecture.md` §7 revision note).

### D17 — LLM provider: Groq, not Anthropic/OpenAI
**Decision:** LLM access goes through the Groq API (fast open-weight model inference), behind a provider-agnostic wrapper (thin interface around "classify" / "decide" / "generate" calls) so switching models or providers is a config change, not a rewrite. Model selection must verify structured-output/tool-calling reliability before committing, not assume it. No key available yet — phases 1–2 (schema, verifier, buggy-rule matching) build and test fully unblocked with no LLM calls; the LLM-calling interface is stubbed with realistic fake responses until a key is provided.
**Why:** Explicit project-level instruction (`CLAUDE.md`). This is a real deviation from most of the literature survey's evaluated models (GPT-4/Claude-class), so it's treated deliberately: because Groq-hosted open models may be weaker at exactly the diagnosis/error-localization tasks the survey already flags as unreliable even for frontier models (Jin et al. 2024, B8; Srivatsa et al. 2025, C12), this *strengthens* rather than loosens the case for the deterministic verifier and closed-set classification (D1, D3) — guardrails don't get relaxed to compensate for a smaller model.
**Affects:** LLM client design (§8), every LLM-touching service (§4, §6). All real Groq calls, once wired, are logged in full (prompt, response, latency, token cost).
**Supersedes:** `docs/technical_architecture.md` §8's line "LLM access: Claude via API, structured/tool-output mode..." — that line reflected an earlier planning-stage assumption and was never updated in the source doc. Superseded 2026-08-13, before any implementation, per explicit instruction in `CLAUDE.md`.

### D18 — DPDP Act 2023 / DPDP Rules 2025 compliance is a pre-pilot gate, not a paperwork footnote
**Decision:** Qualified legal guidance on DPDP compliance (verifiable parental consent, Rule 10 restrictions on behavioral tracking of children's data) is required before any real student's data is collected, even a small pilot. This has consent-flow implications for the product itself (e.g., a parental-consent gate before a child's account can generate logged data), not just paperwork to file separately.
**Why:** The system handles data from children under 18 in India; the per-student misconception/knowledge model (Student Model, §7) is exactly the kind of behavioral tracking the DPDP Rules target.
**Affects:** Pilot planning (§11 build sequence step 7), Student Model / Event Log design (§7, §8) — flagged to Arnav early per `CLAUDE.md`'s compliance note, not deferred.

---

## Project-scoping decisions (from `docs/approach.md` §7 and `CLAUDE.md`)

### D19 — Sequence topic coverage; don't build the full syllabus before shipping
**Decision:** Architect every interface (step schema, verifier interface, error taxonomy, dialogue engine, logging) topic-agnostic and ready for the full syllabus, but ship the first working slice against one topic, pilot it, then expand chapter by chapter.
**Why:** Symbolic verification effort is not uniform across topics (arithmetic is cheap, geometry/data-handling/patterns are each their own hard problem). For the research study specifically, coverage breadth actively hurts statistical power — narrower topic coverage with more repetitions per error type beats shallow coverage of everything. "Architecture is topic-agnostic, ships N of M chapters" is not in tension with "built for full Class 5 math" as a product claim.
**Affects:** Overall build sequence (`docs/technical_architecture.md` §11); directly produced the phase-0 topic audit (2026-08-13 entry, `CHANGELOG.md`).

### D20 — First-slice topic: NCERT Class 5 Chapter 1, multi-digit subtraction with borrowing
**Decision:** The first verifier/misconception-bank slice targets subtraction with borrowing on large numbers (NCERT Ch.1, "The Fish Tale"), confirmed by Arnav on 2026-08-13 after a chapter-by-chapter audit of all 14 NCERT Class 5 Math-Magic chapters.
**Why:** Of all 14 chapters, this one has by far the deepest misconception-literature grounding (Brown & Burton's DEBUGGY, VanLehn's repair theory — B1–B3) and one of the cleanest step-DAG decompositions. Runners-up considered: Ch.13 long division (richest step-DAG in the syllabus, but the survey's specific bug-tradition citations center on subtraction) and Ch.6 LCM/HCF (also clean, weaker literature grounding). Chapters ruled out for v1 step-verification: Shapes and Angles, How Many Squares?, Does it Look the Same?, Can You See the Pattern?, Mapping Your Way, Boxes and Sketches, Smart Charts — these are recognition/visual/interpretive tasks, not linear checkable procedures, matching the caveat already flagged in `docs/approach.md` §7.
**Affects:** Phase 1 (`docs/technical_architecture.md` §11 step 1) — step schema, verifier, and misconception bank all built first against this topic. See full audit table in `CHANGELOG.md`, 2026-08-13 09:15 entry.

### D24 — Buggy-rule matching is direct Python predicates, not a formula-string interpreter
**Decision:** `classification/rule_matcher.py` implements each of the four seeded buggy-rule signatures (B1-B4) as a dedicated, testable Python function operating on a `(correct_fields, student_fields)` pair — it does not `eval()` or otherwise interpret the seeded `buggy_rule_library.signature_matcher` JSON's `student_formula` string at runtime.
**Why:** Evaluating an arbitrary formula string is both a security liability (even against trusted seed data, it invites scope creep toward evaluating less-trusted input later) and harder to test/debug than a plain function. The seeded declarative JSON remains valuable as the reviewable, citable artifact (technical_architecture.md §4's "genuine bridge between classic symbolic ITS research and modern LLM tutoring") — this decision just means the JSON documents the pattern for humans while the Python function is the actual executable check, and the two are kept in sync by a cross-matrix test (`test_rule_matcher.py`) that verifies each matcher fires on its own seeded `example_pair` and *not* on any other bug's.
**Affects:** `classification/rule_matcher.py`. A genuinely general formula DSL is a fair v2 idea if the buggy-rule library grows large enough that hand-writing a Python predicate per bug stops scaling — not needed at 4 bugs / 1 topic.

### D25 — LLM client: three-method Protocol built now, logging centralized in a wrapper, Groq provider written but gated unusable without a verified model
**Decision:** `llm/client.py` defines the full `LLMClient` Protocol (`classify`/`decide`/`generate`) even though Phase 2 only calls `classify()` — `decide`/`generate` are stubbed to raise `NotImplementedError` in `GroqLLMProvider` until Phase 3. Every call, from any provider, is logged (prompt, response, latency, cost) by a single `LoggingLLMClient` wrapper rather than duplicated per-provider logging code. `build_llm_client()` raises immediately if `LLM_PROVIDER=groq` is set without both `GROQ_API_KEY` and `GROQ_MODEL` — there is no default model to silently fall back to.
**Why:** CLAUDE.md's explicit instruction to build the provider-agnostic interface up front, log every real call once wired, and never assume a Groq model's structured-output reliability without verifying it directly. Making the "no model configured" case a hard `RuntimeError` (not a silently-chosen default) is what actually enforces the "verify before use" instruction in code, not just in a comment.
**Affects:** `llm/client.py`, `llm/providers/mock.py` (default provider, fully tested, deterministic on purpose so tests don't need to tolerate randomness), `llm/providers/groq.py` (written to the shape of Groq's OpenAI-compatible JSON-mode chat-completions API, **not verified against a live API** — no key exists yet; smoke-tested only for constructibility, not for real structured-output behavior).
**Open task, not yet done:** once a Groq key is provided, directly test the chosen model's structured-output/tool-calling reliability before relying on it anywhere beyond local supervised testing, per CLAUDE.md.

### D26 — Classification orchestrator: rule match short-circuits before any DB/LLM access; closed-set validation happens in application code regardless of provider
**Decision:** `classification/classifier.py`'s `classify_error()` tries the buggy-rule matcher first; only if nothing matches does it retrieve misconception-bank candidates and call the LLM. The LLM's returned `misconception_id` is checked against the exact retrieved candidate-id set in application code — any id outside that set (or `None`) is routed to the novel-error review queue, never trusted as-is. LLM-sourced classifications always carry `confidence="low"`; only rule matches carry `confidence="high"`.
**Why:** Direct implementation of D3/D4/D5. Short-circuiting on a rule match before touching the DB or LLM keeps the common case (a known bug) cheap and fast, and keeps the rule-match path unit-testable without any DB/network dependency (`tests/unit/classification/test_classifier.py`) — only the LLM-fallback path needs integration-test coverage against a real Postgres.
**Affects:** `classification/classifier.py`, `db/repositories/misconception_repository.py` (retrieve-don't-dump — only `(topic, step_type)`-scoped candidates are ever loaded), `db/repositories/novel_error_repository.py`.

### D27 — Novel-error clustering: a stable structural-signature string, not ML
**Decision:** `classification/clustering.py`'s `cluster_signature(topic, step_type, discrepant_fields)` produces a deterministic key (sorted discrepant-field names + a short hash) used to group `novel_errors` rows. `cluster_pending_novel_errors()` assigns this signature to every unclustered row and is idempotent (already-clustered rows are untouched; re-running clusters nothing new).
**Why:** Feldman et al. 2018's clustering-before-human-review approach (D5) doesn't require anything more sophisticated at this scale — "same topic, same step type, same fields disagreed" is already a meaningful, cheap grouping that turns "review 12 near-duplicate novel errors" into "confirm this one cluster is a new bug." A real similarity-embedding approach is a reasonable v2 if/when the novel-error volume from a real pilot makes a plain structural key too coarse — not needed yet, and not build-time-blocking for Phase 2.
**Affects:** `classification/clustering.py`, `db/models/novel_error.py` (migration `0002_novel_errors.py`). Promoting a confirmed cluster into `buggy_rule_library`/`misconception_bank` is explicitly out of scope here — that's Phase 6 (real pilot), per the approved build plan.

### D28 — Dialogue state machine: only `AwaitingRetry` and a tracking-only `ErrorDetected` are ever persisted between calls
**Decision:** `dialogue/state.py`'s persisted `DialogueState` really only takes two meaningfully-different forms across calls: `AwaitingRetry` (an active dialogue mid-turn, with a real conversation and a nonzero `turn_count`) and a `ErrorDetected` tracking-only record (no conversation, `turn_count` stays 0) used purely to persist `consecutive_errors_on_this_step` across calls where the timing policy decided *not* to intervene yet. `Explaining` is a transient, in-request-only step of producing a turn, never itself written to Redis. A correct submission always deletes whatever's there, whether that's a real dialogue (→ `resolved`) or just tracking (→ plain `no_action`).
**Why:** A real bug surfaced during testing: the first implementation didn't persist anything at all when the timing policy said "don't intervene yet," which meant `AFTER_NTH_REPEAT` could never actually reach its threshold — every subsequent call saw an empty state and reset the count back to 1. `test_after_nth_repeat_policy_waits_for_the_second_wrong_attempt` (`tests/unit/dialogue/test_orchestrator.py`) caught this on first run. The fix persists a minimal tracking record even in the no-intervention path, keyed by the same `(session_id, problem_id)` Redis key as the real dialogue state.
**Affects:** `dialogue/orchestrator.py`, `dialogue/state.py`. This is exactly the kind of correctness bug the plan's "run it, don't just write it" testing philosophy is meant to catch before a policy like `AFTER_NTH_REPEAT` — one of the three arms the eventual RCT needs — silently never worked.

### D29 — Dialogue-gate testing uses `fakeredis`, not a live Redis server
**Decision:** Unit tests for `dialogue/state.py` and `dialogue/orchestrator.py` run against `fakeredis.FakeAsyncRedis` — an in-memory, Redis-protocol-compatible implementation — rather than skipping gracefully the way Postgres-dependent integration tests do.
**Why:** This sandboxed dev environment has neither Docker nor a local Redis install (same constraint noted for Postgres since the Phase 1 DB-layer commit). Unlike Postgres, where a graceful-skip pattern was the pragmatic choice (SQL dialect/constraint behavior genuinely needs a real Postgres to verify), Redis usage here is simple enough (get/set/delete with JSON string values) that a well-maintained fake client gives *real* coverage of the actual state-machine logic — which is the most important, most bug-prone part of Phase 3 — rather than 100% of dialogue-state tests skipping locally. `docker-compose.yml`'s real Redis service remains what's used in the actual dev/deploy environment; `fakeredis` is a test-only dependency.
**Affects:** `pyproject.toml` dev dependencies (`fakeredis`), `tests/unit/dialogue/test_state.py`, `tests/unit/dialogue/test_orchestrator.py`.

### D30 — SSE event stream separates structured diagnostic events from the one gated child-facing text event
**Decision:** `POST /sessions/{id}/steps` streams four event types: `verdict` and `classification` (structured, internal/diagnostic — not gated, since they're not generated prose shown as a tutor message), `message_chunk` (the only event carrying LLM-generated child-facing text, emitted only after `handle_step_submission()` has already cleared both output gates), and `turn_complete` (final structured summary). "Streaming" for now means word-chunking an already-fully-vetted complete message string, not real token streaming.
**Why:** technical_architecture.md §6's "never stream an unvetted draft" rule applies specifically to generated dialogue text — not to structured verifier/classifier output, which was never a candidate for leakage/readability gating in the first place (it's not prose a child reads). Keeping these as separate, clearly-labeled event types means a real chat UI (Phase 4) can choose to render only `message_chunk`/`turn_complete.message` as tutor bubbles and ignore `verdict`/`classification` as the diagnostic channel they are, rather than the gate boundary being implicit or easy to violate by accident.
**Affects:** `api/routes/sessions.py`. Real Groq token streaming (once a key exists) replaces the post-hoc word-chunking without changing the SSE event shape — `message_chunk` events would just start arriving incrementally from the actual `generate()` call instead of being sliced from a complete string after the fact.

### D31 — `GET /problems/{id}` returns a sanitized `PublicProblem`, never the raw internal `Problem`
**Decision:** The frontend needs to know a problem's step-graph *shape* (step ids, types, `next` pointers) to decide which widget to render next, but a new `PublicStepNode`/`PublicProblem` pair (backend `api/routes/problems.py`) deliberately omits `expected_state` on every node and omits `final_answer` entirely. `given` (the input numbers, e.g. minuend/subtrahend) is included — that's not secret, it's what's already shown to the student on the problem itself.
**Why:** This was caught while building the frontend, before it shipped: a naive `GET /problems/{id}` returning the full internal `Problem` — which is exactly what the verifier and seed loader use internally — would hand every correct answer for every step straight to the browser, readable in devtools by any student. That directly undermines the entire premise of the leakage filter (D8): it's pointless to gate LLM-generated messages against revealing the answer if the REST API serves the answer key on the side. `test_public_problem_endpoint_never_exposes_answers` (backend `tests/integration/test_api.py`) asserts this directly — including a literal string-search of the raw response body for the numeric final answer.
**Affects:** `api/routes/problems.py` (backend), `frontend/src/types.ts`'s `PublicProblem`/`PublicStepNode`, `frontend/src/frontier.ts`. The frontend's own DAG-frontier computation (`computeFrontier`) intentionally re-derives the same union-of-`next` logic as the backend verifier's `_frontier()` purely to decide *which widget to offer* — it has zero bearing on correctness; the backend independently re-verifies from scratch on every submission regardless of what the frontend thinks the frontier is (D1, D15).

### D32 — Frontend widgets are tap-only; no free-text/numeric typing anywhere in the step-input path
**Decision:** Every structured field (column, single digits, two-digit-range borrow values, the boolean borrow flag) is entered via a dedicated tap component (`DigitPad`, `ColumnPicker`, `BooleanToggle`, `Stepper`) — there is no `<input type="text">` or `<input type="number">` anywhere in the four step widgets. `<fieldset>`+`<legend>` provides the accessible group semantics natively; an earlier draft duplicated this with an explicit `role="group" aria-label`, which produced two identically-named accessible groups and was caught by a failing component test (`CompareColumnWidget.test.tsx`) before being fixed.
**Why:** Direct implementation of D12/D13 — Shih et al. 2023's real 6th-grade deployment found keyboard/mouse input "time-consuming and inconvenient" for this age group. `write_final_answer` is the one field that's inherently multi-digit (the final numeric value); rather than a text field, the widget derives `value` automatically by summing tapped per-column digits at their place value, so the student never types a multi-digit number directly either.
**Affects:** `frontend/src/components/widgets/*`. `WriteFinalAnswerWidget` covers only units/tens/hundreds/thousands (4 columns) — sufficient for all 6 seeded problems (widest is 4 digits before the leading-zero drop in problem 004) but a documented scope limit, not a hidden one, if a wider problem is added later.

### D33 — Frontend verification: build/lint/typecheck/test all pass; full browser interaction against the live backend could not be verified in this environment
**Decision:** Phase 4's frontend was verified via: `npm run typecheck` (clean), `npm run lint` (clean), `npm test` (17/17 component/unit tests passing — SSE parsing including a chunk-boundary-split event, DAG frontier computation, widget tap-interaction and submitted-field-shape assertions), `npm run build` (production build succeeds), and starting the Vite dev server and confirming via `curl` that it serves the expected HTML shell and correctly transpiles `main.tsx` (HTTP 200). **What was not verified**: actually opening the app in a browser and clicking through the golden-path flow against a live backend. This sandbox has neither a browser/screenshot tool nor Docker (so no live Postgres/Redis/API to point the frontend at) — the same constraint noted for every Postgres/Redis-dependent backend test this project (flagged honestly rather than silently skipped or claimed as done).
**Why:** CLAUDE.md requires starting the dev server and using the feature in a browser before reporting UI work complete, and explicitly requires saying so plainly when that isn't possible rather than claiming success. This is that disclosure, not a workaround.
**Affects:** Phase 4 close-out. **Before treating the prototype checkpoint as fully confirmed**, Arnav (or anyone with Docker available) should run `docker compose up`, then `cd frontend && npm run dev`, and walk through: solving the canonical problem correctly step-by-step, deliberately triggering each of the four seeded bugs (B1-B4) and confirming Socratic dialogue appears, confirming turn-budget escalation shows a worked example after repeated wrong attempts, and confirming a correct retry resolves the dialogue and lets the student continue.

### D34 — Real infrastructure obtained without Docker: `pgserver` (portable Postgres) + `fakeredis`'s real TCP server, for actual end-to-end verification
**Decision:** To verify the stack "like a real user" without Docker/WSL available in this environment, real Postgres came from `pgserver` (a pip-installed, self-contained Postgres binary — no system service, no admin rights, a real `postgres.exe` process on a real TCP port) and real Redis-protocol service came from `fakeredis.TcpFakeServer` (an actual TCP listener implementing the Redis wire protocol, not the in-process `FakeAsyncRedis` used in unit tests — the app's real `redis.asyncio.Redis` client talks to it exactly as it would talk to real Redis). Both are one-off, local-only conveniences for this verification session (`.local-e2e/`, gitignored) — `docker-compose.yml`'s `postgres`/`redis` services remain the real dev/deploy path.
**Why:** The alternative was continuing to report "verified via mocks and graceful-skips" indefinitely. Running against real services immediately surfaced three genuine bugs (D35) that no amount of mocked or skipped testing could have caught — this is exactly the value "test like a real user" was asking for.
**Affects:** Nothing in the shipped app; this is a verification-session artifact, not a new project dependency (`pgserver`/`fakeredis`-as-a-server aren't imported by any application code).

### D35 — Three real bugs found and fixed only by running against real Postgres + Redis together
**Decision / findings:**
1. **Cross-event-loop asyncpg connection reuse.** `db/base.py` creates its engine/session-factory once at *module import time*, which is correct for a real deployed process (uvicorn runs one event loop for the process's whole life) but breaks under pytest-asyncio's default per-test-function event loop: a connection first used under one test's loop gets reused by a later test's *different* loop, corrupting the asyncpg connection (`InterfaceError: cannot perform operation: another operation is in progress`). Every integration test touching a route failed with this once actually run against a real DB — previously they only ever hit the Postgres-unreachable skip path, so this was invisible. **Fixed** by setting `asyncio_default_fixture_loop_scope = "session"` and `asyncio_default_test_loop_scope = "session"` in `pyproject.toml`'s pytest config, so the whole test session shares one event loop — matching production's actual one-loop-per-process reality, not working around a testing-only quirk with testing-only code.
2. **A generic round-trip test collided with real seed data.** `test_step_type_round_trips` (`tests/integration/test_migrations.py`) inserted a `("subtraction_with_borrowing", "borrow")` `StepType` row to test the ORM mapping — a real pair that CI's own migrate-then-seed-then-test order (`.github/workflows/ci.yml`) already populates by the time this test runs, violating the unique constraint. This test had literally never been run in that real order before now. **Fixed** by using synthetic (`_test_topic`/`_test_step_type`) data — the test's actual intent (does the model round-trip through Postgres) never needed a real seeded value.
3. **pytest module-collection collision.** `tests/unit/classification/test_classifier.py` and `tests/integration/test_classifier.py` share a basename with neither directory packaged (no `__init__.py`), which pytest's default (`prepend`) import mode resolves by sys.path insertion — fine when `unit` and `integration` are invoked as separate `pytest` processes (as CI does), but breaks the moment both are collected in one run (e.g. `pytest tests/`, `pytest .`, or any future CI consolidation), with "import file mismatch." **Fixed** by setting `addopts = "--import-mode=importlib"` (pytest's modern recommended mode, which resolves modules by fully-qualified path instead of sys.path/basename), rather than working around it with `__init__.py` files or forced-unique filenames.
**Why this belongs in the architecture record, not just the changelog:** all three were latent from the moment they were written (as early as Phase 1) and every single "N tests, all skipping gracefully / all passing on mocks" report across every phase was accurate *for what it tested* but could not have caught any of these — they only exist at the boundary where deterministic-but-untested-together pieces (module import timing, CI job ordering, filesystem layout) actually interact. This is the concrete argument for why "tested like a real user" was worth doing before calling the prototype checkpoint trustworthy, not just a formality.
**Affects:** `backend/pyproject.toml` (pytest config), `backend/tests/integration/test_migrations.py`. All 161 unit+golden+integration tests pass together, in one run, against real Postgres and real Redis, as of this fix.

### D36 — Two more real bugs found only by actually driving the frontend in a real browser against the live backend
**Decision / findings**, both found via a real headless-Chromium (Playwright) session clicking through the actual golden path against the live `uvicorn`+real-Postgres+real-Redis stack, not against mocks or component-test assertions alone:
1. **`SubtractColumnWidget`'s minuend-digit field couldn't represent its own real value range.** After any borrow, a column's minuend digit is legitimately 10-19 (e.g. the canonical 52-25 problem's units column becomes 12) — but the widget used `DigitPad`, which only offers single digits 0-9. A real student could never have correctly completed a `subtract_column` step following a borrow, in every seeded problem except the one with no borrow at all. Caught the moment the driver script tried to enter "12" and there was no such button. **Fixed** by switching that one field to `Stepper` (the same +/- control `BorrowWidget` already used for its own 0-19-range fields), confirmed visually in a real screenshot showing "12" correctly entered and submitted.
2. **The step-type tab never advanced past an already-completed step.** The backend's frontier deliberately keeps an already-accepted step's type nominally reachable (D11 — no exclusion, only de-prioritization). `StepWidgetSwitcher`'s tab-selection state had no way to know this and simply kept whatever tab was already active, which defaulted to the *first* type in graph order — so a student who correctly finished "Borrow" was left looking at the Borrow widget again instead of advancing to "Subtract." Caught by watching the actual rendered screenshot after a real borrow submission. **Fixed** by adding a `preferredStepType` prop (`ProblemSolver` computes it as the type of the node immediately following the most-recently-accepted step) that `StepWidgetSwitcher` adopts via a `useEffect` keyed only on that prop — advancing the active tab exactly when a new step is genuinely accepted, without fighting a user's manual tab click mid-fill-in.
**Why this belongs here, not just the changelog:** both bugs were invisible to every prior verification method used in Phase 4 — `tsc`, ESLint, and component tests that render a widget in isolation with hand-picked props all passed the whole time, because none of them exercise the *sequence* of real user actions against real backend responses where these two bugs actually live (a value the mocked widget tests never generate; a state transition the isolated-render tests never trigger). This is the frontend half of the same argument D35 makes for the backend.
**Affects:** `frontend/src/components/widgets/SubtractColumnWidget.tsx`, `frontend/src/components/StepWidgetSwitcher.tsx`, `frontend/src/components/ProblemSolver.tsx`. Both have dedicated regression tests now (`SubtractColumnWidget.test.tsx`'s 12-value case; `StepWidgetSwitcher.test.tsx`'s tab-advancement case).

---

## Implementation-phase decisions (from the approved Phase 1–4 build plan, 2026-08-13)

### D21 — Repo layout: `backend/` (Python) and `frontend/` (React/TS) as siblings from commit one; `verification/topics/<topic>/` as the per-topic extension point
**Decision:** All Python lives under `backend/src/studyhelp/`, with `frontend/` created as an empty placeholder immediately rather than added later. Within the backend, each pipeline stage gets its own package (`db/`, `schemas/`, `verification/`, `classification/`, `dialogue/`, `llm/`, `api/`, `seed/`); `classification/` and `dialogue/` exist as empty stub packages from Phase 1 even though they're not filled in until Phases 2–3. Adding a new topic to the verifier means adding a new module under `verification/topics/<topic>/` against the shared `StepVerifier` interface — never touching pipeline code.
**Why:** Avoids a painful path/CI/Docker-context restructure when Phase 4's frontend actually lands (`frontend/` already exists, already has its own place in `docker-compose.yml`'s eventual shape). Stub packages for later phases mean Phase 2/3 slot in without moving files Phase 1 code already imports from. This is the concrete mechanism behind the already-settled "adding a topic = new verifier module, not touching the pipeline" principle (`CLAUDE.md`, D1).
**Affects:** All backend code; directly followed from a Plan sub-agent's design pass grounded in `docs/technical_architecture.md` §§1–3.

### D22 — Confidence thresholds are named constants with dedicated test coverage, not implicit behavior
**Decision:** `ACCEPT_THRESHOLD=0.9` and `REJECT_THRESHOLD=0.75` are named constants in `verification/confidence.py`. Exact frontier match → valid, high confidence. Exact non-adjacent-but-graph-valid match → valid, flagged `non_adjacent_valid_match` (accepted, not silently absorbed — surfaced for review per D11). Unambiguous field mismatch scoring ≥ `REJECT_THRESHOLD` confidence-of-wrongness → invalid. Anything in the band between the two thresholds, or genuinely ambiguous → **don't interrupt** (`low_confidence_passthrough`), but still logged as an event so the threshold can be tuned from real data later.
**Why:** Makes D2's "bias toward false negatives" an actual tested code path with its own golden-suite cases, not an emergent property nobody can point to in a review. A malformed/nonexistent step type is the one exception carved out of the false-negative bias — that's a structural error, not an ambiguous math judgment, so it always rejects regardless of confidence.
**Affects:** `verification/confidence.py`, `verification/topics/subtraction_borrowing/verifier.py`, golden regression suite (dedicated pass-through test cases).

### D23 — `verify_step()`'s procedural correctness is custom graph/state-machine logic; sympy's role is narrow and explicit
**Decision:** For subtraction-with-borrowing, sympy is used for exactly two things: (a) an independent cross-check of the final arithmetic identity (`minuend - subtrahend == final_answer`) that doesn't trust the graph-walk alone, and (b) per-step arithmetic identities within a candidate node (e.g. `to_digit_after == to_digit_before + 10`). Whether the *right procedural move happened in the right place* — was a borrow needed here, did the student borrow from the correct column, does this step land on a valid DAG node — is custom Python logic (candidate search over graph nodes + per-step-type field checkers), not sympy.
**Why:** Being explicit about this split matters: sympy's arithmetic contribution for plain integer subtraction is fairly thin on its own (plain ints would mostly do), so its real value here is (i) a shared, reusable arithmetic-identity utility that later topics (fractions, LCM/HCF) will lean on far more heavily, and (ii) a second, independent check on the final answer that doesn't trust the DAG-walk as the only source of truth. Avoids the false impression that "sympy verifies subtraction-with-borrowing" when the actual procedural verification is bespoke.
**Affects:** `verification/topics/subtraction_borrowing/sympy_utils.py`, `step_checkers.py`.

### D37 — Second topic slice (`fractions_addition`) built with free-text step input, superseding D12 for this topic only
**Decision:** At the founder's explicit request (not a Phase 0 syllabus-audit pick — this bypassed the normal "propose and confirm" sequencing step described in CLAUDE.md, by direct instruction), a second topic slice was added: NCERT Class 5 fraction addition (like/unlike denominators), decomposed into `rewrite_common_denominator` → `add_numerators` → `simplify_fraction` → `write_final_answer`. The student types each step into a plain text box (one box per step, "+ Next step" advances and triggers verification) instead of using a structured math-aware widget. A new deterministic grammar (`verification/topics/fractions_addition/free_text_parser.py`) parses exactly the shapes each step type can legally take (`a/b`, `a b/c`, `a/b + c/d`, `a/b - c/d`) via regex — not a general expression evaluator, and never handed to the LLM. Anything outside the grammar fails closed as `ErrorSignal(kind="malformed")`, identically to how `pydantic.ValidationError` fails closed for structured-widget topics.
**Why:** The founder weighed the notation-ambiguity risk D12 was written to avoid against the product requirement (asked for directly: "text boxes for each step... verify when I move to next step... interrupt user there") and chose to accept a narrow, grammar-constrained parser rather than a general one. This is confirmed narrower than a full free-text math parser: it's four fixed regex shapes per step type, not `eval()` or an LLM-based interpreter, so it preserves D1's "LLM is never the arbiter of correctness" and D12's underlying worry (notation-ambiguity bugs) is addressed by rejecting anything off-grammar rather than by guessing at intent.
**Affects:** `verification/topics/fractions_addition/*` (new module), `schemas/verify.py` (`VerifyResult.parsed_fields`, D38), `frontend/src/components/FreeTextStepper.tsx` (new component), `seed/fixtures/{step_types,problems,misconception_bank,buggy_rule_library}` (fractions entries), `seed/loader.py` (`_ARITHMETIC_VALIDATORS` dict, D39).

### D38 — `VerifyResult.parsed_fields` bridges free-text topics' raw wire fields to the structured shape classification/dialogue need
**Decision:** `VerifyResult` gained an optional `parsed_fields: dict[str, Any] | None` field. Structured-widget topics leave it `None` (their `StudentStep.fields` is already the structured shape). Free-text topics populate it with whichever candidate step type's parse the verifier used — `api/routes/sessions.py` does `structured_student_fields = verify_result.parsed_fields or request.student_step.fields` once, and passes that (not the raw `{"text": ...}`) into both `classify_error()` and `handle_step_submission()`.
**Why:** Without this, the buggy-rule matcher and LLM decide/generate calls downstream would receive `{"text": "4/12"}` instead of `{"num": 4, "den": 12}` — every fraction-topic buggy-rule signature (F1/F2/F3) needs the parsed numeric fields to pattern-match at all. Considered re-parsing the raw text a second time inside the classifier instead, but that duplicates the grammar in two places and can disagree with what the verifier actually matched against; having the verifier (which already did the parse to produce its verdict) hand the result forward is a single source of truth.
**Affects:** `schemas/verify.py`, `api/routes/sessions.py`, `verification/topics/fractions_addition/verifier.py`.

### D39 — Per-topic seed-time arithmetic validation became a dispatch dict once a second topic existed
**Decision:** `seed/loader.py`'s `load_problems()` previously imported `subtraction_borrowing`'s `validate_problem_arithmetic` directly and called it unconditionally (documented at the time, D19, as a deliberate "don't front-load" simplification for a single-topic codebase). It's now `_ARITHMETIC_VALIDATORS: dict[str, Callable]`, keyed by `problem.ncert_ref.topic`, with `fractions_addition`'s own `validate_problem_arithmetic` (sympy `Rational`-based, checking common-denominator equivalence, addition arithmetic, and simplification arithmetic against the DAG) added alongside it.
**Why:** This is exactly the sequencing D19 anticipated — the dict is what "don't front-load" was deferring, not a redesign. No behavior changed for the subtraction topic.
**Affects:** `seed/loader.py`, `verification/topics/fractions_addition/sympy_utils.py`.

### D41 — Full 14-chapter syllabus + universal free-text input, founder override of D19 and D12/D32 (2026-08-15)
**Decision:** On the founder's direct instruction (same mechanism as D37's precedent — explicit, in-conversation, not a Phase 0 pick), this build covers the entire NCERT Class 5 Math-Magic syllabus (10 problems/chapter, 140 total) instead of sequencing a narrow slice, and makes free-text step input universal — including converting the existing tap-widget `subtraction_borrowing` topic — instead of keeping structured widgets as the default. Of the 14 chapters, 7 (subtraction, fractions, LCM/HCF, decimals, area/perimeter, multiplication/division, measurement) get the existing full-DAG treatment; the other 7 (Shapes & Angles, How Many Squares?, Does it Look the Same?, Patterns, Mapping, Boxes & Sketches, Smart Charts — already named as non-DAG in D20's audit) get a **light 1-2 step text-answer check** instead of a forced procedural DAG, per the founder's explicit choice among the options presented.
**Why:** D19's sequencing rationale (statistical power per error type, non-uniform verification effort across topics) and D12/D32's structured-widget rationale (notation-ambiguity avoidance, typing-friction research citations) both still hold as *defaults* — neither was wrong, and neither is silently discarded here. The founder weighed them against the product requirement he wants built now and made the call directly, exactly the override mechanism D37 already established as legitimate for this project.
**Affects:** Every topic module under `verification/topics/`, `seed/fixtures/` (140 problems), the entire frontend widget layer (D12/D32's tap widgets removed — see D43), `seed/loader.py`'s `_ARITHMETIC_VALIDATORS`/light-check dispatch.
**Supersedes:** D19 (sequencing default) for this build's scope; D12/D32 (structured-widget default) project-wide — D12/D32 remain in this file as the *reasoning that justified structured widgets in the first place*, useful if a future topic ever needs to revisit free-text vs. structured again.

### D42 — Tutor persona prompt + Groq `decide()`/`generate()` implemented and verified live against llama-3.3-70b-versatile (2026-08-15)
**Decision:** `llm/prompts.py`'s `TUTOR_PERSONA` (warm, patient, plain English, no Hindi/Indian-household code-switching — the founder's explicit choice over the alternative offered) is shared by new `DECIDE_SYSTEM_PROMPT`/`GENERATE_SYSTEM_PROMPT` constants, used by both `GroqLLMProvider.decide()` and `.generate()` (previously `NotImplementedError` stubs, now implemented against the same JSON-mode chat-completions shape `classify()` already used). `GROQ_MODEL=llama-3.3-70b-versatile` was **verified live**, not assumed — `backend/scripts/verify_groq_structured_output.py` fired one real `classify`/`decide`/`generate` call each against the actual Groq API and confirmed every response parses as valid structured output with no leaked correct-answer value. All three passed.
**Why:** CLAUDE.md's explicit "verify before relying on it" instruction for the Groq model choice (D17), and the founder's explicit persona requirement ("like a mother teaching a son" — realized as warmth/patience/Socratic-only, in plain English per his stated preference among the options offered, not literally scripted as a parent).
**Affects:** `llm/providers/groq.py`, `llm/prompts.py`, `backend/.env` (real key now present locally, gitignored, not committed), `backend/scripts/verify_groq_structured_output.py`. A real, previously-latent test-suite gap was found and fixed in the same unit of work — see D43's cross-reference in `CHANGELOG.md`'s 2026-08-15 18:00 entry: tests were silently depending on local `.env` saying `mock` rather than actually enforcing it; `tests/conftest.py` now forces it via an autouse fixture, independent of any developer's local file.
**Supersedes:** D17's "no key available yet" framing (a key now exists and is wired) and closes D25's explicitly-tracked open verification task.

### D43 — Universal free-text frontend: tap widgets removed, `FreeTextStepper` is the only step-input component, `display_label` + `GET /problems` catalog added (2026-08-15)
**Decision:** `StepWidgetSwitcher` and every structured tap widget (`DigitPad`, `ColumnPicker`, `BooleanToggle`, `Stepper`, `CompareColumnWidget`, `BorrowWidget`, `SubtractColumnWidget`, `WriteFinalAnswerWidget`) are deleted, not deprecated in place — D41 already established free-text as universal, and CLAUDE.md's own standard is to delete code once certain it's unused rather than leave it as a parallel path. `FreeTextStepper` (previously fractions-only) is now the only step-input component for every topic; it takes a `hint?: string` prop instead of a hardcoded placeholder string. `ProblemSolver.tsx` drops all topic-branching (`FREE_TEXT_TOPICS`, `isFreeTextTopic`) entirely. `StudentStep.step_type` collapses to a single fixed literal (`"free_text_step"`) since the backend's free-text verifiers already infer the actual step type from the DAG frontier by trying each reachable type's grammar against the typed text (established by `FractionsAdditionVerifier`) — the wire value was never actually read.

Two backend additions support this: (1) `PublicStepNode.hint` (sourced from that step type's `step_types.description` fixture) is what lets `FreeTextStepper` show a meaningful, topic-specific placeholder without the frontend hardcoding anything about any topic. (2) `Problem.display_label` (new required field, backfilled onto all 10 existing problem fixtures, migration `0003_problem_display_label.py`) plus a new `GET /problems` catalog endpoint (`ProblemSummaryOut` — problem id, `ncert_ref`, `display_label`, deliberately no step graph or `given`) replace `App.tsx`'s hardcoded `DEMO_PROBLEMS` array, which was explicitly flagged as a dev-only stopgap the moment 140 problems across 14 chapters made a hardcoded list impractical. `App.tsx` is now a two-level chapter → problem picker driven by the real catalog.

**A real data bug was caught and fixed while adding `display_label`, not left in place**: all 4 existing `fractions_addition` problem fixtures had `ncert_ref.chapter=7, chapter_title="How Many Squares?"` — wrong on both counts (fractions is NCERT Ch.4 "Parts and Wholes"; Ch.7 is "Can You See the Pattern?"). Corrected to `chapter=4, chapter_title="Parts and Wholes"` in the same pass, since Phase D's fraction-topic expansion depends on this metadata being right.
**Why:** Direct implementation of D41 (universal free-text) plus a practical consequence of covering the full syllabus — a hardcoded problem list and fraction-specific heading-reconstruction logic in `ProblemSolver.tsx` (`given.a_num`/`given.minuend` branching) do not scale past a couple of demo topics, and `display_label` removes that topic-specific reconstruction entirely (the heading is now just `problem.display_label`).
**Affects:** `frontend/src/components/` (widgets deleted), `frontend/src/App.tsx`, `frontend/src/components/ProblemSolver.tsx`, `frontend/src/components/FreeTextStepper.tsx`, `frontend/src/types.ts`, `frontend/src/api/client.ts`, `backend/src/studyhelp/api/routes/problems.py`, `backend/src/studyhelp/schemas/step_schema.py`, `backend/src/studyhelp/db/models/problem.py`, `backend/alembic/versions/0003_problem_display_label.py`, all 10 existing problem fixtures.
**Supersedes:** D12/D32 for the `subtraction_borrowing` topic specifically (previously the one remaining structured-widget topic) — completing D41's project-wide supersede in code, not just in decision.

### D44 — `subtraction_borrowing`'s verifier ported to free text while preserving its whole-graph, threshold-biased matching (not fractions' frontier-only, always-reject approach) (2026-08-15)
**Decision:** `verification/topics/subtraction_borrowing/free_text_parser.py` (new) defines one small regex grammar per step type (`compare_column`: `"<column> <top> < <bottom>"`/`">="`; `borrow`: `"<from_column> <before>->{after}, <to_column> <before>->{after}"` with an optional `", result <digit>"` suffix for the combined-action alt-path node; `subtract_column`: `"<column> <top> - <bottom> = <result>"`; `write_final_answer`: the bare final number, decomposed into a per-column `digits` dict by place value). `SubtractionBorrowingVerifier.verify_step()` now tries every step type's grammar against the submitted text (the `fractions_addition` pattern) instead of trusting a client-declared `step_type`.

Two things were *deliberately not* copied from the fractions verifier, because this topic's already-tested behavior depends on them: (1) candidate search still covers every node of a matched type across the **whole graph**, not just the DAG frontier — a step type like `subtract_column` legitimately recurs once per column, unlike every fractions step type appearing exactly once; (2) near-match resolution keeps the `REJECT_THRESHOLD` field-agreement passthrough bias (D22) instead of always rejecting a non-exact parse — this topic's 30-case golden suite (including the B4 stale-borrow-digit passthrough case, a deliberate documented finding) already exercises this exact threshold behavior, and porting the input mechanism must not silently change it.
**Why:** Completes D41/D43's universal free-text conversion for the one remaining structured-widget topic, without regressing this topic's already-tuned confidence behavior — verified directly: the full existing golden suite (regenerated as free text via a new `render_student_text()` inverse function, same 30 cases, same case semantics) and the fixture-arithmetic walkthrough test both pass unchanged.
**Affects:** `verification/topics/subtraction_borrowing/{free_text_parser.py (new), verifier.py, step_checkers.py (parse_student_fields removed, now dead)}`, `scripts/build_golden_cases.py`, `tests/unit/verification/test_subtraction_borrowing_{verifier,parser}.py`, `tests/unit/verification/test_problem_fixtures_walkthrough.py`, `tests/integration/{test_api,test_sessions_api}.py`.

### D45 — `fractions_addition` expanded to cover NCERT Ch.4's full scope (subtraction, comparison); package/topic name kept as-is (2026-08-15)
**Decision:** The `fractions_addition` topic now covers addition, subtraction, and comparison of like/unlike-denominator fractions — NCERT Ch.4 "Parts and Wholes"'s actual scope, not just addition. Two new step types: `subtract_numerators` (identical `{num, den}` shape to `add_numerators`, reusing its field model and free-text grammar) and `compare_fractions` (new `{left_num, left_den, op, right_num, right_den}` shape, `op` ∈ `{"<", ">", "="}`, grammar `"a/b < c/d"` etc). A comparison problem is a deliberately **shorter, 1-step DAG** (`compare_fractions` is both entry and terminal) — not every problem in a chapter needs the same procedural depth as the 4-step add/subtract chain, and forcing an artificial intermediate step onto a genuinely single-judgment task would be padding, not rigor. `sympy_utils.validate_problem_arithmetic()` now dispatches on a new `given["op"]` field (`"+"`/`"-"`/`"compare"`, defaulting to `"+"` so the original 4 fixtures need no changes) rather than assuming addition unconditionally.

The Python package (`verification/topics/fractions_addition/`) and the `topic` string itself (`"fractions_addition"`, used throughout the DB, fixtures, and this file's D37-D40 entries) were **not** renamed to something scope-neutral like `"fractions"`. This was a deliberate scope cut, not an oversight: renaming touches ~15+ files (fixture topic strings, `_ARITHMETIC_VALIDATORS` dict key, every existing ARCHITECTURE.md/CHANGELOG.md cross-reference) for a purely cosmetic gain, with real risk of missing a reference under time pressure — the `topic` string is an internal identifier, not user-facing copy (D43 already made the frontend fully topic-agnostic, so no UI text depends on this name either).
**Why:** Direct implementation of the founder's full-syllabus scope (D41) applied to the fractions chapter specifically — 10 problems requires more than one operation to be a faithful "10 questions covering the chapter," and NCERT Ch.4 genuinely covers all three of these skills, not just addition.
**Affects:** `verification/topics/fractions_addition/{step_checkers,free_text_parser,sympy_utils,verifier}.py`, `classification/rule_matcher.py` (2 new matchers: F4 subtract-across, F5 compares-numerators-only — both dynamically covered by the existing cross-matrix test), `dialogue/leakage_filter.py` + `dialogue/orchestrator.py::_protected_values()` (widened to also protect `compare_fractions`' non-numeric `op` answer — see D46), 6 new problem fixtures (`fractions-sub-001..003`, `fractions-cmp-001..002`, plus one more addition problem `fractions-add-005`), expanded misconception bank / buggy-rule library (9 entries total, up from 3).

### D46 — Leakage filter widened to protect non-numeric answers (comparison symbols), not just numbers (2026-08-15)
**Decision:** `dialogue/leakage_filter.py::contains_leakage()`'s `protected_values` parameter widened from `list[int]` to `list[int | str]` — numeric values still matched via the existing bare-number regex; string values matched by direct substring containment. `dialogue/orchestrator.py::_protected_values()` now also includes a step's `op` field when it's a comparison symbol (`"<"`/`">"`/`"="`), never when it's `"+"`/`"-"` (an addition/subtraction problem's operation is already visible to the student in the problem statement — not secret; only a comparison's *result* is the actual answer).
**Why:** D45 introduced `compare_fractions`, the first step type in the codebase whose correct answer is a symbol, not a number — the existing filter physically could not have caught a generated message that stated the comparison directly (e.g. "so 1/4 < 1/6"), since it only ever scanned for protected integers. Substring matching for a 1-2 character comparison symbol is safe here specifically because generate() messages are short, plain-English prose per the persona prompt (D42) — a bare `<`/`>` appearing in such a message is already atypical, not a common false-positive source the way it might be in richer text.
**Affects:** `dialogue/leakage_filter.py`, `dialogue/orchestrator.py`, `tests/unit/dialogue/test_leakage_filter.py` (1 new leaky + 1 new safe case).

### D47 — LCM/HCF topic slice; buggy-rule matcher interface limitation found and worked around (2026-08-15)
**Decision:** New `lcm_hcf` topic (NCERT Ch.6, "Be My Multiple, I'll Be Your Factor"), built by a delegated agent against the exact `fractions_addition` pattern (free-text, frontier-restricted, always-reject-on-non-exact-match per D40's rationale). Two step types: `find_common_values` (comma-separated integers, **always returned sorted ascending by the parser** regardless of typed order, so plain `==` comparison stays robust without needing list-order-independent logic) and `write_final_answer` (bare integer). 10 problems (5 HCF, 5 LCM).

**A real interface limitation was found and resolved, not papered over**: the originally-planned buggy rules ("computes HCF when LCM was asked, or vice versa") turned out to be undetectable through `match_buggy_rule(step_type, correct_fields, student_fields)`'s actual signature — a single step's `correct_fields` for `write_final_answer` is just `{"value": N}`, with no access to the problem's `a`/`b` needed to know what "the other operation's answer" would even be. The matcher interface is deliberately scoped to a single (correct, student) field pair (rule_matcher.py's own docstring: "without needing broader graph context") — this bug idea needed cross-field problem context the interface doesn't carry, and wasn't a bug in the interface itself. Redesigned to two bugs genuinely checkable from `find_common_values`'s list data alone: **LH1** (list shifted by one — skips the smallest common value, e.g. correct `[12,24,36]` → student `[24,36,48]`) and **LH2** (includes one extra value that divides only one of the two numbers, not both). Both verified to fire correctly and not cross-fire via the existing dynamic cross-matrix test.
**Why:** Direct implementation of D41 (full-syllabus expansion) for the LCM/HCF chapter. The interface-limitation finding is worth recording for future topic slices: **a candidate buggy rule must be checkable from one step's (correct, student) field pair alone** — if the bug's signature needs another step's or the problem's own context, it needs a different step's fields as the check target (as LH1/LH2 do), not a redesign of the matcher interface itself.
**Affects:** `verification/topics/lcm_hcf/*` (new), `classification/rule_matcher.py` (+2 matchers), `seed/loader.py`, `verification/__init__.py`, `seed/fixtures/{step_types,misconception_bank,buggy_rule_library}/lcm_hcf.json`, `seed/fixtures/problems/ch6_lcm_hcf/` (10 problems), 3 new test files.
**Note on citation grounding:** per D20's own finding, this project's literature survey doesn't specifically cover LCM/HCF misconceptions — both bank entries' `source` fields say so honestly ("topic-authored; no direct literature-survey citation") rather than inventing one, matching this project's existing convention for topics with weaker academic grounding than subtraction's DEBUGGY/repair-theory lineage.

### D48 — Decimals topic slice; decimals represented as integer hundredths, never floats (2026-08-15)
**Decision:** New `decimals` topic (NCERT Ch.10, "Tenths and Hundredths"), built against the established free-text pattern. Every decimal is represented internally as an integer count of hundredths (e.g. 3.40 → 340) throughout `given`, `expected_state`, and the parser — `sympy.Rational` is used only for the narrow, independent seed-time/live arithmetic cross-check (D23's pattern), never as the primary representation. 3-step DAG: `align_place_value` (student restates both numbers to 2 decimal places) → `compute_result` → `write_final_answer` (reuses `compute_result`'s exact parser/grammar, since both share the identical `{"result_hundredths": int}` shape — no duplicated parsing logic). 10 problems, 5 addition/5 subtraction, deliberately including mixed-decimal-place pairs (e.g. one number to 1 decimal place, the other to 2) and whole-number operands.
**Why:** Direct implementation of D41 for the decimals chapter. Representing decimals as integer hundredths (rather than Python `float`) sidesteps binary floating-point representation error entirely for a domain that never needs more than 2 decimal places at this grade level — the same "don't let a general-purpose numeric type introduce a correctness risk the domain doesn't need" reasoning that led every other topic to avoid `eval()`/general expression evaluation.
**Affects:** `verification/topics/decimals/*` (new), `classification/rule_matcher.py` (+2 matchers: DEC1 tenths-written-as-hundredths i.e. missing zero-pad, DEC2 decimal-point-shifted-by-a-power-of-10), `seed/loader.py`, `verification/__init__.py`, `seed/fixtures/{step_types,misconception_bank,buggy_rule_library}/decimals.json`, `seed/fixtures/problems/ch10_decimals/` (10 problems), 3 new test files. Both buggy rules were designed up front to be checkable from a single step's own field pair (DEC1 from `align_place_value`'s own two fields, DEC2 from `compute_result`'s own field), applying the lesson D47 recorded about the matcher interface's scope.
**Note on citation grounding:** same honest-sourcing convention as D47 — this chapter isn't specifically covered by the literature survey either; both bank entries say so directly rather than inventing a citation.

### D49 — Area/perimeter topic slice; uniform grammar across shapes via `length`/`width` regardless of square-ness (2026-08-15)
**Decision:** New `area_perimeter` topic (NCERT Ch.11, "Area and its Boundary"), built directly (not delegated — the prior fork attempt for this topic returned with zero file changes after ~36s, so this topic was built in-session against the established pattern instead of re-delegating). A square problem is represented with `given.width == given.length` — the parser only ever sees `(step_type, text)`, never `given`, so it can't special-case shape; keeping the field names uniform (`length`/`width` for both shapes) means one grammar serves both instead of shape-conditional parsing logic. **Deliberately a 2-step DAG** (`compute_area` or `compute_perimeter`, whichever `given.measure` calls for → `write_final_answer`) — shorter than the 3-4 step topics, same precedent as fractions' comparison problems (D45): a single-formula-application problem doesn't need artificial intermediate steps to justify "full DAG" treatment. A problem's graph contains only ONE of `compute_area`/`compute_perimeter`, never both.
**Why:** Direct implementation of D41 for the area/perimeter chapter. Grammar: `compute_area` = `"<L> x <W> = <result>"`; `compute_perimeter` = `"2 x (<L> + <W>) = <result>"` — deliberately different literal shapes (not just a different step-type label on the same grammar) so a student's free text is inherently shape-specific and mismatches parse-fail rather than silently landing in the wrong bucket.
**Affects:** `verification/topics/area_perimeter/*` (new), `classification/rule_matcher.py` (+2 matchers, both designed from the outset to be checkable from a single step's own field pair per D47's lesson: AP1 formula confusion — result matches the *other* formula applied to the student's own length/width; AP2 forgot-times-two on perimeter), `seed/loader.py`, `verification/__init__.py`, `seed/fixtures/{step_types,misconception_bank,buggy_rule_library}/area_perimeter.json`, `seed/fixtures/problems/ch11_area_perimeter/` (10 problems: 3 rectangle-area, 3 rectangle-perimeter, 2 square-area, 2 square-perimeter), 3 new test files.
**Note on citation grounding:** same honest-sourcing convention as D47/D48 — this chapter isn't specifically covered by the literature survey; both bank entries say so directly.

### D50 — Multiplication/division topic slice; scope fixed to 2-digit x 1-digit and exact-division only (2026-08-15)
**Decision:** New `multiplication_division` topic (NCERT Ch.13, "Ways to Multiply and Divide") — the richest DAG in the syllabus per D20's original audit. Built directly, not delegated (same reason as D49). Scope deliberately fixed to **2-digit × 1-digit multiplication with carrying** and **2-digit ÷ 1-digit exact division (no remainder)** — `validate_problem_arithmetic()` raises if a fixture falls outside this range. This keeps a uniform 3-step DAG depth across every problem in the topic (`multiply_units` → `multiply_tens` → `write_final_answer`, or `divide_tens` → `divide_units` → `write_final_answer`) rather than branching DAG shape by digit count (3-digit multiplicands, multi-remainder long division) — a scope cut made explicitly, matching this project's stated preference for "ship the proven shape, expand digit range later" over building conditional DAG-shape logic that no other topic needs yet.

The carry/remainder-carrying steps require the student to **state the carry-in / dividend-group explicitly** as part of their submitted text (`"3 x 6 + 2 = 20"`, not just `"3 x 6 = 18"`) — this is what makes the two seeded bugs (forgetting to carry; dropping the remainder when bringing down a digit) checkable at all, since the interruption has to happen at the moment the carry/remainder itself is wrong, not just at the final answer.
**Why:** Direct implementation of D41. The digit-range scope cut avoids the conditional-DAG-shape complexity a fully general "any digit count" version would need, for a chapter where the pedagogical point (carrying in multiplication, bringing-down in division) is already fully demonstrated at 2-digit × 1-digit / 2-digit ÷ 1-digit.
**Affects:** `verification/topics/multiplication_division/*` (new), `classification/rule_matcher.py` (+2 matchers: MD1 forgot-carry, MD2 misplaced-remainder, both checkable from a single step's own field pair per D47's lesson), `seed/loader.py`, `verification/__init__.py`, `seed/fixtures/{step_types,misconception_bank,buggy_rule_library}/multiplication_division.json`, `seed/fixtures/problems/ch13_multiplication_division/` (10 problems: 5 multiplication, 5 division), 3 new test files.
**Note on citation grounding:** same honest-sourcing convention as D47-D49.

### D51 — Measurement topic slice; `given` carries authoritative `direction`/`factor` fields directly, no unit-name lookup table (2026-08-15)
**Decision:** New `measurement` topic (NCERT Ch.14, "How Big? How Heavy?" — length/weight/volume unit conversion), completing Phase E's 5-topic set. Built directly (same reasoning as D49/D50). 3-step DAG: `identify_conversion_factor` (student states direction + factor, e.g. `"x1000"`) → `convert_units` → `write_final_answer`. `given` carries `from_unit`/`to_unit`/`category` for display purposes plus **authoritative `direction`/`factor` fields directly** (rather than deriving them at validation time from a `from_unit`→`to_unit` lookup table) — the seed author states the conversion facts explicitly per problem, the same way every other topic's `given` already carries exactly what its validator needs rather than requiring the validator to know unit-name semantics.
**Why:** Direct implementation of D41, completing the 5-topic Phase E scope. Avoiding a unit-lookup table keeps the topic's validation logic as simple as every other topic's (a direct field comparison), and a wrong `direction`/`factor` pair is still caught by the seed-time sympy cross-check against `final_answer` regardless of whether it was authored by hand or derived from a table — so the simpler approach loses no safety.
**Affects:** `verification/topics/measurement/*` (new), `classification/rule_matcher.py` (+2 matchers: ME1 wrong-direction — right factor, multiplies instead of divides or vice versa; ME2 wrong-factor — right direction, confuses 10/100/1000 — both checkable from a single step's own field pair per D47's lesson), `seed/loader.py`, `verification/__init__.py`, `seed/fixtures/{step_types,misconception_bank,buggy_rule_library}/measurement.json`, `seed/fixtures/problems/ch14_measurement/` (10 problems: 4 length, 3 weight, 3 volume, mixed multiply/divide directions), 3 new test files.
**Note on citation grounding:** same honest-sourcing convention as D47-D50.
**Phase E now complete**: 5 new full-DAG topics (LCM/HCF, decimals, area/perimeter, multiplication/division, measurement) built against the established free-text pattern, alongside the 2 pre-existing topics (subtraction, fractions) — 7 full-DAG topics total, matching the plan's chapter → treatment map.

### D40 — Fraction verifier's near-match confidence doesn't reuse subtraction's `REJECT_THRESHOLD` ratio
**Decision:** Subtraction's near-match resolution uses `REJECT_THRESHOLD` (0.75) against a field-agreement ratio (matched/total fields) — below it, the verifier passes the step through as valid rather than risk a false accusation (D2's false-negative bias). The fractions verifier does not reuse this: every fraction step type has only 2-5 fields, so a single wrong value already swings agreement to ~0.6-0.8, which would silently let exactly the seeded misconceptions (F1 no-common-denominator, F2 add-across, F3 forgot-to-simplify) pass through unflagged — defeating the point of seeding them. Instead: `evaluated` only ever contains candidates whose text already parsed cleanly into that step type's exact grammar (shape-level ambiguity is handled separately, one level up, as `ErrorSignal(kind="malformed")`), so a non-exact value match at that point is unambiguous, not low-confidence noise — the fractions verifier always rejects it.
**Why:** D2's false-negative bias exists to protect against wrongly telling a correct child they're wrong under genuine ambiguity. Once the text has already matched a step type's exact grammar, there's no such ambiguity left to protect against — the shape question and the value question are cleanly separated for this topic in a way they aren't for subtraction's flat multi-field digit comparison. Caught by writing this topic's own tests: the ported threshold-based logic let the F1 and F3 example bugs pass as "valid" in a first pass.
**Affects:** `verification/topics/fractions_addition/verifier.py::_resolve_near_match`. `verification/confidence.py`'s `REJECT_THRESHOLD`/`NON_ADJACENT_MATCH_CONFIDENCE` remain unchanged and still govern the subtraction topic.

### D52 — A confirmed buggy-rule match overrides `REJECT_THRESHOLD`'s low-confidence passthrough (2026-08-18)
**Decision:** D40 already flagged the exact risk this closes: subtraction's `REJECT_THRESHOLD`-gated field-agreement passthrough can let a real, known misconception through silently, because the fuzzy agreement ratio and "is this a genuine error" are different questions. Confirmed live: submitting the textbook B1 (`smaller-from-larger`) borrow-bug — a case the buggy-rule library exists specifically to catch — produced `is_valid=True, note="low_confidence_passthrough"` with zero feedback to the child, because `api/routes/sessions.py` only ever called `classify_error()` (which runs the deterministic rule matcher first) inside the `is_valid == False` branch. The rule matcher never even got a chance to look at the case it was built for. Fixed without touching D2/D22's threshold itself: `_pipeline_events()` now also attempts classification whenever the verdict is a passthrough field-mismatch (`is_passthrough_mismatch`), and if that classification resolves via `source == "rule"` (a deterministic, exact signature match — never the fuzzy LLM path), a dialogue-only copy of the verdict (`effective_verify_result`) is flipped to `is_valid=False` before reaching `handle_step_submission()`. The raw "verdict" SSE event already streamed to the client stays the verifier's honest, unmodified signal — only the *dialogue* decision changes.
**Why:** The false-negative bias (D2) is meant to protect against wrongly interrupting a child under genuine ambiguity. A confirmed buggy-rule signature match isn't ambiguous — it's exact, deterministic pattern matching, a fundamentally different (and more trustworthy) kind of confidence than a raw field-agreement ratio. Gating rule-matching *behind* the fuzzy threshold, rather than letting it run independently, meant the more precise signal was never consulted for exactly the passthrough cases where it mattered most. A genuinely ambiguous passthrough with no rule match (e.g. B4's deliberate stale-borrow-digit case, D22) still passes through silently, unchanged.
**Affects:** `api/routes/sessions.py::_pipeline_events`. No change to `verification/confidence.py`, `subtraction_borrowing/verifier.py`, or any other topic's verifier — this is purely a pipeline-wiring fix at the classification/dialogue boundary, not a verifier-confidence change.

### D53 — SSE pipeline degrades gracefully on an LLM-stage failure instead of crashing the stream (2026-08-18)
**Decision:** `classify_error()`'s LLM fallback and `handle_step_submission()`'s decide/generate calls can raise (provider outage, invalid model, rate limit) — confirmed live by pointing `GROQ_MODEL` at a nonexistent model: the exception propagated unhandled through the SSE generator, and the connection died mid-stream with no `error` frame, right after a real verdict had already streamed. The verifier's verdict (D1: the LLM is never the arbiter of correctness) was never at risk, but the child-facing half of the pipeline just silently broke. Fixed by wrapping the classification/dialogue stage of `_pipeline_events()` in a broad `try/except`: on failure, log the exception, yield one `message_chunk` + `turn_complete` pair carrying a safe, generic "having trouble thinking, try again" message, and commit the already-logged `step_submitted`/`verdict` events before returning — the research/observability data for this step submission is preserved even when the LLM stage fails outright.
**Why:** D14's turn-budget graceful-fallback principle (worked example on exhaustion) implicitly assumed the LLM stage *runs*, just runs out of turns — it didn't cover the LLM stage failing to run at all. An infra failure deserves the same "never leave the child stuck with a silently broken input box" treatment as turn-budget exhaustion, just with a generic message instead of a worked example (no `correct_fields`/`decision` context is guaranteed to exist at the point of failure).
**Affects:** `api/routes/sessions.py::_pipeline_events` (new `_LLM_UNAVAILABLE_MESSAGE`, try/except wrapping the classify+dialogue stage). No change to `dialogue/orchestrator.py`'s own turn-budget escalation path, which is unaffected and still produces a real worked example when it *does* run.

### D54 — `GROQ_MODEL` updated to `openai/gpt-oss-120b`; `llama-3.3-70b-versatile` decommissioned on this key (2026-08-18)
**Decision:** D42 verified `llama-3.3-70b-versatile` live on 2026-08-15; by this date the same key's `/models` roster no longer includes it (or any other `llama-3.x` chat model) — Groq's hosted model lineup moved on. Queried the live roster directly (`client.models.list()`) rather than guessing, picked `openai/gpt-oss-120b` (the largest available general-purpose chat model, excluding the audio/STT/TTS/prompt-guard-only entries also on the roster), and re-ran `scripts/verify_groq_structured_output.py` end to end — classify/decide/generate all pass, no leaked answer values, matching D42's original verification bar exactly.
**Why:** CLAUDE.md/D17/D25 require verifying structured-output reliability directly, never assuming a model "still works" — this is that same discipline applied to a provider-side model deprecation, not a one-time check. A Groq-hosted-model roster is not a stable dependency; whichever model is configured should be re-verified whenever it stops responding, not silently left broken.
**Affects:** `backend/.env` (`GROQ_MODEL`, gitignored, not committed — this decision is what a future setup should replicate, not a file diff to review). No code change; `scripts/verify_groq_structured_output.py` needed no modification to verify the new model.

### D55 — Seed loader reads fixture JSON as UTF-8 explicitly, not the platform default (2026-08-18)
**Decision:** `seed/loader.py::_load_json` called `path.read_text()` with no `encoding=` argument. On Windows, `Path.read_text()`'s default encoding is the process's locale encoding (cp1252 in this environment), not UTF-8 — every fixture JSON file is authored and saved as UTF-8, so any non-ASCII character (the `−` minus sign in `display_label`s like `"52 − 25 (single borrow)"`) got silently mis-decoded on load and stored corrupted in Postgres (`52 â€' 25` reaching the browser). Fixed with `path.read_text(encoding="utf-8")`.
**Why:** A one-line platform-dependent default silently corrupting non-ASCII text is exactly the kind of bug that's invisible in CI/Linux dev environments and only surfaces on Windows — worth naming explicitly here so it doesn't quietly reappear the next time a file-reading helper is added anywhere in this codebase. Fixed at the source (the loader) rather than downstream (e.g. re-encoding in the API layer), since the corruption happens at read time and every downstream consumer (DB, API, frontend) was otherwise correct.
**Affects:** `seed/loader.py::_load_json`. Required a full DB wipe/reseed (`alembic downgrade base && alembic upgrade head && python scripts/seed_db.py`) to clear already-corrupted rows — the fix only prevents new corruption, it doesn't repair existing rows.

### D56 — Gate-rejected dialogue retries carry concrete feedback and non-zero temperature, not a repeat of the same prompt (2026-08-18)
**Decision:** `dialogue/orchestrator.py`'s regeneration loop (D8/D9's leakage/readability gates, `MAX_GATE_REGENERATION_ATTEMPTS = 2`) called `llm_client.generate()` with the exact same `GenerateRequest` on every attempt. Confirmed live: a shapes_angles dialogue turn generated a message scoring 5.36 on Flesch-Kincaid (ceiling 5.0), got rejected, and regenerated — at `temperature=0` (used everywhere for determinism) with an unchanged prompt, the Groq provider reliably reproduced the *identical* text three times running, burning the entire retry budget on one guaranteed-repeat draft before falling back to the generic canned message. Fixed two ways together: (1) `GenerateRequest` gained an optional `regeneration_feedback: str | None` field; the orchestrator now sets it to a concrete, gate-specific instruction ("you leaked the answer, ask a question instead" / "too complex, use shorter simpler words") after each rejection, and `GENERATE_SYSTEM_PROMPT` gained a rule telling the model to treat this as a mandatory-rewrite signal, not just more context; (2) `GroqLLMProvider.generate()` now uses `temperature=0.6` (up from 0) whenever `regeneration_feedback` is set, so even a retry that doesn't fully act on the feedback still has a real chance at different phrasing. Attempt 0 (the common case) is untouched — still `temperature=0`, still no feedback field.
**Why:** A regeneration loop is only as useful as its ability to produce something different from what was just rejected. At `temperature=0`, an unchanged prompt is not a retry mechanism at all — it's a deterministic guarantee of the same rejection, three times, at three times the latency and Groq cost, for zero behavioral benefit over failing once. Both parts matter together: feedback alone could still be ignored by the model; temperature alone would vary phrasing without addressing *why* it was rejected.
**Affects:** `llm/client.py` (`GenerateRequest.regeneration_feedback`), `llm/providers/groq.py::generate/_chat_json` (temperature threading), `llm/prompts.py` (`GENERATE_SYSTEM_PROMPT` rule 7), `dialogue/orchestrator.py` (retry loop tracks and passes feedback per rejection reason). `llm/providers/mock.py` unaffected — the mock is deterministic by design regardless of this field.

### D57 — Leakage filter's `_protected_values()` had no coverage at all for word-answer step types (2026-08-18)
**Decision:** `dialogue/orchestrator.py::_protected_values()` extracts "the answer" from `correct_fields` via a fixed list of numeric-ish keys (`result_digit`, `value`, `num`, `den`, etc.) plus a special case for the fractions `op` symbol. The 7 light-check topics (D47 Phase F: shapes_angles, how_many_squares, symmetry, patterns, mapping, boxes_sketches, smart_charts — plus `patterns`' two step types specifically) all use `expected_state = {"answer": <word or number>}`, a key `_protected_values()` never checked. Confirmed live: a shapes_angles dialogue turn's generated message freely used the word "acute" mid-question with nothing to catch it, because `_protected_values({"answer": "acute"})` silently returned `[]` — the leakage filter had zero protected values to check the message against for roughly a third of the full syllabus (70 of 140 problems) by problem count. Fixed by adding an `answer` extraction (string values only, same treatment as `op`) to `_protected_values()`. While fixing this, also made `contains_leakage()`'s string-value matching case-insensitive (`value.lower() in message.lower()`) — a bare word like "acute" is far more likely to appear capitalized at a sentence boundary than a comparison symbol ever was, and the original case-sensitive check would have missed exactly that case.
**Why:** This is a leakage-filter *coverage* gap, not a logic bug in the matching itself — `contains_leakage()` always worked correctly for whatever it was given, but Phase F added a whole new answer shape (`{"answer": <str>}`) without extending the one function responsible for knowing what counts as "the answer" for a given step. CLAUDE.md's leakage-filter requirement is topic-agnostic by design specifically so a new topic doesn't need pipeline changes — this was the one spot where a new topic's answer *shape* (word vs. number) did need one, and it was missed until Phase F's topics were actually exercised end-to-end with a real LLM.
**Affects:** `dialogue/orchestrator.py::_protected_values` (+answer extraction), `dialogue/leakage_filter.py::contains_leakage` (case-insensitive string matching). New regression cases added to `tests/unit/dialogue/test_leakage_filter.py` (word-answer leaky/safe cases, including a case-variant) and a direct `tests/unit/dialogue/test_orchestrator.py::test_protected_values_covers_light_check_word_answers`.

### D58 — Phase F complete: all 7 light-check topics registered; `boxes_sketches`/`smart_charts` authored from scratch; full 140-problem/14-chapter coverage (2026-08-18)
**Decision:** Found Phase F half-finished and uncommitted: `verification/topics/_light_check/base.py` (the shared `LightCheckVerifier` + `validate_light_check_problem`) existed, and 5 of the 7 light-check topics (shapes_angles, how_many_squares, symmetry, patterns, mapping) had full `step_types`/`misconception_bank`/`problems` (10 each) fixtures authored — but none of the 7 were registered in `verification/__init__.py`'s registry, none were wired into `seed/loader.py`'s `_ARITHMETIC_VALIDATORS`-equivalent dispatch (so `validate_light_check_problem` never actually ran at seed time), 2 of the 7 topics (`boxes_sketches`/Ch.9, `smart_charts`/Ch.12) had `step_types`/`misconception_bank` entries but zero authored problems, and 2 buggy-rule matchers added for shapes_angles/symmetry (`SA1`, `SYM1`) had a wrong `applies_to` value (the generic `"answer"` instead of each topic's actual topic-specific step-type name, e.g. `"shapes_angles_answer"` — exactly the cross-topic-collision `_light_check/base.py`'s own docstring warned a shared step-type name would cause) and so never matched anything, confirmed failing their own self-test. All of this closed in one pass: registered all 7 `LightCheckVerifier(topic=...)` instances; added all 7 light-check topics to the loader's validator dispatch; fixed both matchers' `applies_to`; authored 10 problems each for `boxes_sketches` (cube/cuboid/triangular-prism/square-pyramid face/edge/vertex counts) and `smart_charts` (pictograph-scale and bar-graph-reading problems, self-contained in text since there's no image-rendering pipeline) matching the existing 5 topics' one-step, single-`answer`-field pattern; updated the 4 stale hardcoded-count test assertions (`test_loader.py` x3, `test_seed_loader.py` x1) to the real post-Phase-F totals (34 step_types, 140 problems, 26 misconceptions, 21 buggy rules).
**Why:** Directly requested: "make it completely working prototype for all topics covered." The full NCERT Class 5 syllabus is 14 chapters; 7 already had full DAG-based verifiers (subtraction, fractions, LCM/HCF, decimals, area/perimeter, multiplication/division, measurement — Phase E), and the other 7 (D47's "light-check" family: recognition/visual/interpretive tasks, not linear checkable procedures) needed the already-designed shared verifier actually wired in and the two missing topics actually authored, not redesigned — the pattern was already right, it just wasn't finished or connected.
**Affects:** `verification/__init__.py` (+7 registrations), `seed/loader.py` (+7 validator-dispatch entries), `classification/rule_matcher.py` (2-line `applies_to` fix), `seed/fixtures/problems/ch9_boxes_sketches/` (10 new), `seed/fixtures/problems/ch12_smart_charts/` (10 new), `tests/unit/seed/test_loader.py` (3 count/set updates), `tests/integration/test_seed_loader.py` (1 count update). All 400 backend tests passing, ruff/mypy clean, frontend `tsc`/`eslint`/`vitest` clean, and manually verified end-to-end in a real browser across all 14 chapters (catalog loads all 140 problems; a sample of newly-registered/newly-authored topics — symmetry, boxes_sketches, smart_charts — driven through a full wrong-then-correct cycle with real Groq dialogue and zero console errors).

### D59 — `verify_step()` searches every reachable DAG node, not just the immediate frontier, for all 7 heavy (DAG) topics (2026-08-23)
**Decision:** Only `subtraction_borrowing/verifier.py` (Phase 1's original topic) ever searched the whole graph for an exact match; the 6 topics built afterward on its documented pattern (`area_perimeter`, `decimals`, `fractions_addition`, `lcm_hcf`, `measurement`, `multiplication_division`) all restricted candidate search to `_frontier()` — the immediate `.next` set — and rejected (or returned "no reachable next step") anything else. `fractions_addition/verifier.py` even carried an explicit comment defending this as deliberate, to stop a stray *grammar* match on a later step's shape from being silently accepted. Confirmed as a real bug: a student who jumps straight to the correct final answer, skipping intermediate steps the DAG still permits, was flagged wrong (and, downstream, the orchestrator's `problem_is_complete` check in `api/routes/sessions.py` never fires, so the problem never ends — the UI keeps demanding the skipped steps). Fixed by adding `Problem.reachable_step_ids()` (`schemas/step_schema.py`, a forward BFS closure over `.next` from the current frontier) and widening all 6 topics' candidate search to that reachable set: an exact match against the immediate frontier is still a clean accept (confidence 1.0); an exact match further along is accepted too but surfaced at `NON_ADJACENT_MATCH_CONFIDENCE` with `non_adjacent_valid_match`, identical to `subtraction_borrowing`'s existing tiering.

Three more-specific issues surfaced by exercising this against the real fixture set, fixed alongside it: (a) two reachable nodes can legitimately share the same expected value (e.g. a `simplify_fraction` step whose correct output equals the final answer) — `_resolve_exact_match`/`_resolve_near_match` now prefer a frontier match first, then an actually-terminal (`next == []`) match, before falling back to the first candidate found, so a value that both completes the problem and happens to satisfy an earlier node reads as "the student finished," and a near-miss reads as "wrong at the step the student is actually on," not an arbitrary pick between coincidentally-equal candidates (applied to `subtraction_borrowing` too, for consistency, though its whole-graph search made the risk latent there rather than exercised); (b) `fractions_addition`'s `write_final_answer` grammar (`free_text_parser.py::parse_final_answer`) always reduces to lowest terms by design (so "3/2" and "1 1/2" compare equal there) — under the widened search this let an *unsimplified* submission at an earlier step (e.g. "4/6" typed at `simplify_fraction`) silently reduce into a false "skipped to the end" match, masking exactly the "forgot to simplify" error the buggy-rule library exists to catch; fixed with a `reduce=False` literal-parse mode used only when evaluating `write_final_answer` as a non-frontier candidate, so a non-adjacent match still requires the *literal* submitted value to already equal the reduced final answer, not a value that only matches after reduction.

`_light_check`'s shared verifier was deliberately left alone: every light-check problem is 1-2 steps, so its frontier and reachable set already coincide — there's no further-along node to skip to.
**Why:** Reported directly (Bug 1/Bug 3 of a 4-bug batch): "student skips ahead, enters final answer early → flagged wrong instead of valid further-along path" and "Problem schema forces filling every predefined step even after early [completion]." The DAG-not-list schema (D11) and the non-adjacent-match confidence tier (D22) already had the right primitives for this — `subtraction_borrowing` proved the pattern works — the 6 newer topics just never inherited the full-reachability search, likely because each was built by mirroring the *previous* topic's file rather than the original's, and frontier-only search looks correct until specifically tested against a skip-ahead submission.
**Affects:** `schemas/step_schema.py` (`Problem.reachable_step_ids`), all 7 heavy topics' `verifier.py` (reachable-set search + frontier/terminal tie-breaking), `fractions_addition/free_text_parser.py` (`parse_final_answer(reduce=...)`). New regression tests: `tests/unit/verification/test_decimals_verifier.py`, `test_multiplication_division_verifier.py`, `test_fractions_addition_verifier.py` (direct-final-answer-from-the-start cases, terminal-node assertions). No change needed to `api/routes/sessions.py`'s `problem_is_complete` check or the frontend's `solved` detection (`ProblemSolver.tsx`) — both already derive correctly from `matched_step_id`/`next == []` once the verifier reports the right node.

### D60 — Decide/generate register switches to a fixed, per-topic concrete analogy after 2 consecutive wrong attempts on the same step; explanation depth now matches error severity instead of a flat 2-3-sentence cap (2026-08-23)
**Decision:** Two related explanation-quality problems, reported together (Bug 2): (1) `GENERATE_SYSTEM_PROMPT` capped every message at "two to three sentences at most" regardless of error type, so a genuine conceptual gap got the same terse nudge as a careless slip — too vague to actually re-teach anything; (2) `DialogueState.consecutive_errors_on_this_step` was already tracked but never left `dialogue/orchestrator.py` — `DecideRequest`/`GenerateRequest` only ever received `turn_number` (total dialogue turns shown, which can lag the true repeat count under `AFTER_NTH_REPEAT` timing), so there was no way for a repeated identical mistake to change the tutor's approach at all.

Fixed both together: `GENERATE_SYSTEM_PROMPT` rule 3 now scales message length/depth to `error_type` (careless: 1-2 sentences; procedural/conceptual: ~4-6 sentences that name the concept, walk a small demonstration example using *different* numbers from the problem — explicitly allowed under rule 1 as non-leakage — and only then ask the child to apply the idea), while rule 4 keeps the Class-5 readability ceiling in force regardless of length. `DecideRequest`/`GenerateRequest` gained `repeat_count: int` (the real `consecutive_errors_on_this_step` value, threaded straight from the orchestrator rather than re-derived) and `analogy_hint: str | None`. `dialogue/orchestrator.py` looks up the hint deterministically from a new small, hand-authored library (`llm/analogies.py`, one entry per heavy topic — fractions→pizza slices, subtraction-with-borrowing→trading coins, multiplication/division→equal groups, etc.) once `repeat_count >= REGISTER_SWITCH_REPEAT_THRESHOLD` (2) and passes the same hint to both calls; `GENERATE_SYSTEM_PROMPT` rule 8 makes using the given analogy (never inventing a different one) mandatory at that point. The library is deliberately not LLM-invented per turn — see its docstring — both because an ad hoc analogy is unpredictable and because a numeral used for analogy flavor could coincidentally equal the current problem's own protected answer digit and trip the leakage filter for an unrelated reason; every entry is therefore written with no bare digits and kept short/simple enough to individually clear the readability gate once wrapped (`tests/unit/llm/test_analogies.py` pins both constraints). `llm/providers/mock.py` (the only provider actually exercised without a Groq key) implements the same branching deterministically: careless → short canned nudge, procedural/conceptual → a longer concrete re-teach message, `repeat_count >= 2` with a hint → the analogy reframe — confirmed live against the real dev app (mock provider, `subtraction_with_borrowing`) via a scripted Playwright walkthrough: two identical wrong submissions at the same step produced first a short generic nudge, then a message opening with the trading-coins analogy verbatim from the library.
**Why:** Reported directly: explanations were "too short/vague/generic" and needed to "re-teach the concept behind specific misconception" while staying at Class 5 reading level; and a student stuck on the same mistake needed the register to shift from abstract/numeric to a concrete real-world analogy matched to the topic, driven by "repeat-count at this step," from a small maintained library rather than invented per turn.
**Affects:** `llm/prompts.py` (`DECIDE_SYSTEM_PROMPT`/`GENERATE_SYSTEM_PROMPT` rules), `llm/client.py` (`DecideRequest.repeat_count`/`analogy_hint`, `GenerateRequest.repeat_count`/`analogy_hint`), `llm/providers/groq.py` (serializes the new fields), `llm/providers/mock.py` (deterministic branching), `llm/analogies.py` (new), `dialogue/orchestrator.py` (`REGISTER_SWITCH_REPEAT_THRESHOLD`, hint lookup, threading into both calls). New tests: `tests/unit/llm/test_analogies.py`, `tests/unit/dialogue/test_orchestrator.py::test_repeated_error_on_same_step_switches_to_concrete_analogy`.

### D61 — Dialogue UI order now matches the real event sequence: each step block is immediately followed by the tutor messages that responded to it (2026-08-23)
**Decision:** `ProblemSolver.tsx` rendered `<FreeTextStepper>` (every locked step plus the active one) and then a single `<ChatPanel>` below it holding *every* tutor message from the whole session, in one flat list — so the page read as "all steps, then all explanations," not the actual step → explanation → retry → next-step sequence a student experienced. Fixed by giving each `ChatMessage` a `stepIndex` (the count of already-accepted steps at the moment the wrong submission that produced it was sent — stable, since a wrong submission never advances `acceptedStepIds`), grouping messages by that index in `ProblemSolver.tsx`, and moving rendering into `FreeTextStepper.tsx`: each locked step block, then that step's messages (if any), repeated in order, then the active step block and its own in-progress messages last. `ChatPanel` itself is unchanged (still a dumb list-of-bubbles renderer) — it's now called once per step block instead of once for the whole page.
**Why:** Reported directly (Bug 4): "Currently: all steps top, all explanations bottom... Change to step block → (if wrong) explanation block directly below → next retry/step block below → repeat. Order matches actual event sequence, not grouped by type."
**Affects:** `frontend/src/components/ChatPanel.tsx` (`ChatMessage.stepIndex`), `frontend/src/components/FreeTextStepper.tsx` (owns per-step message rendering; `messagesByStepIndex`/`isThinking` props, both optional so existing callers/tests are unaffected), `frontend/src/components/ProblemSolver.tsx` (captures `stepIndex` at submission time, groups via `useMemo`, no longer renders a standalone trailing `ChatPanel`), `frontend/src/index.css` (`.free-text-step-block` grouping). New test: `frontend/src/components/FreeTextStepper.test.tsx`'s block-order case. Confirmed live via the same scripted Playwright walkthrough as D60 — each explanation rendered directly under the step attempt it responded to, and a subsequent locked step appeared below the explanation, not regrouped to the end.

### D62 — Turn-budget worked-example message rewritten as a warm, sentence-by-sentence walkthrough instead of a raw field dump (2026-08-23)
**Decision:** `_worked_example_message()` (the one deliberate leakage-filter exception, D14) joined every `correct_fields` entry into a single dense clause — `"column is units, minuend_digit is 12, subtrahend_digit is 5, result_digit is 7"` — which read like a debug log at exactly the moment (turn-budget exhausted) the child most needs patience, undermining the "attentive parent" persona (CLAUDE.md). Fixed with a small deterministic per-field humanizer (`_humanize_worked_example_field`): common field names shared across most topics' `step_checkers.py` models (`column`, `borrow_needed`, `minuend_digit`, `subtrahend_digit`, `to_digit_after`, `result_digit`/`value`/`answer`, `op`) get a natural short sentence; any unrecognized field name (a topic this wasn't specifically tuned for) still falls back to a plain `"the {label} here is {value}"` clause, so no topic can ever break this path. The message itself is now an intro ("You've worked hard on this one, so let's finish it together, one part at a time.") + one short sentence per field + a closing encouragement, rather than one comma-joined clause. Still fully deterministic (no LLM call, no gate applies — same as before), but individually verified to clear the Class-5 readability ceiling anyway across every topic's typical field shapes.
**Why:** Directly requested (open-ended review finding #1, signed off): "rewrite `_worked_example_message()`... so the turn-budget fallback reads like a patient explanation of *why*, not a raw field dump."
**Affects:** `dialogue/orchestrator.py` (`_humanize_worked_example_field`, `_worked_example_message`). `tests/unit/dialogue/test_orchestrator.py::test_turn_budget_exhausted_escalates_with_worked_example` updated to match the new phrasing and assert the warm framing is present.

### D63 — Register-switch-to-analogy broadened to a session-scoped (topic, misconception) counter, alongside the existing per-step counter (2026-08-23)
**Decision:** `REGISTER_SWITCH_REPEAT_THRESHOLD` (D60) only ever counted consecutive wrong attempts at one exact step within one problem — a student who is generally shaky on a concept but whose errors happen to land on different steps, or recur in a later problem, never triggered the analogy switch. Added `DialogueStateStore.increment_topic_weakness(session_id, topic, misconception_key)` (`dialogue/state.py`): a simple Redis `INCR`+`EXPIRE` counter keyed by `weak_concept:{session_id}:{topic}:{misconception_key}`, incremented once per classified error (identified by `classification.misconception_id or classification.bug_code`; a fully novel/unclassified error has nothing concrete to accumulate against and is skipped) regardless of which step or problem it landed on. `dialogue/orchestrator.py`'s `analogy_hint` now switches on `consecutive >= REGISTER_SWITCH_REPEAT_THRESHOLD (2) OR topic_repeat_count >= TOPIC_REGISTER_SWITCH_THRESHOLD (3)` — one higher than the same-step threshold, since this signal is noisier (two unrelated slips on two different problems could otherwise trip it as fast as two genuinely-repeated attempts at one step). Fixed a real bug this surfaced: `llm/providers/mock.py`'s and `GENERATE_SYSTEM_PROMPT` rule 8's analogy branch both re-checked `repeat_count >= 2` on top of `analogy_hint` being present — harmless before (analogy_hint was previously *only* ever set when that was already true) but actively wrong once `analogy_hint` could be set via the topic-broadened path with `consecutive` still at 1; both now key off `analogy_hint`'s mere presence, since the orchestrator has already applied whichever threshold qualified before setting it.

Ephemeral by design, consistent with the existing per-step `DialogueState`: never explicitly reset (only expires via the same TTL), and recomputable from the Postgres event log's classification events if ever lost — Redis remains active-cache-only (ARCHITECTURE.md), Postgres remains the source of truth.
**Why:** Directly requested (open-ended review finding #2, signed off): "a student who's generally shaky on a topic/misconception (not just stuck on one specific step) also triggers the switch... track repeat-errors per (session, topic, misconception)... keep it consistent with the existing DialogueState/Redis-cache design."
**Affects:** `dialogue/state.py` (`DialogueStateStore.increment_topic_weakness`), `dialogue/orchestrator.py` (`TOPIC_REGISTER_SWITCH_THRESHOLD`, weakness lookup folded into `analogy_hint`), `llm/providers/mock.py`, `llm/prompts.py` (rule 8 wording). New tests: `test_topic_weakness_across_different_steps_and_problems_triggers_analogy_switch`, `test_topic_weakness_not_tracked_for_unclassified_novel_errors`.

### D64 — One post-resolution "why does that work?" concept-check message after fixing a mid-problem error (2026-08-23)
**Decision:** Resolving an `AwaitingRetry` error dialogue (`was_awaiting_retry` branch) previously returned `message=None` and let the problem silently continue — the arithmetic got re-verified, but nothing ever asked the student to consolidate the concept behind the fix. Added `_generate_concept_check_message()`: builds a `DecideResponse` directly in application code (deliberately skipping a real `decide()` call — decide-then-generate, D7, exists to ground remediation in a real error + misconception, and there is no error left to diagnose here, the same reasoning that already makes `_worked_example_message()` a deterministic non-LLM exception for a different case) instructing `generate()` to warmly acknowledge the fix in one clause and ask exactly one genuine "why does that work?" question, then runs it through the exact same leakage-filter/readability-gate regeneration loop as every other generated message (`GenerateRequest.is_concept_check=True`; `GENERATE_SYSTEM_PROMPT` rule 9; falls back to a safe canned message if every gated attempt is rejected, exactly like the main explaining path). The shared attempt/regeneration loop itself was factored out of the main explaining path into `_run_gated_generate()` so both call sites — the normal error-explaining turn and this new concept-check turn — share one implementation of D8/D9's gates rather than duplicating the loop.

Deliberately scoped to real mid-problem error recovery only: a submission that was correct on the first try — including a clean skip-ahead straight to the final answer (Bug3, D59) — never had an `existing` `AwaitingRetry` dialogue in the first place and takes the unchanged, message-less `no_action` path. This also means the check has no effect on Bug3's stop-at-early-completion behavior: the frontend's `solved` detection is driven entirely by the verdict event's `matched_step_id`/`next == []`, not by the dialogue orchestrator's event type, and is emitted before `turn_complete` regardless of whether a concept-check message accompanies the resolution.
**Why:** Directly requested (open-ended review finding #3, signed off): "after a student's retry is verified correct and resolves an error dialogue... add one follow-up 'why does that work?' turn before letting the problem move on." Explicitly scoped to mid-problem error recovery per the sign-off's own framing, not blanket-added to every correct submission.
**Affects:** `dialogue/orchestrator.py` (`_run_gated_generate` extracted, `_generate_concept_check_message`, RESOLVED branch), `llm/client.py` (`GenerateRequest.is_concept_check`), `llm/providers/groq.py` (serializes the field), `llm/providers/mock.py` (branches on it first), `llm/prompts.py` (rule 9). New tests: `test_resolved_dialogue_includes_a_post_correct_concept_check_message`, `test_clean_first_try_correct_answer_has_no_concept_check_message`. Confirmed live via a scripted Playwright walkthrough against the running mock-backed app: the concept-check message rendered directly beneath the just-corrected step, with the next step's input box still available immediately below it.

### D65 — Light-check verifier gets the same reachable-set widening as the 6 heavy DAG topics; `patterns`' step hints sharpened (2026-08-23)
**Decision:** Live manual testing (user-reported Issue B) found `patterns` (Ch.7) step 1 ("2, 4, 6, 8, ..." → common difference) flagged wrong when the student typed "10" — the correct *next term*, a step-2 answer. Root cause: `patterns` is the one light-check topic whose problems are a genuine 2-step DAG (`patterns_common_difference` -> `patterns_next_term`); D59's reachable-set fix only ever touched the 6 heavy topics' `verifier.py` files, not `_light_check/base.py`, which every light-check topic (including `patterns`) shares — D59's own text wrongly assumed every light-check problem was 1 step, so frontier==reachable trivially; `patterns` is the exception. Fixed identically to D59: `_light_check/base.py` now searches `Problem.reachable_step_ids()`, not just the immediate frontier, with the same frontier/terminal tie-breaking and `NON_ADJACENT_MATCH_CONFIDENCE` tiering. Also sharpened both `patterns` step-type hint descriptions (`seed/fixtures/step_types/patterns.json`) to state the expected format directly ("Common difference: how much bigger is each number than the one before it? Type just that one number.") rather than a looser restated question.
**Why:** Reported directly (Issue B): "does this topic's verifier... do the same global-DAG-search-across-node-types fix as subtraction_borrowing, or is this topic still frontier/type-only matching" — confirmed the latter, plus "the step's hint/placeholder text... doesn't make the expected format clear."
**Affects:** `verification/topics/_light_check/base.py`, `seed/fixtures/step_types/patterns.json`. New test file `tests/unit/verification/test_light_check_verifier.py` (4 cases, including the exact live-reported scenario). Confirmed live in a browser screenshot and in the broad sweep (`docs/e2e_test_report.md`).

### D66 — `generate()` is told the exact leakage-protected values explicitly, not left to infer them from `correct_step` (2026-08-23)
**Decision:** Live manual testing (Issue A) found fractions_addition falling back to the generic `_FALLBACK_MESSAGE` after a second wrong attempt. Root-caused against the *real* Groq provider (mock's static templates contain no digits and can't reproduce this): `GENERATE_SYSTEM_PROMPT` rule 1 (added last round, D60-adjacent, for Bug2's "use a demo example with different numbers") lets the model pick small illustrative demo numbers without knowing which numbers in `correct_step` are secret vs. visible input — confirmed live, a fractions "1/4 + 1/6" problem (protected values `[3, 12, 2, 12]`) got a rejected draft that used "1/2 + 1/3" as its demo, the bare "3" colliding by coincidence with the problem's own protected numerator. All 3 gate-regeneration attempts failed the same way (2 leakage, 1 readability, confirmed via new structured logging — rejected-draft text and the exact protected values are now logged alongside `dialogue_leakage_filter_rejected`/`dialogue_readability_gate_rejected`, previously bare "rejected" lines with no content). Fixed by adding `GenerateRequest.protected_values` — the exact same list `dialogue/orchestrator.py::_protected_values()` already computes for the gate check itself, now also threaded into the request the model sees, on every attempt (not just after a rejection) — and rewriting rule 1 to tell the model explicitly to check demo numbers against that list, plus restating the exact values (not just a generic "don't leak" instruction) in the leakage regeneration feedback.
**Why:** Reported directly (Issue A), with an explicit instruction not to weaken the leakage filter's real purpose. This fix strengthens generation guidance instead — the filter itself (`contains_leakage()`) is unchanged, still exactly as strict; the model just now has the same information the gate already uses to check it, rather than needing to infer a narrower "secret" subset from the full `correct_step` dict (which mixes protected output fields with non-secret visible-input fields).
**Affects:** `llm/client.py` (`GenerateRequest.protected_values`), `llm/providers/groq.py` (serializes it), `llm/prompts.py` (rule 1 rewrite), `dialogue/orchestrator.py` (threads it at both call sites, restates it in leakage regeneration feedback, adds rejected-draft/grade logging to `_run_gated_generate`). New tests: `test_generate_request_carries_the_exact_gate_protected_values`, `test_leaked_demo_number_is_rejected_and_retry_recovers` (both use a fake capturing `LLMClient`, since `MockLLMProvider`'s static templates can't exercise this path at all — noted explicitly in the new tests' docstrings).

### D67 — Post-correct concept-check message reframed from a question to a reflective aside; visually distinguished in the UI (2026-08-23)
**Decision:** D64's concept-check message asked a direct question ("why does that work?"), but there is no input path for a reply — `FreeTextStepper` is wired to the next real DAG step, not a freeform response, and per CLAUDE.md a freeform reply couldn't be graded by the deterministic pipeline anyway. Live manual testing (Issue C) found the student stuck looking at an apparently-unanswerable question. Judged this as a straightforward copy + UI-affordance fix, not a new architecture decision — no freeform-answer input was added (would need to relitigate "the LLM is never the sole arbiter of correctness" for grading it, and the founder's report explicitly ruled that out). Fixed by rephrasing the message as a reflective aside ("take a moment to think about why that works, then let's move on") in `GENERATE_SYSTEM_PROMPT` rule 9, the mock provider, and the deterministic fallback — explicitly telling the model there is no input box for a reply, so a direct question is never appropriate here — and by giving the frontend a visible way to distinguish this message from a normal explanation: `ChatMessage.isReflection` (set by `ProblemSolver.tsx` when a `turn_complete` event's `dialogue_event` is `"resolved"`), rendered by `ChatPanel.tsx` with a dashed border, italic text, and a 💭 marker (`.chat-message.reflection`, `index.css`) instead of the normal solid tutor-bubble style.
**Why:** Reported directly (Issue C), with explicit instructions not to wire up freeform grading and to flag rather than guess if this needed a real architecture decision — judged that it didn't.
**Affects:** `llm/prompts.py` (rule 9 rewrite), `llm/providers/mock.py`, `dialogue/orchestrator.py` (`_CONCEPT_CHECK_FALLBACK_MESSAGE`, `_generate_concept_check_message`'s `DecideResponse`), `frontend/src/components/ChatPanel.tsx` (`ChatMessage.isReflection`, `.reflection` rendering), `frontend/src/components/ProblemSolver.tsx` (tags the message on `dialogue_event === "resolved"`), `frontend/src/index.css`. `tests/unit/dialogue/test_orchestrator.py`'s concept-check test updated to assert the message contains no "?". Confirmed live in a browser screenshot: the message renders as a clearly distinct aside, with the next step's input box already active.

### D68 — Broad E2E sweep across all 14 topics; found and deferred a real bug (light-check "solved" state never fires) rather than expanding scope again (2026-08-23)
**Decision:** After D65-D67, ran a scripted sweep (5 scenarios x 14 topics) against the live SSE API, reusing each topic's own already-verified fixture-render logic (`tests/unit/verification/test_*_fixtures_walkthrough.py`) to derive correct-text sequences, plus two targeted Playwright screenshots. All 3 fixes confirmed holding broadly (clean runs, wrong→correct with a reflective concept-check, repeated-error analogy switches, skip-ahead-to-final landing on the terminal node — all pass across every topic that has the relevant feature). The `patterns` skip-ahead screenshot incidentally surfaced a real, unrelated bug: `ProblemSolver.tsx`'s `solved` state is hardcoded to `node.type === "write_final_answer"`, a type name only the 7 heavy DAG topics use — every light-check topic's terminal node uses a topic-specific type name instead, so `solved` never fires for any of the 7 light-check chapters, leaving a phantom always-open step box after the problem is actually finished. Deliberately NOT fixed in this round — out of Issue A/B/C's named scope, and D65-D67 already went through one open-ended-findings cycle; recorded instead as the top-priority finding in `docs/e2e_test_report.md` for explicit sign-off before touching it.
**Why:** Directly requested: "do a real end-to-end manual-style test pass... Capture what you find... a prioritized list of further issues found (even ones you don't fix now)." Declining to fix the newly-found bug without sign-off follows the same discipline the rest of this branch's work has followed (CLAUDE.md's phase-boundary review process; the founder's explicit "stop for review" instruction on this task).
**Affects:** Nothing code-side (a test/report-only pass). New file `docs/e2e_test_report.md`.

### D69 — Frontend "solved" detection keyed off terminal-ness, not a hardcoded type string (2026-08-23)
**Decision:** Fixed exactly as D68 diagnosed and deferred: `ProblemSolver.tsx`'s `solved` `useEffect` now checks `node.next.length === 0` on the matched accepted node, dropping the `node.type === "write_final_answer"` condition entirely — that type string was only ever true for the 7 heavy DAG topics, so every light-check topic (terminal type names like `patterns_next_term`, `shapes_angles_answer`) never reached `solved`, leaving a phantom, permanently-open step box after the student actually finished. Now mirrors the backend's own `problem_is_complete` check (`api/routes/sessions.py`), which was never coupled to a type name in the first place.
**Why:** Directly requested (finding 1, signed off): "key off `next.length === 0` on the matched terminal node instead of the hardcoded `write_final_answer` type string, mirroring backend's `problem_is_complete` check."
**Affects:** `frontend/src/components/ProblemSolver.tsx`. Confirmed live in a browser for both a 1-step (`shapes_angles`) and 2-step (`patterns`) light-check problem — both now show "Solved! Great work." with no phantom input box. No new frontend unit test added (the existing `FreeTextStepper.test.tsx` cases pass `solved` as a prop directly and don't exercise this detection logic; this is UI wiring, verified live per this project's established pattern for frontend fixes in this file).

### D70 — Analogy library extended to all 7 light-check topics; caught and fixed two new leakage collisions from the light-check answer vocabulary being words, not just numbers (2026-08-23)
**Decision:** Added `llm/analogies.py` entries for `patterns`, `shapes_angles`, `how_many_squares`, `symmetry`, `mapping`, `boxes_sketches`, `smart_charts` — the 7 topics D60 originally left out. Doing so surfaced a new class of bug the 7 heavy-topic entries never could have hit: a heavy topic's protected values are always numbers (D60's "no bare digits" constraint already guards against those), but several light-check topics' protected values are *words* from a small closed vocabulary (`shapes_angles`: acute/right/obtuse/straight/reflex; `symmetry`: numeric lines-of-symmetry counts, but also yes/no answers on some problems). Confirmed live: a first draft of the `shapes_angles` analogy named "acute"/"right"/"obtuse" directly to explain the concept, and got rejected by the leakage filter on exactly the seeded problem whose real answer was "acute" — structurally the same failure mode as D66's Issue A (a demo/explanation that happens to restate a protected value), just triggered by vocabulary instead of arithmetic. Fixed by rewriting the analogy to describe the angle-classification concept structurally (a clock's two hands making a narrower or wider corner) without ever naming a category label. A second, subtler instance was caught by a new test *before* it reached a live screenshot: the draft `symmetry` analogy's word "nothing" contains the substring "no", and some symmetry problems have a literal answer of "no" — `contains_leakage()` does plain substring matching (D8's deterministic, non-contextual-by-design check), so "nothing" would have falsely collided. Reworded to avoid the substring entirely.

Added a permanent regression test, `test_no_light_check_analogy_collides_with_that_topics_own_answer_words` (`tests/unit/llm/test_analogies.py`), that reads every light-check topic's actual seeded `expected_state.answer` values from its fixture files and checks the topic's analogy text against every one of them using the exact same check `contains_leakage()` applies — this is a standing guard against a future analogy edit reintroducing this class of bug, not just a one-time fix for these two.
**Why:** Directly requested (finding 2, signed off): "Add analogy-library entries for the 7 light-check topics... short, concrete, topic-grounded analogies matching the style of the existing 7." The two collisions were caught while implementing the request, not independently reported — fixed within the same round per this branch's established practice of fixing what's directly in scope of a requested change, rather than deferred as new backlog items.
**Affects:** `llm/analogies.py` (+7 entries, `get_analogy`'s docstring updated — no longer any topic without an entry), `tests/unit/llm/test_analogies.py` (updated `test_get_analogy_returns_none_for_unknown_topic`/`test_every_analogy_is_registered_and_non_empty` for 14 entries, new collision-regression test). Confirmed live in the browser: `shapes_angles`' second identical wrong attempt now switches to the clock analogy with no fallback (screenshotted both before and after the fix).

### D71 — Mock provider's procedural/conceptual message now varies by topic and hint level, not a single fixed string (2026-08-23)
**Decision:** Added `GenerateRequest.topic` (mirrors `DecideRequest.topic` — the real `GENERATE_SYSTEM_PROMPT` doesn't need it, since the model already has `correct_step` for grounding, but `llm/providers/mock.py` needs *something* to vary on), threaded from `dialogue/orchestrator.py` at both call sites (the main explaining turn and `_generate_concept_check_message`) and serialized in `llm/providers/groq.py` for consistency with every other request field. `MockLLMProvider.generate()`'s non-analogy procedural/conceptual branch now looks up a short topic-grounded focus phrase (`_TOPIC_FOCUS`, e.g. "how the parts fit together" for fractions) and combines it with 3 different sentence structures keyed by `hint_level` — the same variation mechanism the "careless" branch already used, extended to this branch too.
**Why:** Directly requested (finding 3, signed off): "vary phrasing by topic/step similar to how the careless branch already varies by hint_level, so mock-only testing isn't misleadingly identical across topics." Confirmed live: the e2e sweep's raw output now shows genuinely different first-attempt text per topic, where round 1's sweep showed several topics sharing byte-identical text.
**Affects:** `llm/client.py` (`GenerateRequest.topic`), `dialogue/orchestrator.py` (threads it at both call sites), `llm/providers/groq.py` (serializes it), `llm/providers/mock.py` (`_TOPIC_FOCUS`, `_DEFAULT_FOCUS`, hint-level-keyed messages). New tests: `test_procedural_message_varies_by_topic`, `test_procedural_message_varies_by_hint_level`, `test_procedural_message_falls_back_for_unknown_topic` (`tests/unit/llm/test_mock_provider.py`).

### D72 — Confidence/agreement values rounded at construction to eliminate float-precision display noise (2026-08-23)
**Decision:** All 7 DAG topics' `step_checkers.py::compare_to_expected()` now compute `agreement = round(matched / total, 4) if total else 1.0` instead of the bare division; the 6 topics whose `verifier.py` derives a near-match `confidence` via `1.0 - agreement` now round that result too (`round(1.0 - agreement, 4)`) — rounding `agreement` alone doesn't prevent the subtraction itself from reintroducing float noise (`1.0 - 0.8` is `0.19999999999999996` in Python regardless of how the `0.8` was produced). `subtraction_borrowing` uses `agreement` directly as `confidence` with no subtraction, so it never displayed the artifact, but was rounded at the source anyway for consistency, in case a future change there ever does derive a value from it.
**Why:** Directly requested (finding 4, signed off): "round confidence/agreement values at construction... to avoid float-precision noise... purely cosmetic, no behavior change." Confirmed cosmetic-only: `REJECT_THRESHOLD`/`ACCEPT_THRESHOLD` comparisons are unaffected by 4-decimal rounding at the values these topics' fields naturally produce (simple fractions like 3/4, 4/5, 2/3), and the full test suite (golden + unit) passes unchanged.
**Affects:** `verification/topics/{area_perimeter,decimals,fractions_addition,lcm_hcf,measurement,multiplication_division,subtraction_borrowing}/step_checkers.py`, and `verifier.py` for the first 6 of those. No test changes needed — existing assertions use `pytest.approx` or exact thresholds unaffected by 4-decimal rounding. Confirmed in the re-swept e2e report: every confidence value observed is now a clean short decimal (`0.2`, `0.3333`, `0.5`, `0.75`, `0.85`, `1.0`).

### D73 — `generate()` given explicit `step_type`/`given` context, and the 3 mixed-operation topics' analogy split by step family, so explanations stop drifting to the wrong operation (2026-08-23)
**Decision:** `area_perimeter`, `multiplication_division`, and `lcm_hcf` each cover two genuinely distinct operations under one topic string (area vs. perimeter; multiply vs. divide; LCM vs. HCF). Until now, `decide()` received `step_type` but `generate()` — the call that actually writes the child-facing text — never did; it had to infer which operation a step performed purely from `correct_step`'s bare field names. Confirmed live against real Groq (`area-perimeter-001`, "Area of a 6x4 rectangle"): the model's explanation drifted into "adding up a total" (addition/perimeter-flavored language) for a pure multiplication/area step, and its repeat-attempt analogy — sourced from `llm/analogies.py`'s single topic-wide `area_perimeter` entry — talked about both walking the garden's edge (perimeter) and covering it with tiles (area) for a step that was only ever about area. Fixed at the source: added `dialogue/step_family.py::resolve_step_family()` (resolves which operation a step belongs to from `step_type` directly where the name already disambiguates, e.g. `compute_area`/`compute_perimeter`/`multiply_units`/`divide_tens`; falls back to the problem's own `given` discriminator field — `given.measure`, `given.op` — for a shared terminal step type like `write_final_answer` that doesn't say which by itself); added `GenerateRequest.step_type`/`given` (and `DecideRequest.given`) so the model has a direct, unambiguous anchor instead of relying on inference from field names alone; added an explicit `GENERATE_SYSTEM_PROMPT` rule requiring the model to identify the exact operation from `step_type`/`given` and never describe, question, or build a demo around a different one; and split `llm/analogies.py`'s three conflated topic-wide entries into `STEP_FAMILY_ANALOGIES`, keyed by `(topic, step_family)` (`get_analogy()` now takes an optional `step_family` and falls back to the old topic-wide entry when it's `None` or unresolved — every other topic, or a step whose family can't be determined). `MockLLMProvider`'s procedural/conceptual focus phrase was similarly split (`_STEP_FAMILY_FOCUS`, falling back to `_TOPIC_FOCUS`) so mock-only testing shows the same distinction.
**Why:** Reported live: "this does not make sense... i want you to test all the questions given, and not hardcode for any specific question, improve the whole system." The root cause was genuinely systemic (a data gap in what `generate()` receives, and an analogy library too coarse-grained for topics that aren't actually one continuous idea), not a one-off prompt tweak for this specific problem — fixing it generalizes to every problem in the three mixed topics, verified by a new test (`test_resolve_step_family_matches_the_real_seeded_problems`) that checks `resolve_step_family()` against every seeded problem's actual step graph, not just the one reported.
**Affects:** New `dialogue/step_family.py`. `llm/client.py` (`GenerateRequest.step_type`/`given`, `DecideRequest.given`). `llm/prompts.py` (new grounding rule in both `DECIDE_SYSTEM_PROMPT` and `GENERATE_SYSTEM_PROMPT`). `llm/providers/groq.py` (serializes the new fields). `llm/analogies.py` (`STEP_FAMILY_ANALOGIES`, `get_analogy(topic, step_family=None)`). `llm/providers/mock.py` (`_STEP_FAMILY_FOCUS`). `dialogue/orchestrator.py` (resolves `step_family`, threads `given` through both call sites). `api/routes/sessions.py` (passes `given=problem.given` into `handle_step_submission`). Confirmed live against real Groq: re-running the exact reported scenario now stays on-operation for both turns, and the repeat-attempt analogy is area-only (no perimeter language). New tests in `tests/unit/llm/test_analogies.py` (9 new: step-family entry presence, precedence over topic-wide, fallback, the area/perimeter non-conflation check, digit/readability checks, cross-check against real fixtures) and `tests/unit/dialogue/test_orchestrator.py` (3 new: area- and perimeter-specific analogy selection, `GenerateRequest` actually carrying `step_type`/`given`).

### D74 — Leakage filter's protected-field key list had silent gaps: several topics' real answer-output fields were never protected at all (2026-08-23)
**Decision:** While root-causing D73 live, the request log showed `'protected_values': []` for `area_perimeter`'s `compute_area` step — `_protected_values()`'s hardcoded key list (`result_digit`, `value`, `to_digit_after`, `num`, `den`, `left_num`/`left_den`/`right_num`/`right_den`, `op`, `answer`, `digits`) had never included `result` (area_perimeter's actual answer field for `compute_area`/`compute_perimeter`), meaning the leakage filter had zero protected values — and so could never reject anything — for that step type. Auditing all 7 heavy-DAG topics' `step_checkers.py` field models against the list found the same gap repeated for `decimals` (`result_hundredths`, used by BOTH `compute_result` and `write_final_answer`), `multiplication_division` (`product`, `quotient_digit`, `remainder`, `carry_in`), and `subtraction_borrowing` (`from_digit_after`, `combined_result_digit` — `to_digit_after` was already covered, but its sibling wasn't), plus `measurement`'s `factor` and a `direction` value ("x"/"/") with no non-numeric-answer handling at all (only `op`'s `<`/`>`/`=` had one). Added all of them. Moved the key lists out of `dialogue/orchestrator.py` into a new shared `protected_fields.py` (`PROTECTED_INT_KEYS`, `PROTECTED_STR_VALUES_BY_KEY`) — not because D74 alone needed it, but because D75 (below) needed the exact same classification for an independent leak, and one canonical list is safer than two independently-maintained ones drifting apart. Added a systemic regression test, `test_every_topics_answer_fields_are_protected`, that introspects every one of the 7 topics' actual Pydantic field models and fails if any `int`/`str`-typed field isn't explicitly classified as either protected or a known-safe visible input — a future topic's new answer field can no longer silently repeat this gap; it fails CI instead.
**Why:** This gate is the one CLAUDE.md calls non-negotiable ("every generated message passes two deterministic gates"), and it had been silently inert for a meaningful fraction of the syllabus since those topics were first built — not found by design review, but by accident, because one specific Bug D trace happened to log an empty list. The systemic test exists specifically so the next such gap is caught by CI, not by a founder noticing an empty array in a log line.
**Affects:** New `protected_fields.py` (moved from `dialogue/orchestrator.py`, which now imports from it). `api/routes/problems.py` (also imports it — see D75). `tests/unit/dialogue/test_orchestrator.py` (new `test_every_topics_answer_fields_are_protected` plus its `_VISIBLE_INPUT_FIELDS`/`_SPECIALLY_HANDLED_FIELDS` allowlists, updated import path). Confirmed live against real Groq: the same D73 trace that showed `protected_values: []` now shows `protected_values: [24]` for the exact same request.

### D75 — Public `/problems/{id}` endpoint was leaking a step's answer directly through `given`, independent of any LLM path (2026-08-23)
**Decision:** Auditing every topic's `given` dict against its own `expected_state` shapes (prompted by D74's test) found `measurement`'s `given` includes `direction`/`factor` — which are the EXACT `expected_state` of that problem's own first step (`identify_conversion_factor`). `api/routes/problems.py::get_problem_public()` was passing `problem.given` straight through into `PublicProblem`, a response shape this same file's own docstring already says must never expose `expected_state` — but `given` itself was never checked for accidentally duplicating one. Every measurement problem shipped the answer to its own first step in this endpoint's plain JSON, readable from the browser's network tab before the student attempts anything, with zero LLM or dialogue-turn involvement — a strictly worse bug than a generated-message leak. Fixed with `_public_given()`: redacts a `given` key only when its value is IDENTICAL to that same key's value in one of the problem's own steps' `expected_state`, using `protected_fields.py`'s classification (D74) to decide which keys are candidates at all. Deliberately NOT a blanket "drop every key named in `PROTECTED_INT_KEYS`" — `given.value` (e.g. "3" in "3 km to m") is genuine, non-secret input under the same key name that means "the answer" inside `write_final_answer.value`; blanket redaction would have silently stripped real, needed input for every topic whose `given` happens to reuse a protected key name for legitimate input.
**Why:** Same non-negotiable-leakage-filter reasoning as D74, but for a structural leak the dialogue-message leakage filter can't touch at all — `contains_leakage()` only ever runs against LLM-generated text, never against the raw problem-catalog payload. Found via full-system audit ("test all the questions... improve the whole system"), not from a specific reported symptom — the founder never mentioned this one.
**Affects:** `api/routes/problems.py` (`_public_given()`, `PublicProblem.given` construction now calls it). New integration test `test_public_problem_endpoint_redacts_given_fields_that_duplicate_a_step_answer` (`tests/integration/test_api.py`) confirms both the redaction (`direction`/`factor` absent, `"1000"`/`"3000"` absent from the raw response body) and that `given.value` still comes through unredacted. Confirmed against real Postgres (integration test, not mocked).

### D76 — Leakage filter's string matching moved from plain substring to word-boundary matching for alphabetic protected values (2026-08-23)
**Decision:** A new full-syllabus dialogue sweep (`test_dialogue_sweep_all_topics.py`, testing every problem's first-wrong-step scenario, not just 1-2 per topic) found `symmetry-008`/`symmetry-010` (real answer `"no"`) rejecting the mock provider's harmless "What do you **no**tice?" on every regeneration attempt and falling back to the generic canned message — `contains_leakage()`'s string-value check was plain substring containment (`value.lower() in message.lower()`), and "no" is a substring of "notice". The exact same underlying weakness D70 already found once (the analogy word "nothing" colliding with a "no" answer via the same substring mechanism) — this is a second, independently-discovered instance of the same bug class, caught only because this round tested every problem instead of a sample. Fixed the mechanism itself rather than patching another individual collision: a purely-alphabetic protected string value is now matched on a word boundary (`\bvalue\b`), so "no" matches "No, that's wrong" but not "notice". A non-alphabetic string value (the comparison symbols `<`/`>`/`=`) keeps plain substring matching — word-boundary regex doesn't apply cleanly to symbol characters, and a bare comparison symbol colliding with unrelated prose was never the observed failure mode.
**Why:** Same non-negotiable-leakage-filter reasoning as D74/D75, but this one is a false-positive direction (over-rejecting safe messages, not under-protecting real answers) — still a correctness bug (CLAUDE.md: "bias toward false negatives over false positives," which applies to the VERIFIER's correctness judgment; the leakage filter over-triggering has a different cost — a perfectly safe message gets needlessly discarded, degrading explanation quality exactly the way this whole round's live reports complained about). Fixing the mechanism once (word-boundary matching) closes the whole bug class instead of requiring per-instance analogy-text tweaks every time a short common word happens to be a real answer.
**Affects:** `dialogue/leakage_filter.py::contains_leakage()`. No test regressions — the existing `test_leakage_filter.py` suite and `test_analogies.py`'s D70 collision-regression test both still pass unchanged (word-boundary matching is a strict narrowing of what previously matched, and every existing passing case used either a true whole-word occurrence or a symbol). Confirmed fixed: the two previously-failing sweep cases now pass.

### D77 — Diagram/visual-aid feature across all 14 topics, built as one pure-function renderer per topic keyed off `Problem.given` only (2026-08-23)
**Decision:** Added `frontend/src/diagrams/` — a `DiagramRenderer` per topic (`(given: Record<string, unknown>) => JSX.Element | null`), registered in a `topic -> renderer` lookup table (`getDiagramRenderer()`), rendered by a new `DiagramPanel` component wired into `ProblemSolver.tsx` right below the problem's title. Every renderer takes ONLY `Problem.given` — the same leakage-safe payload the frontend already receives from `GET /problems/{id}` (D75's `_public_given()`) — never `expected_state`/`final_answer`, which the backend never sends to the browser at all. The 7 heavy-DAG topics (whose `given` is structured numeric fields) get real geometric/numeric diagrams: a labeled rectangle (area_perimeter), place-value columns (subtraction_with_borrowing, decimals), stacked columns or a division bracket (multiplication_division), two shaded pie charts (fractions_addition), a labeled Venn diagram (lcm_hcf), a from-to arrow (measurement) — all inline SVG/CSS, no external assets, no image-generation API (CLAUDE.md: self-contained, deterministic). The 7 light-check topics' `given` turned out to be a single free-text `question` string with no structured numeric fields at all (discovered while building this feature, not assumed beforehand) — rather than regex-guessing numbers out of that prose to fabricate a geometric diagram (fragile, and a misparse could show a WRONG picture, worse than none), they share one `QuestionCardDiagram` fallback that renders the question itself in a styled callout.
**Why:** Directly requested, with the founder explicitly choosing "all 14 topics" over a geometry-only scope when asked. The light-check scope-down follows this round's own stated principle ("if a topic's diagram would be genuinely low-value or not worth building convincingly, keep it simple, note it") rather than silently shipping a diagram that isn't really data-driven for those 7 topics. `measurement`'s diagram is a case study in leakage safety being structural rather than merely gate-checked: because D75 already strips `direction`/`factor` from `given` before it ever reaches the browser, `MeasurementDiagram` never had the data to leak even if a future edit tried to render it.
**Affects:** New `frontend/src/diagrams/` (8 renderer files + `types.ts` + `index.ts`), new `frontend/src/components/DiagramPanel.tsx`, `ProblemSolver.tsx` (renders `<DiagramPanel>`), `index.css` (`.diagram-panel`/`.diagram-svg`/`.diagram-columns`/`.diagram-division`/`.diagram-question-card` and related classes). New `frontend/src/components/DiagramPanel.test.tsx` (11 tests: one shape-correctness check per topic plus explicit "the answer never appears in rendered output" assertions, and two fallback-to-nothing cases). Confirmed live via Playwright screenshots against a real docker-composed stack for all 14 topics; caught and fixed two cosmetic bugs this way (area_perimeter's length label clipping off the SVG's left edge; lcm_hcf's label sitting unreadably at the circles' tangent point) before considering the feature done.

### D78 — Misconception bank expanded 26 → 58 seed entries; D58's fixture-count baseline (§D58, §"Phase F complete") is superseded, not deleted (2026-08-24)
**Decision:** D58 (2026-08-18) recorded the bank's baseline size as "26 misconceptions, 21 buggy rules" — that snapshot is now stale (superseded here, not edited in place, per this document's own convention). The bank was audited topic-by-topic and found thin: several single-step "_answer" topics (boxes_sketches, how_many_squares, mapping, shapes_angles, smart_charts, symmetry) had exactly 1 generic entry each, and even the 7 heavy-DAG topics + `patterns` had gaps (e.g. `subtraction_with_borrowing`'s `compare_column` and `write_final_answer` step types had zero seeded misconceptions despite being real, reachable steps). Expanded every topic to 4-6 entries (heavy-DAG + patterns) or 2-3 entries (single-step) — 32 new entries, 58 total — each a distinct, real, named error pattern per `step_type`, not a near-duplicate of what was already seeded. 6 new deterministic `rule_matcher.py` matchers were added for the entries whose error is a clean field-level pattern (`_b5_reversed_borrow_judgment`, `_b6_digit_order_reversed`, `_ap3_area_as_sum`, `_ap5_perimeter_uses_area_formula`, `_md4_divide_tens_drops_remainder`, `_sa2_right_straight_swap`); the remaining 26 new entries intentionally carry `bug_signature: null` (LLM-classify fallback only), per CLAUDE.md's explicit instruction not to force a fake deterministic rule where the error isn't derivable from a single (correct_step, student_step) field pair.
**Why:** This expansion surfaced (and closed) a latent architectural gap rather than just adding data: `match_buggy_rule(step_type, correct_fields, student_fields)` (D3/D4) dispatches on bare `step_type` with no `topic` parameter, and `write_final_answer` is a step_type name shared verbatim by 6 different topics with 6 different field shapes (`{value: int}` for area_perimeter/lcm_hcf/measurement/multiplication_division, `{digits: dict, value: int}` for subtraction_with_borrowing, `{result_hundredths: int}` for decimals) — the exact class of cross-topic step-type-name collision D58 itself found and fixed for `SA1`/`SYM1`'s `applies_to` value, but for a *shared* step-type name rather than a wrong one, which D58's fix didn't need to consider since no matcher had yet used a shared name. The two new matchers scoped to `write_final_answer` (`_b6_digit_order_reversed` for subtraction_borrowing, and `_dec2_decimal_point_shifted`'s reused-function dispatch entry for decimals) are each additionally gated on a field unique to their own topic's schema (`digits` presence; `result_hundredths` presence respectively) specifically to close this off, rather than relying on step_type scoping alone. This gate is entry-level (each new matcher function checks it directly) rather than a `match_buggy_rule()` signature change, since adding a `topic` parameter there would touch `classification/classifier.py`'s call site and was out of this pass's scope (misconception_bank fixtures + `rule_matcher.py` only) — flagged here for whoever next touches `match_buggy_rule()`'s signature, since a future same-named-step_type matcher that forgets this gate would reintroduce the same risk.
**Affects:** `seed/fixtures/misconception_bank/*.json` (all 14 files), `classification/rule_matcher.py` (+6 functions, +7 `_MATCHERS` dispatch entries), `tests/unit/classification/test_rule_matcher.py` (+9 tests for the new matchers), `tests/integration/test_seed_loader.py` (idempotency-count tuple updated), `tests/unit/seed/test_loader.py` (misconception-id-set test renamed and updated to 58 entries), `tests/integration/test_classifier.py` (`test_no_candidates_routes_to_novel` repointed to a step_type with no candidates, since `subtraction_with_borrowing`/`compare_column` — its previous choice — now has one). Full backend suite (752 tests) passing.

### D79 — Diagram-as-hint: the problem-load diagram (D77) can now re-show inline during a remediation turn, gated by a curated misconception-id set; `shapes_angles`/`symmetry` get real renderers instead of D77's `QuestionCardDiagram` fallback (2026-08-24)
**Decision:** D77 only ever showed a diagram once, at problem load, regardless of whether the student later made a mistake. Founder asked whether a diagram could help specifically as a mid-dialogue hint. Two changes: (1) built real `ShapesAnglesDiagram`/`SymmetryDiagram` renderers — D77 had put both topics in the `QuestionCardDiagram` fallback bucket on the assumption their `given.question` was unstructured prose, but auditing the actual seeded problems found both topics draw from a small, closed set of 10 fixed question templates each, narrow enough to regex-extract the stated angle/shape/letter safely (never guessing or computing a value, only pulling one already present in the visible text; anything unrecognized still falls through to the old fallback). (2) new `dialogue/diagram_hint.py::should_attach_diagram_hint(misconception_id)` — a hand-curated `frozenset` of 13 misconception IDs (out of the by-then 58-entry bank) across 6 topics, chosen because the specific confusion is visual/spatial (e.g. "which pieces are bigger," "does this fold match") rather than procedural/arithmetic, where a picture wouldn't clarify anything a sentence didn't already. Threaded as `DialogueTurnResult.diagram_hint: bool` through the SSE `turn_complete` payload to the frontend, which re-renders the SAME `given`-derived diagram the problem header already showed inline in the tutor's chat bubble.
**Why:** Same non-negotiable as D19 (analogy library) and every prior decide-then-generate decision: which diagram shows, if any, is picked by deterministic application code from the already-classified `misconception_id`, never left to the LLM to invent or reference — there is nothing for `decide()`/`generate()` to leak here, since the diagram is boolean-gated and never touches gate-checked prose. It deliberately bypasses the leakage/readability gates (`_run_gated_generate()` only validates the `message` string) rather than being routed through them, because there is no new content to validate: the picture is identical to the one already shown at problem load, before any mistake was made, so nothing revealed mid-dialogue exceeds what the student could already see.
**Affects:** New `frontend/src/diagrams/{ShapesAnglesDiagram,SymmetryDiagram}.tsx` (replacing their D77 fallback registrations in `index.ts`), new `dialogue/diagram_hint.py`, `dialogue/orchestrator.py` (`DialogueTurnResult.diagram_hint`), `api/routes/sessions.py` (SSE payload), `frontend/src/{types.ts, components/ChatPanel.tsx}`. New tests: 3 orchestrator tests, 5 `test_diagram_hint.py` unit tests (one cross-checks the curated set against live bank fixtures so a future bank edit that removes/renames a curated id fails loudly instead of silently going stale), `DiagramPanel.test.tsx` extended for the two new real renderers. Backend 752/752, frontend `tsc`/`eslint` clean, vitest 32/32.

### D80 — `symmetry`-only carve-out: after 2+ misses on the same step, the diagram hint reveals the shape's actual dashed line(s) of symmetry — the one deliberate, explicitly-confirmed exception to "a diagram hint never shows more than the problem already did" (2026-08-24)
**Decision:** Founder asked for the `symmetry` diagram hint (D79) to go further and show dotted lines marking the shape's real line(s) of symmetry — this is different in kind from every other diagram hint, which only ever re-shows the safe, `given`-derived problem-load picture. Flagged this explicitly before building: doing so shows the ANSWER, not just a repeat of visible information, unlike D79's other 12 curated ids. Asked whether it should fire immediately or only after repeated misses; founder confirmed after 2-3 tries, not turn 1. Implemented as `dialogue/diagram_hint.py::should_reveal_symmetry_lines(topic, repeat_count)` — `True` only for `topic == "symmetry"` at `repeat_count >= 2` (the same threshold `decide()` already uses to switch on `analogy_hint`, so no new threshold concept was introduced). `DialogueTurnResult.diagram_hint_reveal_answer` carries the correct answer value only when this fires, `None` otherwise, threaded down to a `revealAnswer` prop on `SymmetryDiagram` (ignored by every other renderer) that draws from a hand-verified `REGULAR_SHAPE_LINES` geometry table; an unrecognized answer value falls through to no reveal rather than risking wrong geometry.
**Why:** This is a genuine, scoped exception to a non-negotiable (CLAUDE.md: leakage gate, never loosened to compensate for anything) — recorded here, not silently folded into D79, specifically so it reads as a deliberate carve-out rather than an erosion of the rule. It is the same *category* of exception the architecture already accepted once before: the turn-budget worked-example fallback (`_worked_example_message()`, D7) also deliberately bypasses the leakage filter, because at that point revealing IS the point. The founder-stated reasoning for symmetry specifically: unlike a fraction's "different-sized pieces" or a rectangle's "sides vs. interior," there's no lower-information partial visual hint for line-symmetry that doesn't already give away the count — either you show a candidate line (which either is or isn't correct, immediately telling the student the answer) or you show nothing. Gating it at `repeat_count >= 2` rather than turn 1 keeps at least one un-hinted Socratic attempt before falling back to a direct reveal, consistent with the rest of the system's graduated-hint philosophy even though this exception skips straight to the answer once it fires. All other 12 D79 topics/ids are explicitly unaffected — this does not touch `should_attach_diagram_hint()` or its curated set at all.
**Affects:** `dialogue/diagram_hint.py` (+`should_reveal_symmetry_lines`, +`SYMMETRY_REVEAL_REPEAT_THRESHOLD`), `dialogue/orchestrator.py` (`DialogueTurnResult.diagram_hint_reveal_answer`), `api/routes/sessions.py`, `frontend/src/{types.ts, diagrams/types.ts, diagrams/SymmetryDiagram.tsx, components/ChatPanel.tsx, components/ProblemSolver.tsx}`. New tests: `test_diagram_hint.py` (reveal-threshold cases), `test_orchestrator.py` (False at repeat_count=1, True at >=2 for symmetry, False for every other topic regardless of repeat_count), `DiagramPanel.test.tsx` (+4 reveal-rendering cases). Backend dialogue suite 226/226, full suite 758/759 (1 pre-existing unrelated flake, see D78's entry's sibling CHANGELOG note). Frontend typecheck/lint clean, vitest 36/36, production build succeeds.

### D81 — Eight literature-motivated engineering improvements recorded as PROPOSED, not implemented, pending founder prioritization (2026-09-13)
**Decision:** Following a deep second literature-search pass (46 newly verified papers added to `docs/literature_survey.md`'s "Part II," pushing the paper's own reference count to 101; see `docs/paper/draft.md` §2.6/§2.7/§7.5), eight concrete engineering gaps were identified that the original 45-paper survey did not have the coverage to surface. Per this project's standing rule against silently relitigating or extending architecture, none of the eight has been implemented — this entry records them as a proposed backlog, each independently prioritizable, each citation-grounded rather than speculative:
1. Track task-accuracy-conditional-on-valid-schema (not just schema validity) in `scripts/verify_groq_structured_output.py` — motivated by Galeone et al. (2026) and Singh et al. (2026) both finding schema compliance and task correctness are near-orthogonal failure modes at 7–9B-class model scale, StudyHelp's own deployment band.
2. Add perturbed-phrasing robustness regression tests for the `classify`/`decide` LLM calls — motivated by Golikov et al.'s (2026) Robust Reasoning Benchmark finding 7B–120B open-weight models lose up to 54% accuracy under simple textual rephrasing.
3. Add adversarial-student (not just honest-retry) test cases to the leakage-filter regression suite (`tests/.../test_leakage_filter.py` and the full-syllabus sweep) — motivated by Zhao, Knežević & Käser (2026) demonstrating LLM tutors remain vulnerable to persuasive/adversarial extraction techniques the current suite never generates.
4. Evaluate Age-of-Acquisition-based lexical control as a complement to the Flesch-Kincaid readability gate — motivated by Oshika et al. (2024).
5. Add a discourse-level (multi-turn) coherence check alongside the existing per-message readability gate — motivated by Vásquez-Rodríguez et al. (2024) finding sentence-level metrics miss cross-turn coherence failures.
6. Evaluate a tiered model-escalation policy generalizing the current binary turn-budget/worked-example fallback (§4.5/D7) — motivated by Xu's (2026) FairTutor pattern, with a secondary equity argument for cost-constrained Indian school deployments.
7. Investigate Mitton et al.'s (2026b) MalruleLib executable-malrule-template methodology as a synthetic data source for expanding buggy-rule library coverage and regression-test fixtures ahead of real pilot data.
8. Redesign the parental-consent flow to assume non-review by default, not merely permit it — motivated by Tulsyan (2026, ORF) finding only 42.7% of Indian parents regularly review privacy settings.
**Why:** The paper's own Discussion section (§7.5) needed these as concrete, actionable items rather than generic "future work" language, per the project's stated goal of using research gaps to strengthen the paper with real engineering substance, not just additional citations. Recording them here — architecture record, not just paper prose — keeps the engineering backlog visible to whoever next works on the codebase, independent of whether they read the paper. Deliberately not implemented in this same pass: each is a real scope decision (which model-tier escalation policy, how much readability-gate rework, whether to spend pilot-prep time on synthetic buggy-rule generation vs. real data collection) that the founder should prioritize explicitly, consistent with D19's "ask rather than assume when scope is ambiguous" precedent and this project's phase-boundary working process.
**Affects:** No code changes in this pass. `docs/literature_survey.md` (Part II section, ~2,400 new words, 46 new citations), `docs/paper/draft.md` (§2.6, §2.7 Synthesis rewrite, §3 sharpened gap statement, §5.2 three new limitation bullets, §7.4 DPDP scholarship additions, new §7.5, References section rewritten to 101 entries), `CHANGELOG.md` (sibling entry, same date).

### D82 — Textbook edition remap: existing topics realigned to the current NCERT "Maths Mela" edition, not the "Math-Magic" edition the misconception bank/`ncert_ref` fields were originally authored against
**Decision:** Founder supplied the actual current NCERT Class 5 textbook PDFs (`0533 — Maths Mela`, ISBN 978-93-5729-818-6, First Edition June 2025, "Reprint 2026-27" printed on every page — i.e. the book real Class 5 students are using this academic year). Verified by direct inspection (page-1 reads of all 15 chapters) plus full-text keyword search (`pdftotext -layout` extraction, then grepped) that this is a genuinely different, NEP-2020/NCF-SE-2023-restructured book from the older 14-chapter "Math-Magic" edition the existing `ncert_ref` metadata (`seed/fixtures/**/*.json`) and misconception bank were built against — different chapter count (15 vs 14), different titles, different chapter boundaries. Founder chose (over "old book too, dual corpus" and "new book only, skip unmatched topics") to realign the existing 14 topic slugs to this current edition rather than treat the new PDFs as a lesser/secondary source. Confirmed mapping (chapter numbers are the *new* edition's):

| topic slug | new chapter(s) | grounding quality |
|---|---|---|
| fractions_addition | Ch.2 "Fractions" | clean |
| shapes_angles | Ch.3 "Angles as Turns" | clean (narrower framing than old ed.'s broader "Shapes and Angles," still the right chapter) |
| symmetry | Ch.10 "Symmetrical Designs" | clean |
| patterns | Ch.7 "Shapes and Patterns" | clean (merged with shapes in this edition) |
| mapping | Ch.14 "Maps and Locations" | clean |
| area_perimeter | Ch.11 "Grandmother's Quilt" | clean |
| smart_charts | Ch.15 "Data Through Pictures" | clean |
| how_many_squares | Ch.11 (same as area_perimeter) | merged — no separate chapter in this edition; `square unit`/`counting squares` keyword search hit only Ch.11 |
| lcm_hcf | Ch.13 "Animal Jumps" | partial — 47 factor/multiple mentions confirm the conceptual grounding, but `LCM`/`HCF`/"lowest common"/"highest common" all returned zero matches book-wide; this edition doesn't teach the formal algorithm by name at Class 5 |
| measurement | Ch.5 "Far and Near" (length) + Ch.8 "Weight and Capacity" (mass/capacity) + Ch.12 "Racing Seconds" (time) | clean, but now three source chapters instead of one — retrieval (D83) picks whichever chunk matches a given problem, no topic-code split needed |
| multiplication_division | Ch.6 "The Dairy Farm" (multiplication) + Ch.9 "Coconut Farm" (division) | clean, same multi-chapter pattern as measurement |
| subtraction_borrowing | **none** | zero matches book-wide for `borrow` or `regroup` (searched together, searched separately) — this edition does not teach a named borrowing/regrouping procedure at all, unlike old Ch.1 "The Fish Tale" |
| decimals | **none** | zero matches book-wide for `decimal`, `tenths`, `hundredths` — the concept is absent from this edition's Class 5 scope entirely (old Ch.10 content likely moved to Class 6 under the NEP restructure) |
| boxes_sketches | **none** | the misconception bank's actual skill (counting faces/edges/vertices on a cuboid) has no counterpart; the only 3D-net content found (`Net of a Icosahedron`/`Dodecahedron`, Ch.15) is a harder, unrelated enrichment topic, not a real match |

**Why:** Grounding the tutor's generated language in a textbook chapter that doesn't actually cover the skill is worse than no grounding at all — it's exactly the kind of ungrounded/inaccurate content D8/D9's leakage and readability gates exist to keep away from the child, just one layer upstream of where those gates currently look. Forcing a citation for `subtraction_borrowing`/`decimals`/`boxes_sketches` against thematically-adjacent-but-substantively-wrong chapters would silently violate that principle.
**Affects:** RAG retrieval (D83) — the three unmatched topics get no textbook corpus at all; `should_attach_diagram_hint`/retrieval confidence stays at 0 and `generate()`'s `textbook_context` stays `None` for them unconditionally, same "None means skip" pattern already used for `analogy_hint`. Does **not** change verification, classification, or the misconception bank itself for those three topics — the pedagogy/misconceptions remain valid regardless of textbook edition; only textbook-grounded language generation is affected. `seed/fixtures/**/*.json` `ncert_ref` fields to be updated to the new chapter numbers/titles where a real match exists (old-edition `ncert_ref` preserved as `ncert_ref_legacy` for audit trail, not deleted). Founder should be aware `subtraction_borrowing` losing textbook grounding also weakens the "deepest buggy-rule literature of any NCERT Class 5 topic" framing (D4) as a *textbook-fidelity* claim specifically — the buggy-rule/misconception literature grounding (Brown & Burton, VanLehn) is independent of which NCERT edition is in print and is unaffected.

### D83 — RAG textbook-grounding stage: local embeddings, flat cosine index, confidence-gated optional context on `generate()`
**Decision:** New retrieval stage grounds `generate()`'s child-facing message in the actual NCERT textbook chapter (and a scraped, paraphrased solution-bank) rather than the LLM's own unconstrained phrasing. Embeddings: local `sentence-transformers` model (no new API key/cost, offline, consistent with the existing Groq-only/no-OpenAI-or-Anthropic-direct stance). Index: a flat in-process cosine-similarity index (no pgvector/dedicated vector DB) — the corpus is one Class 5 textbook plus its scraped solutions, small enough that a flat index is both simpler and fast enough; revisit only if corpus size grows materially past this slice. Retrieval confidence = top-1 cosine similarity, thresholded the same accept/reject-band way `verification/confidence.py` already does for the verifier (D2's bias-toward-false-negative pattern extended here): below threshold, `textbook_context` is passed as `None` and `generate()` proceeds ungrounded rather than forcing a weak match — never force-fit.
**Why:** Chosen over (a) LLM self-reported relevance — same calibration-reliability concern D3/D5 already reject for classification confidence — and (b) pgvector — unnecessary infra weight for a corpus this size. Source material handling: raw textbook PDFs, raw scraped HTML/solution pages, **and every derived corpus/index artifact built from them (chunked-passage JSON, embedding `.npz` files) are gitignored end to end, not committed at any stage** — not just the raw PDFs. NCERT's own copyright notice ("ALL RIGHTS RESERVED... not to be republished") and the scraped sites' own copyright make committing chunked-but-still-largely-verbatim textbook excerpts into a repo with an existing GitHub remote/PR workflow an avoidable risk even one layer removed from the raw PDF; a build-artifact/regenerate-don't-commit posture (same posture already applied to `.venv`/`node_modules`/Alembic-generated files) sidesteps the question entirely rather than relying on a judgment call about how derived is derived enough. Two idempotent scripts (`scripts/build_rag_corpus.py`, `scripts/build_rag_index.py`) regenerate the full corpus+index from the local source directories on demand; anyone who clones the repo without the source PDFs/scrape simply runs without textbook grounding (`textbook_context` stays `None` everywhere, same graceful-skip path as a below-threshold match) rather than the app failing to start. This mirrors the DPDP compliance-flagging precedent already established for student data (`docs/technical_architecture.md` §10/13, CLAUDE.md) — flagged here rather than decided silently.
**Affects:** New `rag/` module (embeddings, flat index, retrieval, confidence threshold). `GenerateRequest` gains an optional `textbook_context` field, populated only above the retrieval confidence threshold — same "`None` means skip" pattern as `analogy_hint`/`diagram_hint`. `.gitignore` gains entries for raw textbook/scrape source directories and every derived corpus/index build artifact. Scoped to the RAG stage only; the confidence-score instrumentation across the rest of the pipeline (verify/classify/decide/generate+gates) requested alongside this is deliberately sequenced *after* this entry, per founder direction.

### D84 — Pipeline-transparency confidence-score instrumentation across every stage (verify/classify/textbook-lookup/decide/generate)
**Decision:** Every stage of the per-step pipeline now emits a numeric confidence score, logged together as one `{stage: score | null}` payload per step submission (new `event_type="pipeline_confidence"` row, `api/routes/sessions.py::_pipeline_events`). Founder's own requirement, decided via explicit up-front choices (not re-litigated here): (a) scores are **derived/deterministic, never LLM self-reported** — chosen over both "ask the model to self-rate" and "log both and compare," because the literature survey (`docs/literature_survey.md` thread C) already establishes self-reported LLM confidence as unreliable even for frontier models, and building a paper claim on top of a self-reported number the project's own lit review says not to trust would undermine the claim rather than support it; (b) **research/log only** — never streamed to the client, never shown to the child (verified: `sessions.py`'s SSE stream never yields a `"pipeline_confidence"` event, only `log_event`s it — `tests/integration/test_sessions_api.py` asserts this directly); (c) purpose is **pipeline transparency/ablation** (where is the system uncertain, and at which stage) rather than a calibration study against ground-truth outcomes — that remains a valid follow-up once pilot data with real outcomes exists, but isn't what this pass builds.

Per-stage derivation, none of it LLM-asked:
- **`verify`**: already existed (`VerifyResult.confidence`, D2/D22's threshold-tiered verifier confidence) — reused as-is, not re-derived.
- **`classify`**: new `ClassificationResult.pipeline_confidence` field (`classification/classifier.py`). `source="rule"` -> `1.0` (an exact, deterministic signature match). `source="novel"` -> `0.0` (explicit no-match, routed to the D5 review queue — zero is the honest value). `source="llm"` -> `1 / len(candidates)` at the moment of the call: a pick among fewer retrieved candidates carries less a priori ambiguity than a pick among many candidates, the only real signal available without asking the model to self-rate.
- **`textbook_lookup`**: reused directly from D83's `RetrievalResult.confidence` (top-1 cosine similarity, or a real `0.0` when the topic has no corpus at all) — no new derivation needed, D83 already built this as a derived score.
- **`decide`**: new `dialogue/confidence.py::decide_confidence()`. Explicitly flagged as the weakest-grounded score in the pipeline (documented in its own docstring, not just here) — there is no verifier-style ground truth for a `decide()` call the way there is for `verify_step()`. Used as a proxy instead: falls linearly from `1.0` (first attempt on this step) toward `0.0` as `repeat_count` approaches the turn budget, on the reasoning that a `decide()` call made after several consecutive wrong attempts is, by construction, happening in a more-stuck state.
- **`generate`**: new `dialogue/confidence.py::generate_confidence()`. Not a proxy — directly measures how hard the leakage/readability gates (D8/D9) had to work: `0` regeneration attempts needed -> `1.0`, each additional attempt lowers it, and `exhausted` (every attempt rejected, canned fallback shown — the message on screen isn't even this call's output) -> `0.0` regardless of attempts made. Required threading attempt-count/exhaustion out of `_run_gated_generate()`, which previously returned only `str | None`; now returns a small `_GatedGenerateResult(message, attempts_used, exhausted)`.

`None` vs `0.0` is a deliberate, load-bearing distinction throughout, not an implementation detail: `None` means the stage didn't run this turn at all (e.g. `classify`/`decide`/`generate`/`textbook_lookup` are all `None` on a `"no_action"` turn — nothing was wrong, nothing to classify or generate; all three are also `None` on an `"escalated"` turn, since the deterministic worked-example fallback bypasses `decide()`/`generate()`/retrieval entirely rather than calling them and getting a bad score). A real `0.0` means the stage ran and produced a meaningfully low-or-zero score (a `"novel"` classification, a below-threshold retrieval, an exhausted gate-regeneration loop). Collapsing these into one placeholder value (e.g. always `0.0` for "didn't run") would make a `"no_action"` turn indistinguishable from a genuinely failed pipeline in later analysis.

No new deliberate aggregate "overall confidence" number is computed or logged — per-stage scores are reported separately, since manufacturing one blended score would itself be a modeling choice (what weighting? is a low `decide` score as bad as a low `verify` score?) better made explicitly during paper analysis against real data, not baked silently into the logging layer.

**Why:** Directly what the founder asked for — ground the system's effectiveness/reliability claims in per-stage confidence data, without inventing spurious rigor (no self-reported LLM confidence, no fabricated blended score) and without overclaiming what a proxy score like `decide`'s can support.
**Affects:** `classification/classifier.py` (`ClassificationResult.pipeline_confidence`), new `dialogue/confidence.py`, `dialogue/orchestrator.py` (`_run_gated_generate`'s return type, `DialogueTurnResult`'s three new optional confidence fields, both `generate()` call sites), `api/routes/sessions.py` (`_pipeline_events`' new `log_event` call), `db/models/event.py` (docstring — new `"pipeline_confidence"` event type). Tests: `tests/unit/dialogue/test_confidence.py` (new), `tests/unit/dialogue/test_orchestrator.py` (confidence-field assertions across `no_action`/`explaining`/`resolved`/`escalated`/gate-exhausted paths), `tests/unit/classification/test_classifier.py` + `tests/integration/test_classifier.py` (rule/llm/novel `pipeline_confidence` values), `tests/integration/test_sessions_api.py` (the logged DB row's shape, and that it's never streamed).
**Superseded (2026-09-24), derivation rules replaced by D86 below** — every per-stage formula in this entry (rule=1.0, novel=0.0, llm=1/n, the linear `decide` proxy, the gate-attempt `generate` formula, raw cosine for textbook lookup) is replaced by calibrated estimates of P(stage output correct). The `None`-vs-real-zero semantics, the no-self-reported-confidence rule and the no-blended-aggregate stance all carry forward unchanged.
**Superseded (2026-09-16), scope-narrowed by D85 below** — its "research-log only, never streamed to the client, never shown to the child" clause was written for a production posture; the founder has since asked to surface these scores in the frontend for the current dev/tester build specifically. D85 does not touch anything else in this entry (derivation logic, `None`-vs-`0.0` semantics, no-fabricated-aggregate stance all stand as designed) — only where the already-computed numbers are allowed to go.

### D85 — Pipeline confidence scores surfaced in the frontend, out of 100, for the current dev/tester build only
**Decision:** `turn_complete`'s SSE payload now carries the same `pipeline_confidence` dict already written to the `events` table (D84) — `api/routes/sessions.py` builds the dict once and uses it for both the `log_event()` call and the `turn_complete` yield, rather than introducing a second, separately-derived copy. The frontend renders it as a labeled "Confidence" strip under each tutor message bubble (`ChatPanel`/new `ConfidenceStrip` component), one chip per stage that actually ran this turn (`None` stages are simply omitted, not shown as "0"), each score rounded to an integer out of 100 (`Math.round(score * 100)`) — display-only conversion; the backend's own `0.0–1.0` float scale, tests, and stored `events` rows are untouched. This is explicitly a **dev/tester-build decision, not a production one**: founder's own framing was "currently this is just dev or tester phase and not production." Still never embedded in the LLM-generated message text itself (`message_chunk` events carry no confidence data) and still never a determinant of anything the child sees change (no gating/behavior change tied to these numbers reaching the UI) — this is a transparency overlay for whoever is testing the app, not a new pipeline behavior.
**Why:** Directly requested, with the founder explicitly naming the non-production context — the same reasoning D84 used to keep these numbers off a real child-facing UI (a raw pipeline-confidence readout is operator/researcher-shaped information, not something a 10-year-old should be parsing) still applies once this heads toward a real pilot. Recorded here as a narrow, dated exception rather than silently reopening D84's production stance.
**Affects:** `api/routes/sessions.py` (`turn_complete` payload gains `pipeline_confidence`, both the normal path and the LLM-failure fallback path), `frontend/src/types.ts` (new `PipelineConfidence` type, `TurnComplete.pipeline_confidence`), `frontend/src/components/ChatPanel.tsx` (`ChatMessage.confidence`), new `frontend/src/components/ConfidenceStrip.tsx`, `frontend/src/components/ProblemSolver.tsx` (attaches the turn's confidence dict to its message bubble). `tests/integration/test_sessions_api.py` updated to assert `turn_complete_data["pipeline_confidence"]` instead of asserting the event never streams.
**Must be revisited before any real pilot/student use:** this decision is scoped to internal dev/tester use. Before D18's DPDP-gated real-student pilot, either hide the confidence strip behind a build flag/role check, or explicitly re-affirm keeping it visible is still the right call for that audience — don't let it silently ride along into a student-facing deployment on the strength of this entry alone.

## UI redesign — modern learning-platform visual pass (2026-09-16)

Not an architectural decision in the D-numbered sense above (no schema/pipeline/library choice — pure presentation), but recorded here per this project's practice of keeping a dated record of substantive changes: founder asked for the frontend to look like "a modern learning platform," not "basic question and text box." Reworked `frontend/src/index.css` around a small CSS-custom-property design system (color/radius/shadow/spacing tokens) and restyled `App.tsx`, `IdentityPicker.tsx`, `ProblemSolver.tsx`, `FreeTextStepper.tsx`, `ChatPanel.tsx` to use it — a lesson-card layout with a progress bar, a timeline-style step list with numbered/connected nodes, chat bubbles with a tutor avatar, and a top app bar carrying a persistent "Dev/Tester Build" badge (the same D18 framing IdentityPicker already carried, now visible everywhere, not just at the identity-picker screen, since the new confidence strip (D85) makes the dev/tester framing even more load-bearing to keep visible). No component's props/behavior/test-facing labels, roles, or placeholder text changed — verified against the existing frontend test suite, which asserts by label/role/placeholder/text content rather than CSS class or DOM nesting (one exception: `FreeTextStepper.test.tsx` pins the exact top-level child count of `.free-text-stepper`, preserved unchanged).

### D86 — Pipeline confidence = calibrated P(stage output correct), fitted on labeled evaluation sets; RAG evaluated with RAGAS + BEIR-style IR metrics (2026-09-24)
**Decision:** Every stage's confidence is now one uniformly defined quantity: an estimate of P(the stage's output is correct), produced by mapping a runtime *raw signal* through a calibrator fitted offline on a labeled evaluation set, and reported with its sample size and 95% interval (`StageConfidence`: score, raw, signal, method, calibrated, n, ci_low, ci_high, fallback). Full method, labels, citations and limitations: `docs/confidence_methodology.md`. Generated numbers: `docs/evaluation/confidence_report.md`. Founder-chosen options (asked up front): self-consistency k=3 at runtime for the LLM stages; the real `ragas` library, not a reimplementation; generate calibrated against a judge rubric rather than an extra runtime judge call; verifier raw semantics unified.
- **verify:** raw = verifier tier. Binned calibration (Jeffreys mean, Wilson CI) against an independent oracle on ~4.3k generated cases across all 14 topics. `VerifyResult.confidence` now has one meaning for every topic: confidence in the verdict issued. The six non-subtraction heavy topics' grammar-parsed reject changed from `1 − agreement` to 1.0 (D40's own "unambiguous" argument, same as light-check). The closeness signal moved to the new `VerifyResult.field_agreement`. No `is_valid` decision changed (golden suite unchanged).
- **classify (rule):** a Bayes posterior from each signature's measured sensitivity and false-fire rate on a new bug-injection set (28 generators modelling each misconception's process, written independently of the matchers, plus every single-field slip as a control), under a stated prior π=0.5 with π=0.25/0.75 sensitivity analysis.
- **classify (LLM) / decide:** raw = self-consistency agreement over `SELF_CONSISTENCY_SAMPLES` (default 3). Sample 0 is the unchanged temperature-0 call whose answer is used; the extra samples run concurrently at `SELF_CONSISTENCY_TEMPERATURE` and only vote, so pipeline behaviour is unchanged. New `sampling_temperature` field on `ClassifyRequest`/`DecideRequest`. Binned calibration. Classify label: the pick matches the injected misconception with the rule matcher held out. Decide label (before the pilot): careless-vs-systematic consistent with construction, to be recalibrated against the "resolved within budget" outcome once pilot data exists.
- **textbook lookup:** isotonic regression cosine → P(relevant), fitted on judge-graded pooled top-5 retrieval. The acceptance threshold is now data-derived (lowest cosine whose accepted-set precision reaches 0.8) and stored in the artifact. `RAG_CONFIDENCE_THRESHOLD` becomes the fallback, and the new `RAG_CONFIDENCE_THRESHOLD_OVERRIDE` pins it explicitly.
- **generate:** Platt scaling over gate features (attempts, readability margin, grounded) against a 5-item binary judge rubric. The judge is a different model family (Qwen3) from the tutor (gpt-oss), to limit self-preference bias. An exhausted gate loop is still a deterministic 0.0.
- **RAG evaluation:** BEIR-style Hit@k/MRR/nDCG/P@1 on the judged pool, and RAGAS (faithfulness, response relevancy, context precision with and without reference, context recall, context relevance, response groundedness) on real grounded tutoring turns.
- **Artifact posture:** `seed/fixtures/calibration/calibration.json` is written only by `scripts/run_calibration.py`, reviewed and committed, like the golden cases. It holds passage ids, never textbook text (D83). A missing artifact or stage means the stage reports its raw signal with `calibrated=false` (the UI marks it `~`), never an error. Calibrated-score metrics are out-of-fold (5-fold cross-fitting). The logged event payload is now `{"schema": "stage_confidence.v2", "calibration_version", "scores", "detail", "textbook_passage_id"}`. The passage id is logged so RAGAS can later be run on real pilot turns. `turn_complete` gains `pipeline_confidence_detail` (D85's dev-only visibility caveat still applies).

**Why:** The founder's requirement was that every score be defensible in the paper rather than a value asserted directly. A hand-set constant has no empirical backing. A calibrated probability with n, a CI, and ECE/Brier/AUROC compared against the legacy value does. Alternatives rejected: LLM-verbalised confidence (poorly calibrated, lit survey thread C / Xiong et al. 2024); logprob-based confidence (Groq exposes none); an extra runtime judge call for generate (latency before the child sees a message); reimplementing RAGAS (reviewers would have to trust our reimplementation); raw precision on the constructed bug/slip mix for rules (depends on the arbitrary slip count, which the likelihood-ratio posterior avoids).

**Findings surfaced by this work, flagged rather than silently fixed:** (1) signature `F1-no-common-denominator` fires on almost any denominator slip (false-fire rate ≈ 0.58, posterior ≈ 0.62). (2) `B1-smaller-from-larger` misses its own bug whenever the column difference is 5 (≈ 5/12 injections), because the matcher's `result != correct` guard suppresses it. (3) Verifier: on `subtraction-borrow-014` a wrong `combined_result_digit` is accepted as a skip-ahead match against the plain borrow node, whose expected state lacks that field (pinned as a known issue in `tests/unit/evaluation/test_harness.py`). (4) D2's passthrough tier was wrong on 71/71 evaluated cases, which quantifies the false-negative bias. (5) Groq account model roster (checked 2026-09-24): the only non-gpt-oss general-purpose model is `qwen/qwen3.8-27b`, now the judge default.

**Affects:** new `calibration/` (metrics, calibrators, artifact, stage, scoring, consistency) and `evaluation/` (render, bug_injection, deterministic, llm_infra, judge, llm_stages, rag_eval) packages. `classification/classifier.py` (`stage_confidence` replaces the `pipeline_confidence` float, kept as a read-only property). `dialogue/orchestrator.py` (decide via self-consistency; `StageConfidence` fields; `textbook_passage_id`). `dialogue/confidence.py` removed. `rag/retrieval.py` (artifact threshold, `has_corpus`, `top_passage_id`). All 7 heavy-topic verifiers + `schemas/verify.py`. `api/routes/sessions.py`. `config.py`/`.env.example`. `pyproject.toml` (`[eval]` extra: ragas 0.4.3, langchain-community<0.4, openai). New scripts `run_calibration.py`, `report_calibration.py`, `score_human_agreement.py`. Frontend `ConfidenceStrip` (method/n/CI tooltip, `~` for uncalibrated). Tests: `tests/unit/calibration/*`, `tests/unit/evaluation/test_harness.py`, updated orchestrator/classifier/sessions/retrieval tests.

**Status of the LLM/RAG calibrators at commit time:** the deterministic stages (verify, classify_rule) are fitted and committed. The full LLM+RAG run was started, then stopped by the environment (low system memory) before finishing, and has not been restarted. Until `scripts/run_calibration.py --stages llm,rag` completes, classify_llm/decide/generate/textbook_lookup report raw signals with `calibrated=false`, and the RAG threshold uses the fallback. Calibrators fitted only on the 2-case smoke test were deliberately stripped from the artifact rather than shipped.

---

## Classes 5–12 scale-up (approved plan, 2026-10-04)

### D87 — Scale the full pipeline to NCERT/CBSE Classes 5–12: engine-first, then one grade at a time; MathJSON structured input restores D12 for Classes 6–12 (2026-10-04)
**Decision:** Arnav asked for the whole pipeline (verify → classify → decide/generate → gates → RAG → logging/calibration → UI) to work for maths in every class from 5 to 12. An audit of the current pipeline found 29 concrete flaws that block or degrade this; the full list is Part A of the approved plan (`~/.claude/plans/i-want-to-scale-whimsical-fox.md`). The headline blockers:
- one hand-written 5-file module per topic;
- exact-field `expected_state` matching that can't accept equivalent forms (`2(x+1)` vs `2x+2`);
- no notion of a step as a *transform* of the previous line;
- regex grammars that can't express powers, roots, trig or matrices;
- a leakage filter that only sees integers;
- "Class 5 / 10-year-old" hardcoded in the persona, the readability ceiling and the regeneration feedback;
- plain-text input with no math rendering.

Founder choices, asked up front:
1. **MathLive structured input**, emitting MathJSON, for Classes 6–12.
2. **One grade at a time** (6 → 7 → … → 12), after a shared engine refactor (Phase S0).
3. **Structured two-column proofs** (statement + reason from a closed per-chapter list) for theorem chapters; constructions are answer-check only.
4. **Data:** official NCERT/CBSE PDFs (Arnav supplies the textbooks) **plus** scraped solution sites, under D83's gitignored posture.

**Why:**
- MathJSON from a visual editor is exactly what D12 originally asked for ("an unambiguous structured value — small JSON AST"). D12's rationale (notation-ambiguity bugs) is far stronger above Class 5: implicit multiplication, nested fractions, exponents and function application are where free-text parsing fails worst.
- D41's founder override (universal free text) was made for Class 5 arithmetic. It still stands *for Class 5*, and that class's existing text grammars and golden suites are untouched. It is not extended to 6–12.
- Engine-first avoids repeating D59's lesson (copy-pasted per-topic modules silently drifting) at 110-chapter scale.
- Alternatives offered and not chosen: keeping plain free text (rejected by the founder); building all grades in parallel or an engine-first tiered rollout (the founder chose strictly one grade at a time); answer-check-only proofs.

**Affects:** Everything below, from D88 onward.
**Supersedes:** D41's universal-free-text clause, for Classes 6–12 only (D12 is restored there). D19's "ship one topic slice" sequencing is replaced by "ship one *grade* at a time on a shared engine".
**Still open, needs Arnav (plan Part C):**
- Groq limits and budget, and whether a larger model is allowed for Classes 11–12;
- Marker/Nougat (local) vs Mathpix (API key) for math-aware PDF extraction;
- subject-expert reviewers for each grade band;
- Hindi medium and Applied Mathematics scope;
- DPDP counsel status;
- copyright sign-off on solution-site scraping.

### D88 — Grade-agnostic math core: unevaluated sympy trees, three-valued equivalence, form constraints, hard size limits, no `eval` anywhere (2026-10-04)
**Decision:** New `backend/src/studyhelp/mathexpr/` package, the foundation every Class 6–12 stage builds on:
- `values.py` — four typed values: `ExprValue`, `RelationValue`, `SequenceValue`, `TextValue`. All symbols are real-valued and interned, so a student's `x` and an authored `x` are the same sympy Symbol.
- `builders.py` — unevaluated (`evaluate=False`) constructors:
  - `4/6` stays `Mul(4, Pow(6, -1))`, never an auto-reduced `Rational`;
  - decimals are 40-digit `Float`s, exactified back to `Rational`s from their own digits before any symbolic work.
- `mathjson.py` — converts non-canonical MathJSON to a value through a closed head whitelist with band-scoped subsets (`ARITHMETIC_HEADS` ⊂ `ALGEBRA_HEADS` ⊂ `SECONDARY_HEADS` ⊂ `SENIOR_HEADS`). The frontend must send `ce.parse(latex, {canonical: false})`, because canonical form reduces `4/6` and reorders terms. `["Error", …]` nodes and unknown heads fail closed.
- `text_parser.py` — a hand-written recursive-descent grammar for *authored* milestones, *LLM-draft* math spans (leakage v2) and tests. Never used for student input on Classes 6–12.
- `equivalence.py` — returns `EQUIVALENT` / `NOT_EQUIVALENT` / `UNDECIDED`:
  - Expressions: seeded random-rational probing at 40 digits first; a single disagreement is a decisive counterexample. Then bounded symbolic confirmation (`expand`/`cancel`/`trigsimp`, never an open-ended `simplify()`).
  - Relations: solution-set equality over ℝ, with a proportional fast path (`d₁ = k·d₂`, k≠0; k>0 for inequalities). Falls back to `solveset`, and returns UNDECIDED on a `ConditionSet`, on multivariate non-proportional cases, or on solver failure.
  - `relation_sides_match()` separates "is this the authored milestone" (`x = 3.5` vs `x = 7/2`) from "is this merely solution-equivalent" (`2x = 7`).
- `forms.py` — form constraints (`integer`, `reduced_fraction`, `decimal`, `solved_for:<var>`, `expanded`, `collected`, `simplified`, `factored`), read off the literal tree.
- `limits.py` — caps enforced on everything a parser builds: 400 nodes, integers up to 10³⁰, |exponent| ≤ 200, no power towers, factorial argument ≤ 200.
- `render.py` — text and LaTeX rendering that preserves literal form.

**Why:**
- Exact-field matching (D11/D23-era) can't accept the infinitely many correct forms of an algebra step. Equivalence has to be decided mathematically, and must be allowed to say "I can't tell". UNDECIDED maps to D2's false-negative passthrough rather than a guessed verdict.
- Numeric-first gives speed and decisive counterexamples. Keeping the symbolic steps bounded keeps a hostile input from hanging a request.
- Equivalence alone isn't enough: `14/4` is equivalent to `7/2` but isn't "simplified". Form constraints are therefore a separate, explicit layer, and they need literal trees, which is why `evaluate=False` is used throughout.
- Rejected alternatives:
  - `sympy.parse_expr`/`sympify` on strings: both `eval` generated code, the same reason D24 rejected formula-string interpretation.
  - Server-side LaTeX parsing: notation ambiguity, the D12 failure mode.
  - Canonical MathJSON: destroys literal form.
  - Open-ended `simplify()`: unbounded runtime on adversarial input.

**Affects:** The new package, plus 130 unit tests in `tests/unit/mathexpr/` (including fail-closed and size-limit cases). Nothing existing changed; Class 5's per-topic grammars are untouched.

### D89 — Grade-band profiles replace every hardcoded "Class 5 / 10-year-old"; Class 5 prompts stay byte-identical; readability gate v2 scores prose only (2026-10-04)
**Decision:** New `backend/src/studyhelp/curriculum/profiles.py` defines four bands: `primary` (Class 5), `middle` (6–8), `secondary` (9–10) and `senior` (11–12). A `GradeProfile` carries:
- an audience phrase and a reader phrase, with the correct article ("an 11-year-old");
- a readability ceiling equal to the student's class, capped at 10;
- a band technical-vocabulary list;
- the MathJSON head whitelist for that band (D88);
- `uses_latex`.

Everything that hardcoded Class 5 now reads from the profile:
- **Prompts.** `llm/prompts.py`'s persona, decide, generate and classify prompts are now functions of the profile. The classify prompt moved here from `providers/groq.py`. For Class 5 each function renders **byte-for-byte** the text that shipped; this is pinned by a test against the old constants, which are kept as the Class 5 renderings. Classes 6–12 get:
  - a band-appropriate register (still the "attentive parent" persona, made age-appropriate: never patronising to a teenager);
  - "mathematical" rather than "arithmetic" operation wording;
  - a `Grade N` reading-level line;
  - rule 12: write maths as inline `$...$` LaTeX for KaTeX.
- **Requests.** `ClassifyRequest`, `DecideRequest` and `GenerateRequest` gain `student_class` (default 5), and the Groq provider picks prompts from it.
- **Orchestrator.** `handle_step_submission(student_class=...)` resolves the profile. The readability ceiling follows this precedence: explicit argument, then an operator env override, then the profile. The gate's regeneration feedback uses the profile's reader phrase. `classify_error(student_class=...)` takes the class too.
- **Sessions route.** `api/routes/sessions.py` passes the problem's `ncert_class`. The student's enrolled grade replaces it once the curriculum registry exists (D90).
- **Readability gate v2.** Before Flesch-Kincaid scoring, LaTeX spans become "this" and band-vocabulary words become "term". FK scoring `\frac{dy}{dx}` is noise, and "polynomial" shouldn't fail a Class 9 message on syllable count. Class 5 has an empty vocabulary list and no LaTeX, so its scores are unchanged (pinned by test).

**A real latent bug found while testing this:** `.env.example` (and therefore every developer's `.env` copied from it) set `READABILITY_MAX_GRADE=5.0`. Once the ceiling became per-grade, that line would have silently pinned **every** class to the Class 5 ceiling. A Class 10 message correctly scored FK 7.2 was rejected at a 5.0 cap in the new test. Fixes:
- `readability_max_grade` is now `float | None = None`, and a blank env value means unset;
- `.env.example` documents the override as opt-in and leaves it commented out;
- the local `backend/.env` line was commented out;
- `tests/conftest.py` neutralises the variable, the same way it already neutralises the LLM provider.

**Why:** Plan Part A flaws 13/14. A Class 12 student addressed as a 10-year-old, and correct terminology rejected by a Class-5 FK ceiling, would make the product unusable above primary. Keeping Class 5 byte-identical matters because the D86 calibration (`generate`'s Platt features include the readability margin) and every Class 5 golden suite were fitted on exactly that text and ceiling.

Deviation from the plan: the profiles live in `curriculum/` rather than `dialogue/grade_profiles.py`, because both `llm/prompts.py` and `dialogue/` need them and placing them in `dialogue/` would create an import cycle.

Deferred until the founder answers the Groq question (plan Part C #1), with nothing to route to yet: per-band model routing (e.g. a larger model for 11–12), and per-band judge prompts for evaluation (`evaluation/judge.py` is still Class 5 wording; it is refitted per band with each grade's calibration).

**Affects:**
- New: `curriculum/{__init__,profiles}.py`.
- Changed: `llm/prompts.py`, `llm/client.py`, `llm/providers/groq.py`, `dialogue/orchestrator.py`, `dialogue/readability_gate.py`, `classification/classifier.py`, `api/routes/sessions.py`, `config.py`, `scripts/run_calibration.py`, `.env.example`, `tests/conftest.py`.
- Tests: `tests/unit/curriculum/test_profiles.py`, `tests/unit/llm/test_prompts_by_grade.py`, `tests/unit/dialogue/test_readability_gate_v2.py`, `tests/unit/dialogue/test_orchestrator_grade_profile.py`.

**Supersedes:** D9's single hardcoded Class-5 ceiling, which is now per grade. D9 itself (a measurable gate, not a prompt instruction) stands unchanged.

### D90 — Leakage filter v2: math-aware detection by equivalence, alongside (never replacing) v1 (2026-10-04)
**Decision:** New `dialogue/math_leakage.py`, wired into `leakage_filter.contains_leakage(..., protected_math=, visible_numbers=)` and threaded through `_run_gated_generate`, the concept-check path and `handle_step_submission(protected_math=, visible_numbers=)`. A `ProtectedMath` is a `MathValue` plus the milestone's form constraints. Detection rules:
- **Numbers, in any notation, count as one value.** `7/2`, `3.5`, `3 1/2`, `\frac{7}{2}` and spelled-out "seven halves" / "three and a half" are all compared as one exact rational.
- **Numeric answers are matched only as literal numbers.** Computed spans are never evaluated, so restating the problem's arithmetic (`5 - 3`) is not "stating the answer".
- **A number the student can already see is exempt from bare-number matching** (problem text, given values, their own lines), but still leaks inside a solved line. In `2x + 3 = 7` the answer `x = 2` equals the visible coefficient: "look at the 2 in front of x" must remain sayable, while "so x = 2" must not.
- **Expressions leak on equivalence plus form.** An expression leaks if some span is equivalent to it *and* satisfies its form constraints. Restating the unsimplified problem is equivalent to the answer but not in the target form.
- **Relations leak in two ways:** if a span matches side for side, or if a span is a solved line with the same solution set (stating the solution leaks regardless of which intermediate line is protected).
- **Tuples and sets leak on equivalence**; sets compare unordered.
- **LaTeX spans are converted first.** This covers fractions, roots, powers, `\cdot`, `\le`, etc.
- **The model is told what is protected.** `protected_math_display()` adds human-readable strings (including the solved value) to `GenerateRequest.protected_values`, keeping D66's "tell the model what's protected" guarantee.

**Why:** Plan Part A flaw 11. v1 compares integers by regex `-?\d+` and words by boundary, so for Classes 6–12 (fractions, decimals, expressions, LaTeX) the non-negotiable D8 gate had close to zero coverage. Every v2 rule is deterministic, and each over-protects only where the answer is actually revealed. The visible-number exemption and the form rule exist because D76 showed what over-rejection costs: safe messages discarded and replaced by canned fallbacks.

**Not changed:** v1 runs first and unchanged. Every Class 5 step passes an empty `protected_math`, so its behaviour is byte-identical. The sessions route doesn't supply `protected_math` yet; the engine verifier (D91) does, from each milestone node.

**Affects:**
- New: `dialogue/math_leakage.py`.
- Changed: `dialogue/leakage_filter.py`, `dialogue/orchestrator.py`.
- Tests: `tests/unit/dialogue/test_math_leakage.py` — 14 leaky drafts that must be caught, 7 safe drafts that must pass, plus extraction tests. These are tracked as filter precision and recall from here on (CLAUDE.md).

**Extends:** D8, D46, D57, D74 and D76, all of which are unchanged.

### D91 — One generic engine verifier for Classes 6–12: milestones by equivalence + form, unauthored valid lines accepted, three-valued verdicts; the literal DAG becomes a milestone graph (2026-10-04)
**Decision:** New `verification/engine/`, holding one `EngineVerifier`. `VerifierRegistry.set_default_factory()` builds it for every topic that has no registered verifier, so adding a Class 6–12 topic means adding fixtures only, with no new module and no registry line. The 14 Class 5 topics keep their registered per-topic verifiers, untouched.

**Problem shape.** `StepNode` gains an optional `check: StepCheckSpec`:
- `kind` ∈ {numeric_value, expression, equation, inequality, tuple, set, short_answer, choice}
- `forms`, which uses D88's constraints
- `allow_intermediate`, which defaults on for the transform kinds expression, equation and inequality
- `tolerance` and `choices`

`expected_state` is `{"expr": "<grammar text>"}`, or `{"answer": ...}` for word answers. `given["start"]` optionally holds the visible starting line.

**Verdict logic, for each reachable node:**
1. **Milestone match.** The line matches a node if it is equivalent to it and satisfies the node's forms; relations must match side for side. When several nodes match, the most specific one wins (most forms), then a terminal node, then a frontier node. A frontier match scores 1.0. A match further along scores `NON_ADJACENT_MATCH_CONFIDENCE`, which gives D59's skip-ahead for free.
2. **Valid intermediate line.** Otherwise, if a frontier node allows intermediates and the line is a valid transform of the student's previous accepted line (or of `given.start`), the line is accepted with `note="valid_intermediate_line"` and no node is advanced. Valid transform means same value for expressions, or same solution set for relations. This is what lets a student write lines nobody authored. Examples:
   - `4x + 6 = 14` on the way to `x = 2`;
   - `x = 14/4` before reducing.

   The literal DAG (D11) could never do this at algebra scale.
3. **Undecided.** If any comparison is UNDECIDED, the line passes through with `low_confidence_passthrough` at `UNDECIDED_PASSTHROUGH_CONFIDENCE` (0.5). This is D2 applied to genuine undecidability, and it keeps D52's "an exact malrule match can still interrupt" path open.
4. **Reject.** Otherwise reject at 1.0, diagnosed against the frontier node. A form failure sets the note `form:<names>`, so "simplify it" is the feedback rather than "wrong".

A pure numeric-probe equivalence is reported at `NUMERIC_EQUIVALENCE_CONFIDENCE` (0.95), separately calibratable from a symbolic 1.0.

**Input.** Math nodes accept only `{"mathjson": ...}`, checked against the problem's band whitelist. `text` is accepted only where the reachable nodes include a word-answer kind. Anything else is `malformed`.

**Supporting changes:**
- `ProblemState.previous_line` and `StepSubmissionRequest.previous_line` carry the base line, and the sessions route threads it.
- `protection.py` derives the leakage filter's `protected_math` from the milestone node itself, plus the student-visible numbers. The sessions route now passes both to the orchestrator, completing D90.
- `validation.py` is the seed-time gate for engine problems, generalising D39's dict. It checks that:
  - every expected value parses and satisfies its own forms;
  - terminals are equivalent to `final_answer`;
  - every transform milestone is a valid transform of `given.start`;
  - an expression milestone equivalent to the visible start declares a form (otherwise neither the verifier nor D90 can tell restating the problem from answering it);
  - `next` pointers resolve;
  - choice answers are among the choices.
- `seed/loader.py` routes any problem with a check spec to it.
- `PublicStepNode` gains `input_mode` (`math`/`text`), `check_kind` and `choices`. `_public_given` also redacts any `given` string identical to a milestone line (the D75 leak class, for expression answers).
- `score_verify(..., student_class=)` reports Class 6–12 verdicts as raw and `calibrated=false`, never through the Class-5-fitted calibrator (D86). A new `valid_intermediate` tier was added.
- New `mathexpr/to_mathjson.py`, the exact inverse of the converter (round-trip tested). It is used to generate what a MathLive student would submit.
- New `content/builders.py` and `content/samples.py` hold authoring builders and sample engine problems, shared by generators and tests.

**Why:** Plan Part A flaws 1–3 and 5–6.
- One module per topic doesn't scale to roughly 110 chapters, and D59 already showed the copy-paste drift.
- Literal-state matching can't accept equivalent forms.
- Algebra steps are transforms, not states.
- D2's false-negative bias needs a real third outcome once equivalence can be undecidable.

Alternatives rejected:
- Enumerating every acceptable line as DAG nodes: unbounded.
- Accepting any equivalent line as the milestone: then `2x = 7` would "be" `x = 7/2`, and `3x + 6 - x` would "be" its own simplification. That is why relations need side-for-side matching and expressions need forms.
- Trusting the client's frontier: the server still recomputes everything (D1, D15).

**Known limits, deferred to the grade phases that need them:**
- Domain-restricted steps, such as squaring both sides (extraneous roots) or cancelling a factor that could be zero, are rejected or passed through rather than modelled. Class 10 quadratics and radicals get an explicit `allow_superset`/domain spec in S5.
- Systems of equations (multivariate, non-proportional) are UNDECIDED and pass through. That is safe but uninformative, and is handled when Class 8–9 need it.
- `previous_line` is client-supplied, the same trust posture as `accepted_step_ids` (D31). A student can only mislead their own session. Deriving it from the event log server-side is a pre-pilot hardening item.

**Affects:**
- New: `verification/engine/{__init__,matching,student_input,verifier,protection,validation}.py`, `verification/frontier.py`, `mathexpr/to_mathjson.py`, `content/{__init__,builders,samples}.py`.
- Changed: `schemas/step_schema.py`, `schemas/verify.py`, `verification/{__init__,interface,confidence}.py`, `api/routes/{sessions,problems}.py`, `calibration/scoring.py`, `seed/loader.py`.
- Tests: `tests/unit/verification/engine/` (58 tests, including the round-trip test).

**Supersedes:** D11's literal-DAG matching, for engine nodes only. Its milestones are now equivalence classes with forms, and the DAG shape (reachability, skip-ahead, non-adjacent tiering) is kept. D11 stands unchanged for Class 5.

### D92 — Malrule engine as classification layer 1 for Classes 6–12; Class 5 buggy-rule dispatch scoped by topic (2026-10-04)
**Decision:**

**(1) The malrule engine.** New `classification/malrules/` holds the deterministic first layer of classification for engine problems.
- A malrule is a named *wrong rewrite* (`transforms.py`, reviewable Python registered by name), applied to the line the student was transforming. The student's line matches it when the two are mathematically equivalent (solution sets, for relations).
- Because matching is by equivalence, a student who made the malrule's mistake and *then kept simplifying* still matches. For example, `3(x+2) = 12` → `3x = 10` is still "distributed to the first term only".
- A candidate equivalent to the correct milestone is never evidence.
- Fixtures (`seed/fixtures/malrules/*.json`) name a transform, its topics (`"*"` means every engine topic), the check kinds it applies to, an optional bank `misconception_id`, a `typical_mindset` and a citation. They never contain code (D24). `load_malrules()` rejects unknown transforms and duplicate ids.
- Topic-specific specs are tried before shared ones.
- The initial shared set has 11 literature-grounded cross-grade malrules:
  - transpose without sign change;
  - divide only the variable term;
  - inequality not flipped when dividing by a negative;
  - distribute to the first term only;
  - minus sign reaching the first term only;
  - (a+b)² → a²+b²;
  - √(a+b) → √a+√b;
  - fractions added across;
  - exponents multiplied instead of added;
  - divided the wrong way;
  - answer sign flip.

**(2) Wiring into classification.**
- `classify_error(..., engine_context=)` runs the malrule matcher after the buggy-rule matcher and before the LLM. A match short-circuits exactly like a rule match: `source="rule"`, the malrule's `typical_mindset` as rationale, and confidence reported uncalibrated for Class ≠ 5.
- `classification/malrules/context.py` builds the context from the verifier's own render of the student's MathJSON, the student's base line and the milestone.
- The sessions route passes it.

**(3) Topic-scoped Class 5 dispatch.** `match_buggy_rule(..., topic=)` now only fires a topic's own rules. Each matcher's topic is derived from its id prefix, and a test cross-checks every matcher against the fixture topics. This closes the shared-step-type-name collision D78 flagged (e.g. `write_final_answer` across 6 topics) structurally, not by per-matcher field gating. The offline evaluation harness still calls without `topic`, which keeps the old unscoped behaviour.

**Why:** This addresses plan flaws 8 and 9. Hand-written per-step field predicates (D24) can't see the previous line, which is exactly what algebra and calculus errors are about (D47's documented interface limit). One malrule covers every problem in every chapter where its rewrite applies, which is how this scales to 110 chapters. It also matches the established malrule tradition (Matz 1982; Sleeman 1984; Payne & Squibb 1990), the higher-grade continuation of D4's DEBUGGY/repair-theory grounding. The same transforms will double as the synthetic bug generator for per-grade golden suites and calibration sets (D81 #7, MalruleLib).

Rejected alternatives:
- an LLM-only diagnosis for 6–12: D3 and D4 still hold, and they matter more with Groq-hosted models;
- a formula DSL evaluated at runtime: D24.

**Overlap found in testing:** `-(x+2)` is also `-1·(x+2)`. The general distribution malrule was claiming the more specific minus-sign error, so the general rule now excludes a bare −1 multiplier.

**Citations to verify:** The shared fixtures' citations come from established algebra-error literature (Matz 1982; Sleeman 1984; Payne & Squibb 1990; Booth 1984; Kieran 1992; Tsamir & Bazzini 2004; Vlassis 2004). They were written from domain knowledge in this pass and have **not yet been re-verified and added to `docs/literature_survey.md`**. That is a tracked task for the S1 literature pass, consistent with this project's verified-citation standard.

**Affects:**
- New: `classification/malrules/{__init__,transforms,library,context}.py`, `seed/fixtures/malrules/_shared.json`.
- Changed: `classification/rule_matcher.py` (topic scoping), `classification/classifier.py`, `calibration/scoring.py` (`score_classify_rule(..., student_class=)`), `api/routes/sessions.py`, `verification/engine/verifier.py` (`base_line` made public).
- Tests: `tests/unit/classification/test_malrules.py` — 37 tests covering each malrule on its own error (including after further simplification), never on a correct line, never on an unrelated slip, kind and topic scoping, fixture validation, classifier short-circuit, and Class 5 topic scoping.

**Extends:** D4, D24 and D47. **Closes:** D78's flagged risk.

### D93 — Edition-versioned curriculum registry in Postgres; student grade; a DPDP-gated student model (2026-10-04)
**Decision:** Migration `0005` adds the following tables:
- `curriculum_editions`: one row per NCERT book edition and class.
- `chapters`: each chapter has a `treatment` enum (`full_step`/`answer_check`/`structured_proof`/`not_covered`), which records the per-grade Phase-0 audit.
- `skills`: grade-scoped ids such as `c07.simple_equations`, each carrying the `topic` string its problems use.
- `skill_chapters`: a skill can span chapters (Class 5 measurement spans three, per D82).
- `skill_prerequisites`: cross-grade edges, with a no-self-loop constraint.
- `users.grade` (5–12, check-constrained).
- `student_skill_mastery`: D16's explainable v1, a decaying success rate (EWMA, decay 0.7).

The fixtures are one file per class under `seed/fixtures/curriculum/`. They are validated by `schemas/curriculum.py`:
- unique chapter numbers;
- skill ids grade-scoped to their class;
- skill-chapter references resolve;
- prerequisites resolve across all files.

They are upserted first by `seed_all`. Class 5 is seeded from D82's verified Maths Mela mapping: 15 chapters with treatments, and 14 skills for the existing topic slugs. Chapters 1 and 4 are `not_covered`, as D82 found.

**Pipeline:**
- **Session creation.** `POST /sessions` accepts `grade`.
- **Prompt band.** The step pipeline uses the student's enrolled grade for persona, readability and prompt band, falling back to the problem's class. A Class 9 student revising a Class 7 problem is still 14. The MathJSON whitelist always follows the problem's class.
- **Mastery.** The pipeline records one mastery attempt per *decisive* verdict: a milestone accept or a reject, never a passthrough or an unauthored intermediate line.
  - That write is behind `STUDENT_MODEL_ENABLED`, which defaults to **off**.
  - Per-student mastery is exactly the behavioural tracking of children that DPDP Rule 10 restricts. It must stay off for any real student until D18's verifiable-parental-consent gate exists.
- **Catalog.** The catalog now honours `problems.is_active`, which previously existed but was never read. A problem can be retired without deleting the rows the event log (the research dataset) references. Sort order is class, then chapter.

**Why:** This addresses plan flaws 7, 10, 24 and 27:
- the topic namespace had no grade dimension;
- there was no cross-grade prerequisite structure;
- there was no student grade or mastery model;
- there was no edition versioning.

D82's in-place remap showed what an unversioned edition change costs; Class 10's book is likely to be replaced in 2027-28. A new edition is now a new row with its own chapters.

Alternatives rejected:
- topic strings alone, with no registry: there would be nowhere to record treatment tiers, prerequisites or editions;
- a graph database for prerequisites: CLAUDE.md says Postgres is enough at this scale.

**Found while testing against real Postgres** (`pgserver` + fakeredis TCP, D34 pattern):
- The new engine integration test initially deleted its test problem on teardown and hit the events foreign key. The research log must never be deleted, so the problem is retired via `is_active` instead.
- The existing seed-idempotency test now counts active problems.

Migration `0005` was verified upgrade → downgrade → upgrade, and the seed was run twice (idempotent).

**Affects:**
- New: `db/models/curriculum.py`, `alembic/versions/0005_curriculum_registry.py`, `schemas/curriculum.py`, `db/repositories/curriculum_repository.py`, `seed/fixtures/curriculum/class05.json`.
- Changed: `db/models/{user,__init__}.py`, `seed/loader.py`, `config.py` (`student_model_enabled`), `api/routes/sessions.py`, `db/repositories/problem_repository.py`.
- Tests: `tests/integration/test_engine_pipeline.py`, 8 tests. They cover the engine's MathJSON → verdict → malrule → gated dialogue path end to end, skip-ahead and intermediate lines, free text rejected for math nodes, the seeded registry, the grade range check, the student model off by default and recording when enabled, and retired problems leaving the catalog.
- Existing integration tests updated: `test_api.py` (new public node keys; Class 5 nodes stay `text`) and `test_seed_loader.py`.

The integration suite (27 tests) passes against real Postgres and real Redis-protocol.

### D94 — RAG v2: manifest-driven multi-class corpus builder, a math-garble gate, class and edition metadata; pgvector deliberately deferred (2026-10-04)
**Decision:**
- **Builder and manifests.** The corpus builder logic moved from the script into `rag/build.py` so it can be tested. It is driven by committed per-class manifests (`seed/fixtures/rag_manifests/class<NN>.json`). A manifest holds the class, edition id, citation prefix, textbook subdirectory, chapter titles and files, and the topic → chapters map. It never holds text, which keeps D83's copyright posture. `scripts/build_rag_corpus.py` is now a thin CLI with `--class` and `--extractor` options, and it writes a per-chapter report (ok/missing/garbled) to the gitignored `eval_output/`.
- **Pluggable extraction.** PDF extraction goes through `EXTRACTORS`. Only `pypdf` exists so far.
- **Math-garble gate.** Every chapter's extracted text is scored for private-use glyphs, U+FFFD, control characters and lone combining marks. A chapter above `GARBLE_THRESHOLD` (2%) is **skipped and reported, never embedded**.
- **Passage metadata.** `Passage` gains `ncert_class` and `edition_id`.
- **Retrieval queries.** For grade-scoped topics, the query is the topic slug's words plus the step words. Engine `given` strings are maths, which the embedding model reads as noise, and engine step types are generic. Class 5 keeps the exact query its D86 threshold was calibrated on.
- **Class 5 is unchanged, and this was verified.** The old hardcoded chapter map was converted into `class05.json` mechanically. The rebuilt corpus is **identical passage-for-passage** to the previous build, ignoring the new metadata fields; no index rebuild was needed. The maximum garble on the real Class 5 PDFs is 0.07%.

**Why:** Plan flaws 21–23. `pypdf` mangles the math typesetting of upper-grade books. Silently embedding that output would ground generated messages in broken text, an upstream version of exactly what the leakage and readability gates exist to stop. A gate that refuses is the safe default until a math-aware extractor is chosen: Marker/Nougat locally, or Mathpix by API key. That choice is Arnav's (plan Part C #2), so this registers a slot for it rather than picking one.

The hardcoded chapter map could not extend past Class 5. Grade-scoped topic ids (D93) already mean each topic's corpus holds one class's book, so a Class 6 student can't be grounded in Class 11 text. Cross-grade retrieval for prerequisite remediation will be an explicit, deliberate extension rather than something that happens by accident.

**Deliberately not done: pgvector.** The plan proposed moving to pgvector. At the projected scale it isn't needed yet. Roughly 20 books plus exemplars plus solution banks, chunked at about 700 characters, is in the low tens of thousands of 384-dimensional vectors, split per topic. A flat dot product per topic is milliseconds. pgvector would cost a Postgres image change in docker-compose and CI, plus extension availability in deployment (plan Part C #7, unanswered).

The trigger to revisit is retrieval latency over 50 ms at p95, or any single topic corpus over 50k passages. This supersedes the plan's B6 pgvector line; D83's flat-index decision stands, with this threshold attached.

**Affects:**
- New: `rag/build.py`, `curriculum/ids.py` (grade-scoped id helpers, now also used by `skill_id_for`), `seed/fixtures/rag_manifests/class05.json`.
- Changed: `scripts/build_rag_corpus.py` (rewritten), `rag/corpus.py`, `rag/retrieval.py`, `evaluation/rag_eval.py`, `db/repositories/curriculum_repository.py`.
- Tests: `tests/unit/rag/test_build.py`, `tests/unit/curriculum/test_ids.py`.

### D95 — Content scales through seeded parametric generators that emit committed, CAS-validated fixtures; generation is an authoring step, never a runtime one (2026-10-04)
**Decision:** `content/generators.py` adds a registry of named, reviewable Python generators. Each one takes a seeded RNG and template parameters and returns a `Draft`: label, start, milestone nodes and final answer. The `Draft` is built with `content/builders.py`.

Templates live in `seed/fixtures/content_templates/class<NN>/*.json` and specify the template id, generator, count, seed, `ncert_ref` and params.

`scripts/generate_problems.py` expands every template into ordinary problem fixture files, which are committed and reviewed exactly like hand-written ones. The rules:
- **Validation:** every generated problem must pass `validate_engine_problem()` (CAS-checked, D91) before anything is written.
- **No duplicates:** problems are distinct by label within a template.
- **Determinism:** the same template and seed produce byte-identical files.
- **CI staleness check:** CI runs `generate_problems.py --check` in the golden job, so a committed fixture can never drift from its template.

Two shared generators are included for Classes 6–8: `linear_equation_two_step` (optionally with reduced-fraction answers) and `simplify_linear_expression` (with an expanded milestone and a collected milestone). They ship as framework only. **No template is committed in S0**, because each grade's templates come after that grade's chapter audit is confirmed with Arnav (CLAUDE.md Phase-0 rule).

**Why:** Plan flaw 20. The 140 hand-authored Class 5 problems took the whole first build, and roughly 110 more chapters can't be authored that way.

Alternatives rejected:
- Runtime generation (problems invented per session). Content would stop being reviewable and the research log would stop being reproducible. Every problem a child sees must be a reviewed, committed artefact.
- LLM-authored problems. The model is not the arbiter of correctness (D1). An LLM may help *draft* misconceptions and proof reason lists later, always `review_status=pending` (D5), but the arithmetic of a problem comes from code plus CAS validation.

**End-to-end evidence:** tests run every generated equation through the engine verifier (both milestones accepted) and inject the classic "transpose without changing sign" error, which the verifier rejects and the malrule engine classifies as `ALG1`. Generated simplifications accept both milestones.

**Affects:**
- New: `content/generators.py`, `scripts/generate_problems.py`, `seed/fixtures/content_templates/README.md`.
- Changed: `.github/workflows/ci.yml` (staleness check).
- Tests: `tests/unit/content/test_generators.py`.

### D96 — Frontend for Classes 6–12: the MathLive editor, a contract test pinned to real Compute Engine output, KaTeX rendering, a class-level catalog, and a declarative diagram renderer (2026-10-04)
**Decision:**
- **Math input.** `MathStepInput` renders MathLive's `<math-field>` for any frontier node with `input_mode: "math"`. On commit, `math/mathjson.ts` converts the editor's LaTeX into **non-canonical** MathJSON with `@cortex-js/compute-engine`, pinned to exactly `0.147.0`. The client sends `{mathjson, latex}`; the backend reads only `mathjson` (D12/D87).
- **Lazy loading.** MathLive (about 818 kB) and Compute Engine (about 3.9 MB, 1.1 MB gzipped) are lazy chunks. A Class 5 session never downloads them; a Class 6–12 session downloads them on the first math line. MathLive's fonts are copied into `public/mathlive/fonts` by a `predev`/`prebuild` script, so they are served from this app's own origin (no CDN fetch from a child's device). Keypress sounds are off.
- **Word answers.** `choice` nodes render tap-only buttons (D13).
- **Problem solver.**
  - It locks a valid unauthored line (`valid_intermediate_line`) without advancing, and shows "That line is correct — keep going".
  - It sends `previous_line`.
  - Messages are now keyed by locked-line count rather than accepted-step count. This is equivalent for Class 5.
- **KaTeX rendering.** `MathText` renders tutor messages' `$...$` with KaTeX (`trust: false`, `throwOnError: false`); locked math lines use the same renderer.
- **Catalog and grade.** The catalog is now Class → Chapter → Problem and opens on the student's own class. `IdentityPicker` asks for the class (5–12), which is sent as `grade` (D93).
- **Diagrams.** `diagrams/SpecRenderer.tsx` draws a declarative `given.diagram_spec`: number line, coordinate plane (curves are precomputed points, so no maths runs in the browser), polygon, circle, and bar chart. `getDiagramRenderer(topic, given)` prefers it whenever a spec is present. Class 5's per-topic renderers are unchanged.

**The contract is pinned to real output, not assumptions.** `backend/tests/unit/mathexpr/fixtures/compute_engine_0_147_samples.json` holds 48 LaTeX → MathJSON pairs captured from the actual library.
- On the backend, `test_compute_engine_contract.py` converts every pair, checks the literal-form render, and checks that the render round-trips to an equivalent value.
- On the frontend, `math/mathjson.test.ts` checks that its own CE produces exactly those payloads.

A CE upgrade that changes output therefore fails CI on the frontend before it can mis-verify a student. Capturing real output found **five** wrong assumptions in the D88 converter, each fixed and pinned:
1. CE nests `a + b − c` as `Add(a, Subtract(b, c))`. Unflattened, this would have failed the `collected` form check on a correctly simplified answer.
2. A bare comma list arrives as `Delimiter(Sequence, "','")`, not a tuple.
3. `e^x` uses the plain symbol `e`.
4. `\log_2` is an `Lb` head.
5. `\sqrt[3]{27}` was rejected by the power-tower size guard.

**Found only by driving a real browser** (Playwright against uvicorn, real Postgres, real Groq; three bugs, all fixed):
1. **MathLive swallows Enter inside its shadow DOM**, so a bubbling `keydown` listener never fired and no line was ever submitted. Fixed with a capture-phase listener.
2. **React renders `<math-field>` before the lazily imported element is upgraded.** A pre-upgrade `field.value = ""` created an own property that permanently shadowed MathLive's `value` accessor: every read returned `""` while the editor displayed the typed maths. Fixed by reading and writing only through `getValue()`/`setValue()` and never writing before upgrade.
3. **The catalog loaded before the student chose a class** and always defaulted to Class 5. Fixed by waiting for the session.

Also fixed: a latent stale-closure bug in `ProblemSolver`. On turn-budget escalation it read `lastVerdict` from component state, which inside that callback was still the *previous* attempt's verdict. It now reads the attempt's own verdict.

**Live evidence (Class 7, real Groq).** A transposition error (`6x = 14 + 8`) was rejected. The malrule engine classified it as `shared.transpose_without_sign_change`, and Groq's explanation rendered with KaTeX. An unauthored line (`12x + 16 = 28`) was accepted as an intermediate line without advancing. The concept-check reflection fired. Both milestones were reached and the problem showed "Solved". The Class 5 fractions flow behaved exactly as before.

**Operational finding for Arnav (plan Part C #1).** The Groq key is on the `on_demand` tier, limited to **8,000 tokens per minute**. One explaining turn (self-consistency k=3 on decide, plus generate, plus regenerations) uses most of that. Live turns hit HTTP 429: the Groq SDK's backoff kept them working but slow (30–60 s), and once D53's graceful fallback message fired. A classroom pilot can't run on this tier. Options are to upgrade the tier, lower `SELF_CONSISTENCY_SAMPLES`, or route classify/decide to a smaller model. That is Arnav's call; nothing was changed.

**Affects:**
- New frontend files: `math/{mathjson,latex,math-field.d}.ts`, `components/{MathStepInput,MathText}.tsx`, `diagrams/SpecRenderer.tsx`, `scripts/copy-mathlive-assets.mjs`.
- Changed frontend files: `types.ts`, `api/client.ts`, `components/{ProblemSolver,FreeTextStepper,ChatPanel,DiagramPanel,IdentityPicker}.tsx`, `diagrams/index.ts`, `App.tsx`, `index.css`, `package.json`, `tsconfig.json` (`resolveJsonModule`), `.gitignore`.
- New backend files: `mathexpr/mathjson.py` fixes, the CE fixtures, and the contract test.
- Tests: frontend 98, up from 40; backend unit+golden 1147; integration 27.

### D97 — Greek letters, trig, inverse trig, degrees and named angles: one symbol table shared by every path; a numeric answer must be a stated number (2026-10-04)
**Decision:** Arnav asked that every symbol and keyword (θ, cos, sin, ω, Greek letters and so on) be both readable and typeable. New `mathexpr/symbols.py` is the single table used by both parsers, the renderers and the leakage filter.

**Symbol coverage:**
- **Greek letters.** All lowercase Greek letters used as variables, plus the uppercase forms that differ from Latin capitals. π stays the constant. Capital Π is the symbol `CapitalPi`.
- **Matching across sources.** Each letter is matched whether it arrives as a Unicode glyph, a typed name, LaTeX, or MathLive's MathJSON.
- **Compute Engine fix-ups.** Verified against real output, Compute Engine turns plain school letters into named constants: `\gamma`→`EulerGamma`, `\varphi`→`GoldenRatio`, `\zeta`→`Zeta`, `\varepsilon`→`epsilonSymbol`, `\vartheta`→`thetaSymbol`. These are mapped back to the letter, because in school maths each is an angle or a constant of proportionality. Unhandled, a correct line in φ or γ would have been judged against a different number.

**Notation:**
- **Degrees.** `30°` is an unevaluated `30·(π/180)`. It renders back as `30°` / `30^{\circ}` and evaluates exactly (sin 30° ≡ 1/2). The editor sends it as `Degrees(30)`.
- **Trig.** sin, cos, tan, cot, sec, cosec are supported; `csc` prints as NCERT's `cosec`.
- **Inverse trig.** Inverse trig uses NCERT's `sin⁻¹` notation. The editor sends `Apply(InverseFunction(Sin), x)`; text forms `sin^-1 x`, `sin⁻¹x` and `arcsin` are also accepted. `sin²x` means (sin x)².
- **Binomial coefficients.** Supported.
- **Infinity.** Supported.
- **Named angles.** `∠ABC` is a symbol `angle_ABC`, and `∠CBA` is the same angle. This was added after the probe showed `∠A = 60°`, the way Class 6+ students write angle answers, was rejected.
- **Band gating.** The heads are gated by grade band: degrees and angles from Class 6, trig from Class 9, inverse trig and binomials from Class 11.

**Leakage (extends D90):**
- the span tokenizer accepts Greek glyphs, `°` and `∠`;
- LaTeX `^{\circ}`, `\degree` and `\operatorname{cosec}` are normalised before conversion;
- an angle answer such as `θ = 45°` evaluates to π/4, which is not rational, so the degree count itself is also protected. "The angle is 45 degrees" is caught.

**Readability (extends D89):** Greek letter names and trig vocabulary are band vocabulary from Class 9 up.

**Typing:**
- MathLive's virtual keyboard is set to numeric, a school layer (sin…cot, sin⁻¹/cos⁻¹/tan⁻¹, °, π, θ, ∠, roots, fractions, powers, |x|, ≤ ≥ ≠, α β γ), Greek, and alphabetic.
- Typed shortcuts are added for NCERT words MathLive doesn't know: `cosec`, `deg`, `angle`. Greek names typed as words, such as `theta`, are MathLive built-ins.

**Verifier fix found live:** typing the Class 10 question itself (`sin 30° + cos 60°`) "solved" the problem, because `numeric_value` accepted any expression equivalent to the answer. A numeric answer is now a *stated number*:
- a new `number` form (integer, decimal, fraction, mixed number, degree count) is implied for `numeric_value`;
- a re-typed calculation gets `form:number`;
- the seed validator enforces the same rule on authored answers.

**Contract and evidence:**
- **Contract fixture.** The real-Compute-Engine contract fixture grew from 48 to 110 payloads. It covers every Greek letter, both trig notations, degrees, inverse trig, cosec, binomials and named angles, and is pinned on both backend and frontend.
- **Live typing check.** In the real browser with real keystrokes, `3alpha=90deg` became `3α = 90°` and was accepted as the milestone. `α = 30°` solved the problem. The re-typed trig question was rejected, and `1` solved it. There were no console errors.

**Affects:**
- New: `mathexpr/symbols.py`, `frontend/src/math/keyboard.ts`.
- Changed: `mathexpr/{builders,text_parser,mathjson,render,to_mathjson,forms,limits}.py`, `dialogue/math_leakage.py`, `curriculum/profiles.py`, `verification/engine/{matching,validation}.py`, `frontend/src/components/MathStepInput.tsx`.
- Tests: `tests/unit/mathexpr/test_symbols.py`, the extended contract fixtures, and an engine regression test.
- One integration test hardened for isolation: `test_cluster_pending_novel_errors…` now drains the existing backlog first. It failed on a dev database that had seen real sessions.

**Not yet supported (TODO.md #4):** ± ∥ ⊥ △ ∈ ∪ d/dx ∫ lim Σ, matrices and vectors. All of these can already be typed and are rendered. The backend rejects them cleanly ("not allowed at this level") until their step kinds land in S3–S7.

### D98 — Classes 6–12 textbooks in place; four corrupt archive entries replaced from NCERT; pypdf loses formula structure, so Marker/Nougat runs locally when needed (2026-10-04)
**Decision:** Arnav supplied 11 archives. They were extracted, flattened, into gitignored `backend/data/ncert_raw/textbook/class06/` … `class12/`, keeping NCERT's own file codes (`fegp1xx` for Class 6, `gegp1xx/2xx`, `hegp1xx/2xx`, `iemh1xx/2xx`, `jemh1xx`, `kemh1xx`, `lemh1xx/2xx`). Per-class RAG manifests will map chapter numbers to these files (D94).

**Corrupt entries.** Four entries were corrupt inside the archives themselves:
- `class 10.zip`: `jemh114` (Ch 14 Probability) and `jemh1a1`;
- `class 11.zip`: `kemh1a2` and `kemh1an`.

All four were re-downloaded from `ncert.nic.in/textbook/pdf/` and validated (they open, and page counts are sane).

**Result:** 112 PDFs, 2,954 pages, all open.

**Extraction finding.**
- The D94 garble gate flags 6 chapters: `gegp201`, `jemh102`, `jemh108`, `lemh102`, `lemh103`, `lemh104`.
- More importantly, a low garble score does **not** mean the maths survived. On "passing" chapters, `pypdf` keeps prose but flattens structure:
  - Class 11 trigonometry `cot x = cos x / sin x` comes out as `cot x = cos sin x x`;
  - Class 12 integrals scramble `d/dx`.

So formula-bearing grounding for roughly Class 8–9 onward needs a math-aware extractor. Arnav's decision is to run **Marker or Nougat locally, when required**; it registers into `rag/build.py`'s `EXTRACTORS`.

The garble gate stays as the minimum. A structural-loss heuristic should be added when the first math-heavy grade is built.

**Affects:** local data only (gitignored, never committed, per D83). Recorded in `TODO.md` #3.

### D99 — Per-class content specs plus one build pipeline; Class 6 (Ganita Prakash) built; per-grade audits proceed without stopping, per Arnav's 2026-10-04 instruction (2026-10-04)
**Decision (process):** Arnav instructed that Classes 6–12 be built continuously: stop only when a decision is genuinely required or something is missing; commit and run every test after each class. That instruction **supersedes**, from Class 6 onward, CLAUDE.md's "confirm the Phase-0 topic choice before locking it in" stop for per-grade treatment audits.
- Each class's chapter-by-chapter audit is instead recorded in its spec module's docstring and in that class's ARCHITECTURE entry, so it stays reviewable after the fact.
- Every treatment choice follows the split already approved for Class 5 (D20/D41) and in the plan:
  - procedural chapters → `full_step`;
  - recognition, reading and construction chapters → `answer_check`;
  - theorem chapters → `structured_proof`.

**Decision (pipeline):**
- **Specs.** `content/spec.py` defines `ClassSpec` → `Chapter`(treatment, PDF file) and `Topic`. A `Topic` carries step-type hints, misconceptions, topic malrules, templates and prerequisites. One reviewable module per class (`content/classes/cNN.py`) is the single source of all of that class's content.
- **Emit.** `emit_class()` writes the ordinary fixtures every loader already reads: curriculum (D93), step types, misconception bank, malrules (D92), content templates (D95) and the RAG manifest (D94).
- **Build.** `scripts/build_content.py` emits the fixtures, expands templates into CAS-validated problems, and cross-checks the wiring:
  - every node's step type is declared by its topic;
  - every misconception's step type exists;
  - every malrule names a real transform and misconception.

  It removes orphaned files, and CI runs it with `--check`, which replaces D95's `generate_problems --check`.
- **Generator library.** `content/library/` holds domain modules: `arithmetic`, `geometry`, `data`, and `bank` (authored question/answer items for answer-check chapters, kept as data in the spec).
  - Step-type convention: `working` and `answer`, defaulted by `builders.node`.
  - A numeric answer the student may work towards is an `expression` node with a `number`/`reduced_fraction`/`prime_factorization` form, so free working lines are accepted and only a stated answer finishes. A one-shot fact is `numeric_value`.
- **Walkthrough test.** `tests/unit/content/test_every_problem_walkthrough.py` is the per-class regression net. For **every** engine problem it checks that:
  1. the authored solution, submitted exactly as MathLive would send it, walks node by node to the end;
  2. a perturbed first step is never accepted as that step;
  3. step types and misconception topics are wired.

**Supporting changes:**
- **New forms:** `common_denominator`, `prime_factorization`.
- **Builder change:** `builders.neg` keeps `−(−3)` literal instead of folding it, and the renderer keeps its brackets, so integer work and its malrules see what the student wrote.
- **New transforms:** `subtract_negative_as_subtract` (`a − (−b)` → `a − b`) and `add_negative_ignore_sign`.
- **Class 5 harness scoping:** `load_legacy_problems()` scopes the Class 5 calibration/bug-injection harness and its renderers to the problems they were built for. The Class 5 count tests are scoped to legacy topics, and the integration seed-count test now derives its expectations from the loaders.

**Class 6 audit** (Ganita Prakash, 10 chapters; topic skills prerequisite-linked to Class 5):

| Ch | Title | Treatment | What's built |
|---|---|---|---|
| 1 | Patterns in Mathematics | full_step | arithmetic sequences (difference → next term), squares, triangular, odd sums |
| 2 | Lines and Angles | full_step | angle-type choice; unknown angle on a line / at a point / in a right angle |
| 3 | Number Play | answer_check | digit sums |
| 4 | Data Handling and Presentation | answer_check | bar-graph reading (`diagram_spec`) |
| 5 | Prime Time | full_step | prime factorisation (form-checked); prime/composite |
| 6 | Perimeter and Area | full_step | formula line → value, with a rectangle diagram |
| 7 | Fractions | full_step | unlike-denominator ± (common-denominator step → reduced answer); simplest form |
| 8 | Playing with Constructions | answer_check | facts behind constructions (drawing is on paper) |
| 9 | Symmetry | answer_check | lines and order of rotational symmetry of regular polygons |
| 10 | The Other Side of Zero | full_step | integer ± with free working; two integer malrules |

**Result:** 97 problems. All 97 walk through the real verifier and every perturbed first step is rejected. The RAG corpus and index were built from the Class 6 PDFs, and the garble gate passes for all 10 chapters. Spot-checked retrieval returns on-topic passages (cosine 0.48–0.61).

**Affects:**
- New: `content/{spec.py, library/, classes/}`, `scripts/build_content.py`, `tests/unit/content/test_every_problem_walkthrough.py`.
- Changed: `content/{builders,generators}.py`, `mathexpr/{forms,builders,render}.py`, `classification/malrules/transforms.py`, `seed/loader.py`, `scripts/run_calibration.py`, `.github/workflows/ci.yml`, and the Class 5 count tests.
- Fixtures generated under `seed/fixtures/{curriculum,step_types,misconception_bank,malrules,content_templates,rag_manifests,problems}`.

**Supersedes:** CLAUDE.md's per-grade audit confirmation stop, from Class 6 onward, by Arnav's explicit instruction.

### D100 — Class 7 (Ganita Prakash Parts 1–2) built; `/` now binds to the factor before it in the text grammar (2026-10-04)
**Class 7 audit** (15 chapters; Part 2's chapters are numbered 9–15 to follow on from Part 1):

| Ch | Title | Treatment | What's built |
|---|---|---|---|
| 1 | Large Numbers Around Us | full_step | lakh/crore conversions; large-number ± |
| 2 | Arithmetic Expressions | full_step | order of operations and brackets; minus-bracket malrule |
| 3 | A Peek Beyond the Point | full_step | decimal ± (`decimal` form) |
| 4 | Expressions using Letter-Numbers | full_step | substitution; expand → collect; distribution malrule |
| 5 | Parallel and Intersecting Lines | full_step | vertically opposite / linear pair / corresponding / alternate / co-interior unknowns |
| 6 | Number Play | answer_check | parity of sums and products |
| 7 | A Tale of Three Intersecting Lines | full_step | third angle (working line → answer); triangle inequality |
| 8 | Working with Fractions | full_step | ×, and ÷ via a reciprocal-product step (new `fraction_product` form); two new malrules (no reciprocal; flipped the dividend) |
| 9 | Geometric Twins | answer_check | congruence criteria; RAG chapter skipped by the garble gate (2.3%) |
| 10 | Operations with Integers | full_step | integer ×/÷; sign-rule malrule |
| 11 | Finding Common Ground | full_step | HCF/LCM |
| 12 | Another Peek Beyond the Point | full_step | decimal ×/÷ |
| 13 | Connecting the Dots | full_step | mean (total/count line, new `fraction` form → answer in simplest form); median (sorted list → middle) |
| 14 | Constructions and Tilings | answer_check | polygon angles and tiling facts |
| 15 | Finding the Unknown | full_step | one- and two-step linear equations; transpose and divided-the-wrong-way malrules |

**Result:** 142 problems. Every topic is prerequisite-linked to Class 5–7 skills.

**Bugs the walkthrough harness caught before commit:**
1. **Unreduced mean accepted as the answer.** The mean's final step used the generic `number` form, which an unreduced `168/6` also satisfies. The student's working line was therefore accepted as the final answer. The final step now requires `reduced_fraction`.
2. **Text grammar lost fraction grouping (6 of 10 fraction-division problems failed).** The text grammar parsed `8/4 * 4/7` as one flat four-factor product, while MathLive sends `Multiply(Divide(8,4), Divide(4,7))`. The authored milestone and real student input disagreed in literal form, so the reciprocal-product step could never be matched. `/` now binds to the factor before it, in `text_parser.parse_term`. The only visible change elsewhere is that `6 × 4 ÷ 2` renders as `6(4/2)`, which has the same value and reparses identically. The Compute Engine contract fixtures are unaffected.

Also fixed: `evaluate_arithmetic` used `eval` on its own templates. It now evaluates with the CAS, per D24's no-eval rule.

**Affects:**
- New: `content/library/{numbers7,algebra7}.py`, `content/classes/c07.py`.
- Changed: `mathexpr/{forms,text_parser}.py`, `classification/malrules/transforms.py`.
- Fixtures and the Class 7 RAG corpus/index generated.

### D101 — Class 8 (Ganita Prakash Parts 1–2) built; equation domains; percentages in leakage and input (2026-10-04)
**Class 8 audit** (14 chapters; Part 2's chapters are numbered 1–7 in the book and 8–14 here, following Part 1, as in D100):

| Ch | Title | Treatment | What's built |
|---|---|---|---|
| 1 | A Square and A Cube | full_step | square and cube roots (`integer` form); perfect-square choice |
| 2 | Power Play | full_step | product/quotient/power laws with a new `single_power` answer form; standard form asks for the exponent n; new `power_of_power_added` malrule plus the shared exponents-multiplied one |
| 3 | A Story of Numbers | answer_check | Roman numerals, place value, binary |
| 4 | Quadrilaterals | full_step | fourth angle from the 360° sum; properties bank (class inclusion) |
| 5 | Number Play | answer_check | divisibility by 3, 4, 6, 8, 9, 11 |
| 6 | We Distribute, Yet Things Multiply | full_step | expand binomial products and (x + a)²; square-of-sum malrule |
| 7 | Proportional Reasoning-1 | full_step | unitary method (working line → answer); ratio in simplest form |
| 8 | Fractions in Disguise | full_step | percentage of, as a percentage, percentage change |
| 9 | The Baudhayana-Pythagoras Theorem | full_step | `c² = a² + b²` → `c² = N` → `c = v` over the positive domain; triple check |
| 10 | Proportional Reasoning-2 | full_step | inverse proportion |
| 11 | Exploring Some Geometric Themes | answer_check | Euler's formula F + V − E = 2 (fractals are drawn on paper) |
| 12 | Tales by Dots and Lines | full_step | range and mean |
| 13 | Algebra Play | full_step | unknown on both sides; transpose malrule |
| 14 | Area | full_step | parallelogram, triangle, trapezium |

**Result:** 140 problems, 14 skills, 21 misconceptions, 6 topic malrules, RAG corpus and index (no chapter tripped the garble gate).

**Equation domains (new `StepCheckSpec.domain`: unset = reals, `positive`, `nonnegative`).**
- **Problem:** over the reals, `c² = 100` has solutions {−10, 10}, so `c = 10` is *not* solution-set-preserving and the engine rejected the correct Pythagoras step.
- **Decision:** a step can declare where its unknown lives. `relations_equivalent`/`is_valid_transform` solve over that set, and the intermediate-line check uses the domain of the frontier node that allows intermediates. The field is optional (None = reals), so existing fixtures are byte-identical.
- **Rejected alternatives:**
  - accepting any root that is a *subset* of the reals solution set — this would also accept `c = −10`;
  - a special "take the positive root" transform — too narrow, since speeds, counts and rates need the same thing at Classes 9–12.
- `c = −10` is still rejected under `positive`.

**Percentages.**
- **Input:** the pinned Compute Engine (0.147.0) sends `40\%` as the number `0.4`, already divided by 100. This is now pinned in the shared contract fixture. A percentage answer is therefore authored as the fraction it denotes (`numeric_value` 2/5), and the hint tells the student to type the % sign; typing 40 without % is wrong.
- **Leakage:** `extract_numbers` reads "40%", "40\%" and "40 percent" as 2/5, so a tutor draft saying "it's 40%" is caught for a protected 2/5.

**Also:**
- `build_content.py` now fails on an unknown prerequisite skill. Before, only the DB loader caught it.
- The `single_power` form: one integer or letter base to one integer exponent. `2048` for `2^5 × 2^6` is a true intermediate line but doesn't finish the problem.

**Affects:**
- New: `content/library/class8.py`, `content/classes/c08.py`.
- Changed: `mathexpr/{equivalence,forms}.py`, `schemas/step_schema.py`, `verification/engine/{matching,verifier,validation}.py`, `dialogue/math_leakage.py`, `classification/malrules/transforms.py`, `scripts/build_content.py`.
- Fixtures and the Class 8 RAG corpus/index generated.

### D102 — Structured two-column proofs: `proof_step` check kind (2026-10-04)
**Decision:** a proof line is a *statement* (typed in MathLive) plus a *reason* picked from the problem's closed `given["reasons"]` list. It is verified deterministically; the LLM never judges a proof step (D1).
- **New value type.** `FactValue` represents `∥ ⊥ ≅ ~` between segments and triangles. A segment `AB` is the product of its two points, which is exactly what the editor sends. A triangle is `Triangle(A,B,C)`. The relevant Compute Engine 0.147 heads (`Parallel`, `Perpendicular`, `TildeFullEqual`, `Tilde`, `Triangle`, `Conjugate` for overline) are pinned in the contract fixture. They are allowed from Class 9 up.
- **Statement equivalence** (`mathexpr/geometry.py`) compares claims after canonicalising names (`BA` = `AB`, `∠CBA` = `∠ABC`):
  - for relations, the differences must be proportional;
  - for parallel and perpendicular, the line pairs must match;
  - for congruence and similarity, the vertex correspondence must match, in either order.
- **The proof graph is a dependency graph.** A node's premises are the nodes that point at it. The frontier is "every unproved statement whose premises are proved", so independent steps can come in any order.
- **Verdicts:**
  - accepted;
  - `proof:wrong_reason`;
  - `proof:premise_missing` (the conclusion was stated before its premises);
  - `proof:correspondence` (the right triangles with the wrong vertex order);
  - restated given: accepted, but nothing advances;
  - anything else is passed through, because there is no full fact base to call it wrong (D2).
- **Classification:** verifier notes map deterministically to the `<topic>.<error>` misconceptions, with no LLM call.
- **Leakage:**
  - protected statements are caught in symbols, LaTeX or words ("triangle ABC is congruent to triangle CDA");
  - the reason is protected through `correct_fields`, except "Given";
  - the visible goal statement is exempt.
- **Frontend:** a statement editor plus a reason `<select>`, the given facts listed, the reason shown on each locked line, and a new declarative `figure` diagram (labelled points, segments, circles).
- **Rejected:** a full deductive fact closure. It would need per-figure fact bases and expert review at a scale we can't support yet. A closed reason list with authored alternatives keeps the verifier exact. A missing alternative is a content bug.
- **Affects:** `mathexpr/{values,geometry,text_parser,mathjson,to_mathjson,render,equivalence}.py`, `verification/{frontier.py,engine/proof.py,engine/verifier.py,engine/validation.py,engine/protection.py}`, `dialogue/{math_leakage,orchestrator}.py`, `classification/{classifier.py,malrules/*}`, `api/routes/{problems,sessions}.py`, `content/{builders.py,library/proofs.py}`, frontend `ProblemSolver`/`FreeTextStepper`/`frontier`/`SpecRenderer`.

### D103 — Class 9 (Ganita Manjari Parts 1–2) built (2026-10-04)
**Class 9 audit** (14 chapters):
- `full_step`: coordinates/distance, linear polynomials, real numbers/surds, identities/factorisation, perimeter and area (Heron, circle), probability, sequences (AP/GP), combined data, two-variable lines/slope, surface area and volume.
- `structured_proof` (D102): Circles (Ch 5) and Quadrilaterals (Ch 12), plus their numeric chord and angle exercises.
- `answer_check`: Propositions and Converses, World of Algorithms (Euclid HCF).

**Result:** 154 problems, 16 skills, including 7 authored proofs.

**New capabilities:**
- **`simplest_exact` form:** a reduced number times one π or one square-free √k, e.g. `49π` or `2√5`.
- **Two-variable linear equations are now decided exactly** by coefficient proportionality. They were previously "undecided" and passed through, so `y = 2/3x + 2` was accepted for `2x + 3y = 6`.

**Bugs fixed:**
- **`-1/2` failed the fraction and number forms.** It parses as (−1)·2⁻¹, which those forms didn't recognise.
- **`_public_given` hashed every `given` value,** so any list or dict raised and the problem could not be opened. This affected proof reasons and **every Class 6 bar-chart `diagram_spec`**, which returned HTTP 500. It was caught by the new integration test.

**RAG:** the Class 9 corpus and index are built and pass the garble gate. However, pypdf still flattens display formulas (exponents, fractions). Marker/Nougat (TODO #3) remains the fix.

### D104 — Class 10 (rationalised Mathematics) built; systems, "or" lists and root sets (2026-10-04)
**Class 10 audit** (14 chapters):
- **Old edition.** Keyed `ncert.c10.mathematics.2023`. A new book becomes a new edition (plan flaw 27).
- **`full_step`:** real numbers (HCF × LCM), polynomials (zeros, sum and product), pairs of linear equations, quadratic equations (factorisation, discriminant), APs (term, sum, which term), coordinate geometry (distance, section formula, midpoint), trigonometry (ratios, standard angles), heights and distances, tangent length, sectors and arcs, combined solids, grouped mean and mode, two-dice probability.
- **`structured_proof` (D102):** similarity by AA (Triangles, Ch 6) and equal tangents by RHS (Circles, Ch 10).
- **Result:** 139 problems, 15 skills.

**Linear systems (`mathexpr/systems.py`).**
- A problem whose `start` is a comma list of equations is a **system** ("and").
- Every line must follow from the system itself, not from the previous line. For two independent linear equations this is exact: a linear line is implied exactly when the unique solution satisfies it.
- So elimination results, `y = 3` first, or a restated equation are all valid. `x = 3` or `x + y = 6` is wrong.
- The answer is a `tuple`. `x = 2, y = 3` is read as `(2, 3)`, with unknowns in alphabetical order.
- **Rejected:** authoring every elimination/substitution path as milestones. The combinations are unbounded, and the consequence test is both exact and simpler.

**Quadratics.**
- A comma list written after a *single* equation is an **"or"**. `x - 2 = 0, x - 3 = 0` is valid when the union of its solution sets equals the equation's.
- `factored` now also reads `(x - 2)(x - 3) = 0`, i.e. a factored side against zero.
- Root sets accept `x = 2, x = 3`.
- A correct *partial* list (`x = 2`) is a true, non-advancing line, so it is not called wrong (D2). A brace set `{2}` still claims to be the whole answer and stays wrong.
- Root-set nodes allow intermediate lines.

**Leakage:** each number of a protected root set or solution pair is now protected ("the roots are 2 and 3").

**Not done:**
- **±** (quadratic formula) still has no step kind. Discriminant problems use perfect squares or ask for the nature of the roots (TODO #4).
- **Proof alternatives** need "any k of" premises (TODO #5a).

**RAG:** Ch 2 (`jemh102`) and Ch 8 (`jemh108`) still fail the garble gate, so they have no textbook grounding. Marker on this machine (no GPU, 7.7 GB RAM) is doubtful (TODO #3).

**Affects:**
- New: `mathexpr/systems.py`, `content/library/class10.py`, `content/classes/c10.py`.
- Changed: `mathexpr/forms.py`, `verification/engine/{matching,verifier}.py`, `dialogue/math_leakage.py`.

### D105 — Class 11 (rationalised Mathematics) built; complex numbers, a + bi form (2026-10-04)
**Class 11 audit** (14 chapters, all `full_step`):
- **Edition:** old, keyed `ncert.c11.mathematics.2023`.
- **No proof chapters:** Mathematical Reasoning was removed in the rationalised book.
- **What's built:**
  - sets (operations as set answers, counting subsets) and functions (values);
  - radians and compound angles;
  - complex numbers (×, ÷ and modulus in a + bi form; quadratics with complex roots) and linear inequalities (sign flip, shared malrule);
  - permutations and combinations, binomial coefficients, GP sums;
  - straight lines (point-slope form, point-to-line distance) and conic features (circle centre, parabola focus and latus rectum);
  - 3D distance, limits, derivatives, variance, P(A or B).
- **Answer by result:** where the notation (d/dx, lim, ⁿCᵣ, ∪, intervals) has no step kind yet, the student types the result (TODO #4).
- **Result:** 129 problems, 14 skills. All 14 chapters pass the garble gate, but display formulas are still flattened (D98, TODO #3).

**Changes:**
- **Typed `i` → imaginary unit.** The editor sends `3i` as `InvisibleOperator(3, "i")`, which used to become a *real* symbol `i`, so complex arithmetic would have been checked as algebra. It now maps to `sympy.I`, matching the text grammar's existing convention, like `e`. Pinned in the contract fixture.
  - Trade-off: `i` can no longer be a variable name. No NCERT 6–12 exercise in scope uses one.
- **`complex_standard` form:** each part simplest-exact; one real and one imaginary term.
- **`simplest_exact` changes:**
  - it now rejects degree literals. `18·π/180` is our tree for `18°`, so "18°" had passed as a radian answer; the working line is now authored as `18/180·π`;
  - it accepts pure reduced rationals written as a negation (`-7/29`).
- **`solved_for` covers inequalities** (`x < 4`, `4 > x`).
- **Known limitation:** relations over the reals can't express complex solution sets (`x² + 4 = 0` and `x = 2i` both have the empty real solution set). So complex-root problems have no `start` and no intermediate lines; the answer is the root set.

**Affects:**
- New: `content/library/class11.py`, `content/classes/c11.py`.
- Changed: `mathexpr/{mathjson,forms}.py`.

### D106 — Class 12 (rationalised Mathematics, Parts I–II) built; matrices, unit vectors, antiderivatives (2026-10-04)
**Class 12 audit** (13 chapters, all `full_step`; Part II numbered 7–13 here):
- **Edition:** old, keyed `ncert.c12.mathematics.2023`.
- **What's built:**
  - composition of functions; principal values (radians, `simplest_exact`, so degree counts are rejected — D105);
  - matrix + / × / scalar and 2×2 inverses; determinants (2×2 and 3×3 with a working line);
  - chain rule; tangent slopes, extrema and rates;
  - indefinite and definite integrals; area under a curve; differential equations (order, and general solutions `y = F(x) + C`);
  - vectors (magnitude, ·, ×, +) and the angle between lines;
  - LPP at corner points; conditional probability and Bayes.
- **Result:** 115 problems, 13 skills.

**Matrices.**
- The editor's `bmatrix` template sends `Matrix(List(List…), "'[]'")`. It is converted to a bracket list of equal-length bracket rows, `[[1, 2], [3, 4]]`, which is also the authoring text.
- Compared with the ordered `tuple` check, elementwise.
- Rendered as a KaTeX `bmatrix`; `to_mathjson` emits `Matrix` again.
- **Rejected:** a new matrix value type. A nested ordered sequence already has exactly the right equivalence, so a new type would duplicate it.

**Unit vectors.** `\hat{i}` arrives as `OverHat("i")` and becomes the symbol `ihat`, so `2î + 3ĵ − k̂` is an ordinary linear expression for equivalence and forms. The `i` inside `OverHat` is a name, not the imaginary unit (D105). The text grammar reads `î ĵ k̂` and `ihat`.

**`antiderivative` check kind.**
- A line `F(x) + C`, or `y = F(x) + C`, is right when its *derivative* equals the authored antiderivative's derivative and it contains the arbitrary constant `C`. So `(x³ + 6)/3 + C` is right, and `x³/3` alone is `wrong_form` with failed form `plus_constant`.
- Leakage protects the antiderivative *without* `+ C` too.
- **Rejected:** expression equivalence against `x³/3 + C`. It would mark every other valid antiderivative wrong (false negatives, D2).

**Frontend:** a new keyboard layer with ∥ ⊥ △ ≅ ~ ∠, 2×2 and 3×3 matrix templates, î ĵ k̂ and i, plus typed shortcuts (`parallel`, `perp`, `cong`, `triangle`, `ihat`, …). Every key's payload is pinned in the contract fixture.

**RAG:** `lemh102`–`lemh104` (inverse trig, matrices, determinants) still fail the garble gate (TODO #3).

**Affects:**
- New: `content/library/class12.py`, `content/classes/c12.py`.
- Changed: `mathexpr/{symbols,text_parser,mathjson,to_mathjson,render}.py`, `schemas/step_schema.py`, `verification/engine/{matching,protection}.py`, `dialogue/math_leakage.py`, frontend `math/keyboard.ts`, walkthrough harness (antiderivatives are perturbed by scaling: F + 1 + C is still right).

### D107 — Math-glyph normalisation replaces Marker/Nougat for textbook extraction (2026-10-04)
**Problem.** Six chapters failed the garble gate, so the tutor had no textbook grounding for them:
- Class 10 Ch 2 and Ch 8;
- Class 12 Ch 2–4;
- Class 7 Ch 9.

The plan (TODO #3) was to run Marker or Nougat locally. But this machine has 7.7 GB of RAM (2.1 GB free at the time) and no GPU. That makes Marker's model stack on CPU impractical, and the D86 run had already hit memory limits.

**Finding.** Profiling the rejected characters showed the text was never lost, only *mis-encoded*. Three deterministic encodings accounted for every rejected character:
1. Adobe Symbol font codes in the private-use area. U+F02D is −, U+F03D is =, U+F071 is θ, U+F0D0 is ∠.
2. Large-bracket drawing pieces (U+F8EB–F8FB, and Symbol E6–FE) for tall parentheses and matrix brackets.
3. U+0007 used as a word space.

**Decision.** `rag/glyphs.py` maps them back with the published Symbol encoding:
- each top bracket piece becomes one bracket, and extensions are dropped;
- U+0007 becomes a space.

It runs inside the `pypdf` extractor, before the garble gate.

**Result:** all six chapters now score ≤0.0004 garble, and every chapter of Classes 6–12 passes. The corpora and index for Classes 6–12 were rebuilt. Class 5's corpus was left unchanged so its D86 RAG calibration still holds.

**Rejected alternatives:**
- **Marker/Nougat on this machine:** the RAM and GPU limits above.
- **Mathpix:** a paid external service for text we already have.
- **Lowering the gate threshold:** that would embed unreadable glyphs.

**Remaining limit:** detached sub- and superscripts (`x2` for x²) are a layout problem that this fix can't solve. The text is still readable.

**Supersedes:** the extractor half of TODO #3. An OCR backend can still register in `EXTRACTORS` later if scanned books arrive.

**Affects:** new `rag/glyphs.py`; `rag/build.py` (`extract_pages_pypdf`); rebuilt (gitignored) corpora and index.

### D108 — Typing ∫, d/dx, lim, Σ and ± with templates whose limits are boxes (2026-10-04)
**Request (Arnav):** make quadratics, integrals, limits and similar typeable. Use an on-screen keyboard with these symbols, with the limits as text boxes, like integral-calculator.com.

**Decision — templates, not a parser.** A new "∫ lim ±" keyboard layer inserts templates. Each limit, point and variable is a MathLive placeholder box, and Tab moves between boxes:
- ∫ dx;
- ∫ₐᵇ dx (lower and upper limit boxes);
- d/dx(…);
- lim with "variable → point" boxes;
- Σ with index, lower and upper boxes;
- ±, and a quadratic-formula template;
- ∞, eˣ, ln, logₐ.

This gives the integral-calculator experience — fill in "from 0 to 1" — inside the same step editor. The editor still sends structured MathJSON, never text to parse (D12):
- `Integrate(f, Tuple(x, a, b))`;
- `D(f, x)`;
- `Limit(Function(f, x), a)`;
- `Sum(f, Tuple(k, a, b))`;
- `Measurement(a, b)` for ±.

These payloads are verified against Compute Engine 0.147 and pinned in the contract fixture. The quadratic-formula template uses explicit `·` and brackets so filled-in numbers never run together (4·1·6, not "416").

**Backend.**
- **Unevaluated objects.** The converter builds sympy `Integral` / `Derivative` / `Limit` / `Sum` and keeps them *unevaluated*, so `∫₀¹ x² dx` is "the integral", not the number. A restated question therefore never passes the `number` form.
- **Claimed values.** A line `∫₀¹ x² dx = 1/3` (also `lim … = 4`, `d/dx(x³) = 3x²`, `∫ x² dx = x³/3 + C`) claims its right-hand side. It is accepted only if the statement is itself true, so `= 1/2` is wrong.
- **± lines.** A line with one ± becomes its two lines: `x = (5 ± √13)/2` is the root list → the root set. ± is allowed from Class 10. More than one ± per line fails cleanly.
- **Time-boxed evaluation (new `mathexpr/calculus.py`).** Evaluating ∫, lim and Σ can run unboundedly (Risch, Gruntz). It now runs in a killable worker process with a 2 s budget. A timeout, or sympy leaving the result unevaluated, raises `CalculusTimeoutError`, a `ValueError` that every equivalence path already treats as *undecided*: passed through, never called wrong (D2). Derivatives stay in-process.
- **Authoring grammar** gains `integrate(f, x[, a, b])`, `diff(f, x)`, `limit(f, x, a)`, `sum(f, k, a, b)` and `infinity`. Renders round-trip through it (the D96 contract); the LaTeX render is the textbook notation.
- **Content.** Class 10 gains "Solve by the quadratic formula" with irrational roots (5 problems). The Class 11–12 calculus hints point at the new keys.

**Rejected alternatives:**
- **A separate integral-calculator-style form** (function box + bounds boxes outside the editor): it splits one step into a form, and the placeholders already give boxed limits inline.
- **Parsing a typed "int(...)":** it would violate D12.
- **Evaluating ∫ and lim eagerly:** forms could then no longer tell "restated the question" from "answered it".

**Not done:** intervals (`x ∈ (2, 5]`) and set-builder notation (TODO #4).

**Affects:**
- New: `mathexpr/calculus.py`, frontend `math/keyboard.test.ts`, `tests/unit/verification/engine/test_calculus_lines.py`.
- Changed: `mathexpr/{mathjson,to_mathjson,render,builders,text_parser,equivalence}.py`, `verification/engine/matching.py`, frontend `math/keyboard.ts`, `content/library/class10.py`, `content/classes/c1{0,1,2}.py`.

### D109 — Recalibration for every class (deterministic stages) and an offline evaluation suite; Groq-bound evaluations deferred (2026-10-04)
**Request (Arnav):**
1. Recalibrate the accuracy scores for every class.
2. Add a TODO for RAGAS and the other metrics the Groq API limits.
3. Run every evaluation that isn't constrained by Groq.

**Calibrated stages.**
- **`verify_engine` (new).** The Classes 6–12 engine verifier, binned by grade band × verdict tier. The tier pooled over bands is the fallback key (`calibrate_binned_first`).
  - **Data:** 7,422 cases over all 916 engine problems. Truth is fixed by construction:
    - valid: milestone, skip-ahead, swapped sides, scaled intermediate, correct choice, proof line with an accepted reason, restated given;
    - invalid: +1 / negated slips, every eligible malrule's rewrite, wrong choice, wrong reason, premise missing, correspondence swap, false statement, malformed.
  - **Independent oracle:** truth is cross-checked with plain-sympy `simplify` and `solveset`, never the verifier's own matcher. Ambiguous cases are dropped.
  - **Result:** OOF ECE 0.0015, Brier ≈ 0, AUROC 1.0, against raw ECE 0.012. There are no verdict errors outside the passthrough tiers. The passthrough tiers (unrecognised proof statements, undecided maths) are 1–4% correct; this quantifies D2's false-negative bias for Classes 6–12, as D86 did for Class 5.
- **`classify_malrule` (new).** Bayes posteriors from sensitivity and false-fire rate (prior 0.5, with a Monte Carlo 95% CI) for every malrule (keyed by each spec's bug code through its transform) and every proof-error code.
  - **Data:** 5,119 invalid cases.
  - **Control choice:** +1 slips are the neutral controls. A negated answer *is* the sign-flip rewrite, so it isn't counted as a false fire.
  - **Weakest rules:** `divide_fractions_without_reciprocal` posterior 0.91 (3 false fires on 44 cases); `divide_fractions_flip_dividend` 0.98 (2 misses).
- **Class 5:** `verify` and `classify_rule` were refitted with the same method as before (D86), giving OOF ECE 0.0007.
- **Runtime:** `score_verify` / `score_classify_rule` route Class 6–12 to these calibrators. A Class 6–12 score is never computed with Class 5's calibrator, and the reverse never happens.

**Verifier bugs the calibration found (fixed):**
1. **Huge-number equality.** `5^36 + 1` was accepted as equal to `5^36`, because of a relative numeric tolerance. Exact rationals now compare exactly (`_evaluate` keeps them exact; `_close` compares them by `==`).
2. **Swapped general solution.** `x³ + C = y` was rejected for a differential-equation general solution; the sides can now be either way round.

**Offline evaluation suite (`scripts/run_offline_evals.py` → `docs/evaluation/offline_eval_report.md`).** These are the evaluations Groq does not limit, run for Classes 5–12:
- **Retrieval with chapter-level silver labels**, with all of a class's passages pooled. Hit@1 is 0.62–0.97; Class 5 is lowest at 0.62.
- **Leakage gate:** recall 0.93–0.97 and false-positive rate ≤0.3%, after the fixes below.
- **Readability gate** on authored child-facing tutor turns.

**Leakage-gate fixes the offline evaluation drove:**
1. A protected number that carries a form (`5/6` *reduced*) is now checked structurally — same value **and** in the form. Before, the question's own `10/12` made its value "visible" and exempted the answer.
2. A draft that names *every* option of a `choice` node (re-reading "prime or composite?") no longer counts the answer word as leaked. `visible_choices` is threaded from the sessions route through the orchestrator.
3. A "yes"/"no" answer counts only when said as an answer (it opens the message or a sentence), not in "with no gaps".
4. Math spans with a dangling prose dash are retried with it trimmed.

**Deferred (TODO #10):** RAGAS, judged retrieval relevance (the `textbook_lookup` calibrator and threshold), `classify_llm`, `decide` and `generate` calibration, the LLM-judge dialogue rubric, the behavioural harness, per-band structured-output reliability, and human-agreement subsets. Each needs hundreds to thousands of Groq calls, which the on-demand tier rate-limits (TODO #1).

**Finding surfaced, not changed:** 36% of Class 5's authored tutor lines exceed FK 5. This is pre-existing D9 behaviour and Class 5 is regression-pinned, so it is flagged for review in TODO #10 rather than altered.

**Affects:**
- New: `evaluation/engine_eval.py`, `scripts/run_offline_evals.py`, `docs/evaluation/offline_eval_report.md`.
- Changed:
  - `calibration/{artifact,scoring}.py`, `scripts/{run,report}_calibration.py`, `seed/fixtures/calibration/calibration.json`, `docs/evaluation/confidence_report.md`;
  - `mathexpr/equivalence.py`;
  - `verification/engine/matching.py`;
  - `dialogue/{leakage_filter,math_leakage,orchestrator}.py`, `api/routes/sessions.py`.
