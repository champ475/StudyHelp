# Pipeline confidence: definition, estimation, and evaluation

**Status:** implemented (ARCHITECTURE.md D86, 2026-09-24). Supersedes the derivation rules of D84.
**Numbers:** every figure a paper cites comes from the generated report [`docs/evaluation/confidence_report.md`](evaluation/confidence_report.md), which is rendered from the committed artifact `backend/src/studyhelp/seed/fixtures/calibration/calibration.json`. Don't copy numbers from this file. It explains how they are produced.

This document is written so its sections can be lifted into the paper's Methods ("Pipeline confidence estimation") and Evaluation ("Calibration and RAG evaluation") sections.

---

## 1. Why D84's scores could not be reported

D84 put a confidence number on every pipeline stage. Most of those numbers were set by hand, and none was checked against how often the stage was actually right:

| Stage | D84 value | Problem |
|---|---|---|
| verify | 1.0 / 0.85 / field agreement, and `1 − agreement` in six topics | Two opposite meanings under one name. A one-field slip in fractions logged 0.25 but was still rejected with certainty. |
| classify (rule) | 1.0 | Assumes every signature is perfectly specific. The evaluation below shows one signature fires on random slips 58% of the time. |
| classify (LLM) | 1 / number of candidates | A chance prior. It measures nothing about the model's answer. |
| textbook lookup | raw top-1 cosine, threshold 0.3 | A cosine is not a probability. The threshold was picked from a handful of spot checks. |
| decide | `1 − (repeat−1)/budget` | A proxy that depends only on the repeat count. It is constant (1.0) on every first attempt. |
| generate | `1 − attempts/(max+1)` | Measures how hard the gates worked, not message quality. |

A reviewer can reasonably ask "why 0.85?" or "why 1/n?", and none of these values has an empirical answer.

## 2. Definition used for every stage

