# Pipeline confidence — calibration & evaluation report

> **Generated file.** Produced by `backend/scripts/run_calibration.py` from `backend/src/studyhelp/seed/fixtures/calibration/calibration.json`; do not edit by hand. Method and citations: [`docs/confidence_methodology.md`](../confidence_methodology.md) (ARCHITECTURE.md D86).

- Generated: `2026-09-23T20:27:24Z` at commit `7c467fa`, seed 7, 5-fold cross-fitting for every calibrated-score metric.
- Models: tutor `openai/gpt-oss-120b`, judge `qwen/qwen3.8-27b`, embedding `sentence-transformers/all-MiniLM-L6-v2`.
- **Definition used for every stage:** confidence = calibrated estimate of P(stage output is correct), fitted on a labeled evaluation set. `legacy_d84` = the hand-set value D84 logged; `raw_d86` = the measured raw signal; `calibrated_oof` = calibrated score, out-of-fold.

## Verify (deterministic verifier)

- **Raw signal:** verifier tier (decision path) — VerifyResult.confidence kept as raw
- **Label (ground truth):** verdict (is_valid) equals the independent oracle: submission equals some reachable node's correct step
- **Dataset:** `{"cases": 4287, "origins": {"correct": 882, "slip": 1387, "bug": 220, "malformed": 999, "distractor": 750, "flip": 39, "drop_last": 10}, "topics": 14}`

**evaluation**

| Score | n | Accuracy | Mean conf. | ECE ↓ | MCE ↓ | Brier ↓ | AUROC ↑ |
|---|---|---|---|---|---|---|---|
| legacy_d84 | 4287 | 0.9830 | 0.8410 | 0.1420 | 0.8000 | 0.0753 | 0.9463 |
| raw_d86 | 4287 | 0.9830 | 0.9380 | 0.0510 | 0.5000 | 0.0114 | 0.9945 |
| calibrated_oof | 4287 | 0.9830 | 0.9826 | 0.0007 | 0.0088 | 0.0005 | 0.9945 |

**Calibration table (fitted on all examples; shipped at runtime)**

| Raw signal (key) | Correct / n | Calibrated P(correct) | 95% CI (Wilson) |
|---|---|---|---|
| `tier=exact_frontier` | 371 / 371 | 0.9987 | [0.9898, 1.0000] |
| `tier=exact_non_adjacent` | 521 / 523 | 0.9952 | [0.9862, 0.9990] |
| `tier=passthrough_low_agreement` | 0 / 71 | 0.0069 | [0.0000, 0.0513] |
| `tier=reject_field_mismatch` | 2560 / 2560 | 0.9998 | [0.9985, 1.0000] |
| `tier=reject_malformed` | 762 / 762 | 0.9993 | [0.9950, 1.0000] |

**Verdict errors outside the passthrough tier (flagged for review):**

- `subtraction-borrow-014` after `[]`: `tens 4->3, units 2->12, result 6` (slip:combined_result_digit+1, tier=exact_non_adjacent, truth_valid=False)
- `subtraction-borrow-014` after `[]`: `tens 4->3, units 2->12, result 4` (slip:combined_result_digit-1, tier=exact_non_adjacent, truth_valid=False)

## Classify — buggy-rule matcher

- **Raw signal:** matched buggy-rule bug code (first match wins)
- **Label (ground truth):** fired rule == rule that generated the injected wrong step (slips: no rule)
- **Dataset:** `{"cases": 1575, "bug_injections": 220, "slips": 1355, "per_bug_code": {"B1-smaller-from-larger": 12, "B2-no-decrement-after-borrow": 11, "B3-borrow-across-zero": 9, "B4-stale-borrow-digit": 19, "B5-reversed-borrow-judgment": 28, "B6-digit-order-reversed": 5, "F1-no-common-denominator": 8, "F2-add-across": 5, "F3-forgot-to-simplify": 3, "F4-subtract-across": 3, "F5-compares-numerators-only": 1, "LH1-list-shifted-by-one": 10, "LH2-extra-non-common-value": 10, "DEC1-tenths-written-as-hundredths": 7, "DEC2-decimal-point-shifted": 10, "DEC4-decimal-point-shifted-final": 10, "AP1-formula-confusion": 5, "AP3-area-as-sum": 5, "AP2-forgot-times-two": 5, "AP5-perimeter-uses-area-formula": 5, "MD1-forgot-carry": 5, "MD2-misplaced-remainder": 4, "MD4-divide-tens-drops-remainder": 4, "ME1-wrong-direction": 10, "ME2-wrong-factor": 20, "SA1-acute-obtuse-swap": 3, "SA2-right-straight-swap": 2, "SYM1-assumes-nonzero-symmetry": 1}}`