> **Confidence of a stage = a calibrated estimate of P(the stage's output is correct), fitted on a labeled evaluation set, with its sample size and 95% interval.**

Each stage has three parts:

1. A **raw signal** measured at runtime. It is never the LLM rating its own confidence, because verbalised LLM confidence is poorly calibrated even for frontier models (literature survey thread C; Xiong et al., 2024).
2. A **label** that defines "correct" for that stage. Labels come from how the evaluation example was constructed, from an independent oracle, or from a judge that is kept separate from the model being judged. A label never comes from the stage under evaluation.
3. A **calibrator** that maps the raw signal to a probability, fitted offline and shipped as a versioned, committed artifact.

A stage with no fitted calibrator reports its raw signal with `calibrated=false`. The frontend shows it with a `~` prefix, so a raw number is never presented as a measured probability.

Every logged `pipeline_confidence` event (schema `stage_confidence.v2`) records `score`, `raw`, `signal`, `method`, `calibrated`, `n`, `ci_low`, `ci_high`, `fallback`, plus the artifact version. An old D84 row cannot be confused with a new one.

## 3. Calibration methods

| Method | Used for | Reference |
|---|---|---|
| Histogram binning over a discrete raw signal. Each bin reports the **Jeffreys posterior mean** (k+½)/(n+1) with a **Wilson 95% interval**. Unseen keys fall back to the pooled bin and are flagged. | verify, classify (LLM), decide | Zadrozny & Elkan (2001); Brown, Cai & DasGupta (2001); Wilson (1927) |
| Isotonic regression (pool-adjacent-violators). Monotone in the raw score. | textbook lookup (cosine) | Zadrozny & Elkan (2002); Niculescu-Mizil & Caruana (2005) |
| Platt / logistic scaling (L2-regularised Newton–Raphson) over a small feature vector | generate | Platt (1999) |
| Bayes posterior from measured sensitivity and false-fire rate (both Jeffreys Beta posteriors) under a stated prior, with a Monte-Carlo 95% interval | classify (rule) | see §4.2 |

Why Jeffreys and Wilson rather than raw k/n: a bin with 3/3 correct should not claim certainty. Brown et al. (2001) show that the Wald interval behaves badly for proportions near 0 or 1, which is exactly where most of these bins sit.

**Evaluation metrics.** We report Expected Calibration Error (ECE, 10 equal-width bins) and Maximum Calibration Error (Naeini et al., 2015; Guo et al., 2017), the Brier score (Brier, 1950), and AUROC of confidence against correctness, which measures how well the score separates right outputs from wrong ones (Hendrycks & Gimpel, 2017; Geifman & El-Yaniv, 2017). Metrics for calibrated scores are computed **out-of-fold** with 5-fold cross-fitting (Stone, 1974): no example is scored by a calibrator fitted on it. The shipped calibrator is then refitted on all examples. Every table reports three rows side by side: `legacy_d84`, `raw_d86` and `calibrated_oof`.

## 4. Per-stage estimation

### 4.1 Verify (deterministic verifier)

- **Raw signal.** The verifier's decision path ("tier"): exact frontier match, skip-ahead (non-adjacent) match, grammar-parsed field-mismatch reject, malformed reject, or low-agreement passthrough (D2). `VerifyResult.confidence` now has one meaning for every topic: confidence in the verdict issued. The closeness signal that `1 − agreement` used to carry is now a separate field, `field_agreement`.
- **Evaluation set.** Generated from all 140 seeded problems across 14 topics (`evaluation/deterministic.py`). For every node, taken from the position where it is next, the set contains: the correct step; every reachable skip-ahead step; every single-field slip (±1, ±10); operator and boolean flips; every buggy-rule injection; distractor answers for the light-check topics; and malformed text. Each item is rendered into the free text a student would type and sent through the real parser. About 4.3k cases in total.
- **Label.** The verdict matches an **independent oracle**: the submission equals some still-reachable node's correct step, checked by plain field equality or equal rendered text. The oracle does not use the verifier's own matching code.
- **Finding.** The passthrough tier (D2's false-negative bias) is wrong on all of its cases, which is by design. Its calibrated confidence is therefore about 0.01. This is the first quantitative measure of what D2 trades away.

### 4.2 Classify: buggy-rule matcher

- **Evaluation set.** A *bug-injection generator* for each of the 28 buggy rules (`evaluation/bug_injection.py`). Each generator models the misconception's process as described in the buggy-rule library and its sources (Brown & Burton, 1978; VanLehn, 1990; Ni & Zhou, 2005; Steinle & Stacey, 2004), and is written independently of the matcher's predicate. The set also contains every single-field careless slip as a control whose label is "no misconception". A slip that exactly reproduces a bug's output has no single defensible label, so it is dropped.
- **Estimate.** For each rule we compute sensitivity = P(fires | its bug) and false-fire rate = P(fires | any other case at its step type: other bugs or slips), both under first-match-wins, exactly as at runtime. Then P(rule correct | fired) = s·π / (s·π + f·(1−π)), with **π = 0.5** as a stated prior (a wrong step at this step type is equally likely to be this bug or a random slip). Posteriors at π = 0.25 and π = 0.75 are reported as a sensitivity analysis. This avoids a pitfall: precision measured on the constructed mix would depend on how many slips we happened to generate per bug.
- **Findings** (all in the report). Signature `F1-no-common-denominator` fires on any slip that changes a denominator, with a false-fire rate of about 0.58 and a posterior of about 0.62. `B2`/`B3` fire on lender-digit slips. `B1` misses about 40% of its own injections: when the true column difference is exactly 5, the buggy result equals the correct one, and the matcher's `result != correct` guard suppresses it. D84 reported 1.0 for all of these.
- **Limitation.** This measures signature *specificity* on constructed errors. It cannot measure how often each bug actually occurs in real children's work. Per-rule posteriors should be re-estimated from reviewed pilot data (the D5 review queue).

### 4.3 Classify: closed-set LLM fallback

- **Raw signal: self-consistency.** k = 3 closed-set classify calls (`SELF_CONSISTENCY_SAMPLES`). Sample 0 runs at temperature 0, and its answer is the one the pipeline uses, so pipeline behaviour is unchanged. Samples 1–2 run concurrently at temperature 0.7 and only vote. Raw confidence is the fraction of samples whose closed-set-filtered answer equals sample 0's. This is the standard black-box uncertainty signal when token log-probabilities are unavailable, and Groq exposes none (Wang et al., 2023; Manakul et al., 2023; Xiong et al., 2024).
- **Label.** The pick (or "none of these") equals the misconception that generated the case. The buggy-rule matcher is held out, so every injected bug reaches the LLM. Slip cases have the label "none".
- **Calibrator.** Binned by output kind × agreement level (for example `llm:agreement=2/3`).

### 4.4 Textbook lookup (RAG retrieval)

- **Raw signal.** Top-1 cosine similarity (all-MiniLM-L6-v2).
- **Label.** A judge relevance grade of 2 ("explains this step's concept"), on a 0/1/2 scale. The pairs come from TREC-style pooling of the top-5 passages for every distinct query the runtime actually issues (Thomas et al., 2024, show that LLM relevance labels track human preferences).
- **Calibrator.** Isotonic regression from cosine to P(relevant).
- **Data-derived threshold.** The acceptance threshold is now **the lowest cosine t at which the Jeffreys-posterior precision of all judged pairs scoring ≥ t reaches the target precision (0.8)**. It is stored in the artifact and replaces the hand-picked 0.3, which remains only as a fallback. An operator can still pin it with `RAG_CONFIDENCE_THRESHOLD_OVERRIDE`.

### 4.5 Decide

- **Raw signal.** Self-consistency agreement on `error_type` across k = 3 decide calls, set up the same way as in §4.3.
- **Label (before the pilot).** The decision's `error_type` is consistent with how the case was built: an injected systematic bug must not be called `careless`, and a random slip must be. This is a partial, construction-derived label.
- **Pending.** Recalibrate against the behavioural outcome CLAUDE.md names as the primary signal, "student produced a correct retry within the turn budget", once pilot events exist. The event log already carries everything needed.

### 4.6 Generate

- **Raw features.** Gate regeneration attempts, readability margin (target grade minus Flesch–Kincaid grade; Kincaid et al., 1975), and whether the message was textbook-grounded.
- **Label.** The message passes all five binary rubric items: no answer leak, guides rather than tells, targets the actual error, mathematically accurate, and age-appropriate. The judge is an LLM from **a different model family** from the tutor (tutor: OpenAI gpt-oss-120b; judge: Qwen3), which limits self-preference bias (Panickssery et al., 2024). The rubric uses binary items because that is where LLM-judge agreement with humans is strongest (Zheng et al., 2023).
- **Calibrator.** Platt scaling. An exhausted gate loop scores 0.0 deterministically, because the message shown is a canned fallback, not generated content.

## 5. RAG evaluation (standard benchmarks)

1. **Retrieval quality (BEIR-style; Thakur et al., 2021).** Hit@1/3/5, MRR@5, nDCG@5 with graded gains (Järvelin & Kekäläinen, 2002), and P@1, plus a per-topic breakdown. The pool is judged, and the pool-based ideal ranking is used for nDCG. The judgments are committed by passage id only (`docs/evaluation/rag_relevance_judgments.csv`), with no textbook text, per D83.
2. **RAGAS (Es et al., 2024)** via the `ragas` library (version pinned to 0.4.3 and recorded in the artifact). It runs on real tutoring turns that actually received textbook context. Metrics: faithfulness, response relevancy, context precision (without and with reference), context recall, context relevance, and response groundedness. The judge LLM is the same cross-family judge, and the embeddings are the same local model. For the metrics that need a reference, the reference is the true misconception's `typical_mindset` + `explanation_strategy` from the misconception bank, i.e. what an ideal remediation would draw on.

**Interpretation caveat for the paper.** RAGAS faithfulness was designed for answer-style responses. A Socratic tutor message is mostly questions and deliberately avoids stating answers, and it often uses a demonstration example with different numbers that is correctly not in the retrieved context. Low faithfulness on such turns is expected and should not be read as hallucination. Response groundedness and context metrics are the more informative ones here.

## 6. Validating the judge

Every judge-labelled number (generate rubric, RAG relevance, RAGAS) is reported as LLM-judge-based until the judge has been checked against human ratings. `run_calibration.py` exports a random 30-message rubric subset and a 40-pair relevance subset (gitignored, since they contain textbook text). After a human fills them in, `scripts/score_human_agreement.py` records Cohen's κ (Cohen, 1960) and percent agreement per rubric item and for relevance into the artifact and report.

## 7. Reproducing

```bash
cd backend
pip install -e ".[dev,eval]"
python scripts/run_calibration.py --stages deterministic          # seconds, no API key
python scripts/run_calibration.py --stages llm,rag                # needs GROQ_API_KEY + built RAG index
python scripts/score_human_agreement.py                           # after human ratings
```

LLM calls are cached in `backend/eval_cache/`, so an interrupted, rate-limited run resumes where it stopped. Seed, fold count, models, and git commit are recorded in the artifact.

## 8. Known limitations (state these in the paper)

- The bug-injection and slip distributions are constructed, not observed. Rule posteriors depend on the stated prior π (sensitivity analysis provided).
- Decide's pre-pilot label only checks careless vs. systematic. It does not check whether the chosen strategy was good.
- Judge-derived labels need the human-agreement check in §6 before they are presented as ground truth.
- The evaluation sample for the LLM stages is modest (by default up to 4 cases per bug code plus 40 slips) because of API rate limits, which is why every calibrated score carries its n and interval.

## References

- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*, 78(1), 1–3.
- Brown, J. S., & Burton, R. R. (1978). Diagnostic models for procedural bugs in basic mathematical skills. *Cognitive Science*, 2(2), 155–192.
- Brown, L. D., Cai, T. T., & DasGupta, A. (2001). Interval estimation for a binomial proportion. *Statistical Science*, 16(2), 101–133.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46.
- Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2024). RAGAS: Automated evaluation of retrieval augmented generation. *Proc. EACL 2024: System Demonstrations*.
- Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. *NeurIPS 2017*.
- Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. *ICML 2017*.
- Hendrycks, D., & Gimpel, K. (2017). A baseline for detecting misclassified and out-of-distribution examples in neural networks. *ICLR 2017*.
- Järvelin, K., & Kekäläinen, J. (2002). Cumulated gain-based evaluation of IR techniques. *ACM Transactions on Information Systems*, 20(4), 422–446.
- Kincaid, J. P., Fishburne, R. P., Rogers, R. L., & Chissom, B. S. (1975). *Derivation of new readability formulas for Navy enlisted personnel* (Research Branch Report 8-75). Naval Technical Training Command.
- Manakul, P., Liusie, A., & Gales, M. J. F. (2023). SelfCheckGPT: Zero-resource black-box hallucination detection for generative large language models. *EMNLP 2023*.
- Naeini, M. P., Cooper, G. F., & Hauskrecht, M. (2015). Obtaining well calibrated probabilities using Bayesian binning. *AAAI 2015*.
- Ni, Y., & Zhou, Y.-D. (2005). Teaching and learning fraction and rational numbers: The origins and implications of whole number bias. *Educational Psychologist*, 40(1), 27–52.
- Niculescu-Mizil, A., & Caruana, R. (2005). Predicting good probabilities with supervised learning. *ICML 2005*.
- Panickssery, A., Bowman, S. R., & Feng, S. (2024). LLM evaluators recognize and favor their own generations. *NeurIPS 2024*.
- Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods. In *Advances in Large Margin Classifiers*. MIT Press.
- Steinle, V., & Stacey, K. (2004). Persistence of decimal misconceptions and readiness to move to expertise. *Proc. PME 28*.
- Stone, M. (1974). Cross-validatory choice and assessment of statistical predictions. *Journal of the Royal Statistical Society: Series B*, 36(2), 111–147.
- Thakur, N., Reimers, N., Rücklé, A., Srivastava, A., & Gurevych, I. (2021). BEIR: A heterogeneous benchmark for zero-shot evaluation of information retrieval models. *NeurIPS 2021 Datasets and Benchmarks*.
- Thomas, P., Spielman, S., Craswell, N., & Mitra, B. (2024). Large language models can accurately predict searcher preferences. *SIGIR 2024*.
- VanLehn, K. (1990). *Mind Bugs: The Origins of Procedural Misconceptions*. MIT Press.
- Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A., & Zhou, D. (2023). Self-consistency improves chain of thought reasoning in language models. *ICLR 2023*.
- Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212.
- Xiong, M., Hu, Z., Lu, X., Li, Y., Fu, J., He, J., & Hooi, B. (2024). Can LLMs express their uncertainty? An empirical evaluation of confidence elicitation in LLMs. *ICLR 2024*.
- Zadrozny, B., & Elkan, C. (2001). Obtaining calibrated probability estimates from decision trees and naive Bayesian classifiers. *ICML 2001*.
- Zadrozny, B., & Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates. *KDD 2002*.
- Zheng, L., Chiang, W.-L., Sheng, Y., et al. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena. *NeurIPS 2023 Datasets and Benchmarks*.


## Classes 6–12 (ARCHITECTURE.md D109)

**`verify_engine`.**
- **Raw signal and calibrator:** the engine verifier's tier × grade band (`primary`/`middle`/`secondary`/`senior`), with a Jeffreys binned calibrator and the tier pooled over bands as the fallback key.
- **Cases:** built from every engine problem. The label is truth by construction: the authored milestone, alternative valid forms and transforms, slips, malrule rewrites, proof errors, malformed input.
- **Oracle:** an independent plain-sympy check (`simplify`, `solveset`) drops any case whose constructed label it can't confirm.

**`classify_malrule`.**
- **Method:** as D86's `classify_rule`. Each code's sensitivity is measured on its own injections and its false-fire rate on every other eligible invalid case, combined by Bayes under a prior of 0.5, with a Monte Carlo 95% interval.
- **Controls:** +1 slips. A negated answer is excluded, because it *is* the sign-flip rewrite.

**LLM-dependent stages** (`classify_llm`, `decide`, `generate`, `textbook_lookup`) remain uncalibrated until the Groq-bound run in TODO.md #10.