**evaluation on fired cases unweighted mix**

| Score | n | Accuracy | Mean conf. | ECE ↓ | MCE ↓ | Brier ↓ | AUROC ↑ |
|---|---|---|---|---|---|---|---|
| legacy_d84 | 297 | 0.7239 | 1.0000 | 0.2761 | 0.2761 | 0.2761 | 0.5000 |
| calibrated | 297 | 0.7239 | 0.9046 | 0.1807 | 0.4507 | 0.1711 | 0.9298 |

**Per-rule posterior** (prior P(bug)=0.5 vs a random slip; 0.25 / 0.75 shown as sensitivity analysis)

| Rule | TP | FN | FP | TN | Sensitivity | False-fire rate | P(correct) | 95% CI | @0.25 | @0.75 | False fires from |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B4-stale-borrow-digit | 19 | 0 | 0 | 205 | 0.9750 | 0.0024 | 0.9976 | [0.9878, 1.0000] | 0.9928 | 0.9992 | — |
| B1-smaller-from-larger | 7 | 5 | 0 | 212 | 0.5769 | 0.0023 | 0.9957 | [0.9784, 1.0000] | 0.9876 | 0.9986 | — |
| B3-borrow-across-zero | 9 | 0 | 18 | 179 | 0.9500 | 0.0934 | 0.9103 | [0.8689, 0.9439] | 0.7732 | 0.9681 | slip×18 |
| B2-no-decrement-after-borrow | 11 | 0 | 11 | 184 | 0.9583 | 0.0587 | 0.9425 | [0.9074, 0.9698] | 0.8465 | 0.9800 | slip×11 |
| F1-no-common-denominator | 8 | 0 | 44 | 32 | 0.9444 | 0.5779 | 0.6202 | [0.5509, 0.6749] | 0.3535 | 0.8299 | slip×44 |
| F2-add-across | 5 | 0 | 0 | 23 | 0.9167 | 0.0208 | 0.9781 | [0.8964, 1.0000] | 0.9411 | 0.9924 | — |
| F3-forgot-to-simplify | 3 | 0 | 0 | 36 | 0.8750 | 0.0135 | 0.9847 | [0.9237, 1.0000] | 0.9577 | 0.9947 | — |
| F4-subtract-across | 3 | 0 | 0 | 14 | 0.8750 | 0.0333 | 0.9639 | [0.8326, 1.0000] | 0.9080 | 0.9871 | — |
| F5-compares-numerators-only | 1 | 0 | 0 | 16 | 0.7500 | 0.0294 | 0.9561 | [0.7695, 1.0000] | 0.8955 | 0.9833 | — |
| LH1-list-shifted-by-one | 10 | 0 | 0 | 10 | 0.9545 | 0.0455 | 0.9577 | [0.8129, 0.9999] | 0.8937 | 0.9848 | — |
| LH2-extra-non-common-value | 10 | 0 | 0 | 10 | 0.9545 | 0.0455 | 0.9574 | [0.8159, 1.0000] | 0.8930 | 0.9847 | — |
| DEC1-tenths-written-as-hundredths | 7 | 0 | 0 | 80 | 0.9375 | 0.0062 | 0.9935 | [0.9675, 1.0000] | 0.9812 | 0.9978 | — |
| DEC2-decimal-point-shifted | 10 | 0 | 0 | 40 | 0.9545 | 0.0122 | 0.9876 | [0.9400, 1.0000] | 0.9650 | 0.9958 | — |
| AP1-formula-confusion | 5 | 0 | 2 | 45 | 0.9167 | 0.0521 | 0.9464 | [0.8695, 0.9905] | 0.8590 | 0.9812 | slip×2 |
| AP2-forgot-times-two | 5 | 0 | 0 | 45 | 0.9167 | 0.0109 | 0.9883 | [0.9425, 1.0000] | 0.9670 | 0.9960 | — |
| MD1-forgot-carry | 5 | 0 | 0 | 50 | 0.9167 | 0.0098 | 0.9894 | [0.9484, 1.0000] | 0.9701 | 0.9964 | — |
| MD2-misplaced-remainder | 4 | 0 | 4 | 39 | 0.9000 | 0.1023 | 0.8976 | [0.7964, 0.9658] | 0.7513 | 0.9628 | slip×4 |
| ME1-wrong-direction | 10 | 0 | 0 | 60 | 0.9545 | 0.0082 | 0.9916 | [0.9584, 1.0000] | 0.9759 | 0.9971 | — |
| ME2-wrong-factor | 20 | 0 | 0 | 50 | 0.9762 | 0.0098 | 0.9902 | [0.9514, 1.0000] | 0.9721 | 0.9967 | — |
| SA1-acute-obtuse-swap | 3 | 0 | 0 | 2 | 0.8750 | 0.1667 | 0.8612 | [0.5528, 0.9998] | 0.7197 | 0.9430 | — |
| SYM1-assumes-nonzero-symmetry | 1 | 0 | 0 | 0 | 0.7500 | 0.5000 | 0.6375 | [0.1982, 0.9977] | 0.4378 | 0.8121 | — |
| B5-reversed-borrow-judgment | 28 | 0 | 0 | 109 | 0.9828 | 0.0045 | 0.9954 | [0.9771, 1.0000] | 0.9866 | 0.9985 | — |
| B6-digit-order-reversed | 5 | 0 | 0 | 270 | 0.9167 | 0.0018 | 0.9980 | [0.9897, 1.0000] | 0.9939 | 0.9993 | — |
| AP3-area-as-sum | 5 | 0 | 0 | 47 | 0.9167 | 0.0104 | 0.9888 | [0.9446, 1.0000] | 0.9683 | 0.9962 | — |
| AP5-perimeter-uses-area-formula | 5 | 0 | 3 | 42 | 0.9167 | 0.0761 | 0.9238 | [0.8380, 0.9797] | 0.8069 | 0.9729 | slip×3 |
| MD4-divide-tens-drops-remainder | 4 | 0 | 0 | 35 | 0.9000 | 0.0139 | 0.9847 | [0.9255, 1.0000] | 0.9577 | 0.9948 | — |
| SA2-right-straight-swap | 2 | 0 | 0 | 3 | 0.8333 | 0.1250 | 0.8821 | [0.5752, 0.9998] | 0.7554 | 0.9522 | — |
| DEC4-decimal-point-shifted-final | 10 | 0 | 0 | 265 | 0.9545 | 0.0019 | 0.9981 | [0.9904, 1.0000] | 0.9942 | 0.9993 | — |

## Classify — closed-set LLM fallback

_Not yet calibrated — the runtime reports this stage's raw signal with `calibrated=false`._

## Textbook lookup (RAG retrieval)

_Not yet calibrated — the runtime reports this stage's raw signal with `calibrated=false`._

## Decide

_Not yet calibrated — the runtime reports this stage's raw signal with `calibrated=false`._

## Generate

_Not yet calibrated — the runtime reports this stage's raw signal with `calibrated=false`._

## RAG evaluation

_Not yet run._

## Judge–human agreement

_Pending human ratings._ Fill `backend/eval_output/human_review/*.csv` and run `python scripts/score_human_agreement.py`. Until then, every judge-labelled number above (generate rubric, RAG relevance, RAGAS) should be reported as LLM-judge-based.
