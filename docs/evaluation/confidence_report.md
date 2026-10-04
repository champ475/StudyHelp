# Pipeline confidence — calibration & evaluation report

> **Generated file.** Produced by `backend/scripts/run_calibration.py` from `backend/src/studyhelp/seed/fixtures/calibration/calibration.json`; do not edit by hand. Method and citations: [`docs/confidence_methodology.md`](../confidence_methodology.md) (ARCHITECTURE.md D86).

- Generated: `2026-10-04T09:58:14Z` at commit `fcac8ca`, seed 7, 5-fold cross-fitting for every calibrated-score metric.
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

## Verify — Classes 6–12 engine (by grade band)

- **Raw signal:** engine verifier tier (decision path) × grade band; VerifyResult.confidence kept as raw
- **Label (ground truth):** verdict equals construction truth, cross-checked by an independent sympy oracle (D109)
- **Dataset:** `{"cases": 7422, "problems": 921, "by_band": {"middle": 2470, "secondary": 3215, "senior": 1737}, "origins": {"correct:frontier": 1386, "distractor:distractor": 136, "correct:swapped": 237, "correct:intermediate_scaled": 198, "slip:plus_one": 1239, "slip:negate": 1214, "malrule:answer_reciprocal": 126, "malrule:answer_sign_flip": 150, "malrule:transpose_without_sign_change": 148, "malformed:malformed": 1253, "correct:non_adjacent": 434, "malrule:add_fractions_across": 12, "malrule:add_negative_ignore_sign": 9, "malrule:subtract_negative_as_subtract": 4, "malrule:distribute_first_term_only": 103, "malrule:distribute_sign_first_term_only": 10, "malrule:divide_fractions_flip_dividend": 6, "malrule:divide_fractions_without_reciprocal": 6, "malrule:divide_one_side_only_term": 48, "malrule:square_of_sum_as_sum_of_squares": 48, "malrule:power_of_power_added": 7, "malrule:exponents_multiplied_not_added": 8, "proof:wrong_reason": 453, "proof:premise_missing": 37, "proof:false_statement": 37, "correct:restated_given": 48, "proof:correspondence": 11, "malrule:sqrt_of_sum_as_sum_of_sqrts": 30, "malrule:inequality_no_flip": 10, "slip:double": 14}}`

**evaluation**

| Score | n | Accuracy | Mean conf. | ECE ↓ | MCE ↓ | Brier ↓ | AUROC ↑ |
|---|---|---|---|---|---|---|---|
| raw_d86 | 7422 | 0.9935 | 0.9880 | 0.0120 | 0.5000 | 0.0029 | 1.0000 |
| calibrated_oof | 7422 | 0.9935 | 0.9925 | 0.0015 | 0.1250 | 0.0000 | 1.0000 |

**Calibration table (fitted on all examples; shipped at runtime)**

| Raw signal (key) | Correct / n | Calibrated P(correct) | 95% CI (Wilson) |
|---|---|---|---|
| `band=middle|tier=exact_frontier` | 579 / 579 | 0.9991 | [0.9934, 1.0000] |
| `band=middle|tier=exact_non_adjacent` | 106 / 106 | 0.9953 | [0.9650, 1.0000] |
| `band=middle|tier=reject_field_mismatch` | 1273 / 1273 | 0.9996 | [0.9970, 1.0000] |
| `band=middle|tier=reject_malformed` | 426 / 426 | 0.9988 | [0.9911, 1.0000] |
| `band=middle|tier=valid_intermediate` | 86 / 86 | 0.9943 | [0.9572, 1.0000] |
| `band=secondary|tier=exact_frontier` | 645 / 645 | 0.9992 | [0.9941, 1.0000] |
| `band=secondary|tier=exact_non_adjacent` | 200 / 200 | 0.9975 | [0.9812, 1.0000] |
| `band=secondary|tier=passthrough_low_agreement` | 0 / 5 | 0.0833 | [0.0000, 0.4345] |
| `band=secondary|tier=passthrough_unrecognised` | 0 / 37 | 0.0132 | [0.0000, 0.0941] |
| `band=secondary|tier=reject_field_mismatch` | 1724 / 1724 | 0.9997 | [0.9978, 1.0000] |
| `band=secondary|tier=reject_malformed` | 455 / 455 | 0.9989 | [0.9916, 1.0000] |
| `band=secondary|tier=valid_intermediate` | 149 / 149 | 0.9967 | [0.9749, 1.0000] |
| `band=senior|tier=exact_frontier` | 404 / 404 | 0.9988 | [0.9906, 1.0000] |
| `band=senior|tier=exact_non_adjacent` | 128 / 128 | 0.9961 | [0.9709, 1.0000] |
| `band=senior|tier=passthrough_low_agreement` | 0 / 6 | 0.0714 | [0.0000, 0.3903] |
| `band=senior|tier=reject_field_mismatch` | 821 / 821 | 0.9994 | [0.9953, 1.0000] |
| `band=senior|tier=reject_malformed` | 372 / 372 | 0.9987 | [0.9898, 1.0000] |
| `band=senior|tier=valid_intermediate` | 6 / 6 | 0.9286 | [0.6097, 1.0000] |
| `tier=exact_frontier` | 1628 / 1628 | 0.9997 | [0.9976, 1.0000] |
| `tier=exact_non_adjacent` | 434 / 434 | 0.9989 | [0.9912, 1.0000] |
| `tier=passthrough_low_agreement` | 0 / 11 | 0.0417 | [0.0000, 0.2588] |
| `tier=passthrough_unrecognised` | 0 / 37 | 0.0132 | [0.0000, 0.0941] |
| `tier=reject_field_mismatch` | 3818 / 3818 | 0.9999 | [0.9990, 1.0000] |
| `tier=reject_malformed` | 1253 / 1253 | 0.9996 | [0.9969, 1.0000] |
| `tier=valid_intermediate` | 241 / 241 | 0.9979 | [0.9843, 1.0000] |

## Classify — Classes 6–12 malrules and proof errors

- **Raw signal:** fired malrule (by its transform) or proof-error verifier note
- **Label (ground truth):** fired rewrite == the rewrite that generated the invalid line (+1 slips: none)
- **Dataset:** `{"invalid_cases": 5119, "injections_by_code": {"answer_reciprocal": 126, "answer_sign_flip": 150, "transpose_without_sign_change": 148, "add_fractions_across": 12, "add_negative_ignore_sign": 9, "subtract_negative_as_subtract": 4, "distribute_first_term_only": 103, "distribute_sign_first_term_only": 10, "divide_fractions_flip_dividend": 6, "divide_fractions_without_reciprocal": 6, "divide_one_side_only_term": 48, "square_of_sum_as_sum_of_squares": 48, "power_of_power_added": 7, "exponents_multiplied_not_added": 8, "PROOF-wrong_reason": 453, "PROOF-premise_missing": 37, "PROOF-correspondence": 11, "sqrt_of_sum_as_sum_of_sqrts": 30, "inequality_no_flip": 10}}`

**Per-rule posterior** (prior P(bug)=0.5 vs a random slip; 0.25 / 0.75 shown as sensitivity analysis)

| Rule | TP | FN | FP | TN | Sensitivity | False-fire rate | P(correct) | 95% CI | @0.25 | @0.75 | False fires from |
|---|---|---|---|---|---|---|---|---|---|---|---|
| PROOF-correspondence | 11 | 0 | 0 | 527 | 0.9583 | 0.0009 | 0.9990 | [0.9951, 1.0000] | 0.9971 | 0.9997 | — |
| PROOF-premise_missing | 37 | 0 | 0 | 501 | 0.9868 | 0.0010 | 0.9990 | [0.9950, 1.0000] | 0.9970 | 0.9997 | — |
| PROOF-wrong_reason | 453 | 0 | 0 | 85 | 0.9989 | 0.0058 | 0.9942 | [0.9710, 1.0000] | 0.9831 | 0.9980 | — |
| add_fractions_across | 12 | 0 | 0 | 2101 | 0.9615 | 0.0002 | 0.9997 | [0.9988, 1.0000] | 0.9993 | 0.9999 | — |
| add_negative_ignore_sign | 9 | 0 | 0 | 24 | 0.9500 | 0.0200 | 0.9800 | [0.9048, 1.0000] | 0.9457 | 0.9931 | — |
| answer_reciprocal | 115 | 11 | 0 | 774 | 0.9094 | 0.0006 | 0.9993 | [0.9965, 1.0000] | 0.9979 | 0.9998 | — |
| answer_sign_flip | 150 | 0 | 0 | 1070 | 0.9967 | 0.0005 | 0.9995 | [0.9976, 1.0000] | 0.9986 | 0.9998 | — |
| distribute_first_term_only | 103 | 0 | 0 | 2662 | 0.9952 | 0.0002 | 0.9998 | [0.9991, 1.0000] | 0.9994 | 0.9999 | — |
| distribute_sign_first_term_only | 10 | 0 | 0 | 2755 | 0.9545 | 0.0002 | 0.9998 | [0.9990, 1.0000] | 0.9994 | 0.9999 | — |
| divide_fractions_flip_dividend | 4 | 2 | 0 | 38 | 0.6429 | 0.0128 | 0.9795 | [0.8974, 1.0000] | 0.9449 | 0.9929 | — |
| divide_fractions_without_reciprocal | 6 | 0 | 3 | 35 | 0.9286 | 0.0897 | 0.9128 | [0.8211, 0.9770] | 0.7832 | 0.9687 | — |
| divide_one_side_only_term | 48 | 0 | 0 | 852 | 0.9898 | 0.0006 | 0.9994 | [0.9971, 1.0000] | 0.9982 | 0.9998 | — |
| exponents_multiplied_not_added | 8 | 0 | 0 | 1815 | 0.9444 | 0.0003 | 0.9997 | [0.9985, 1.0000] | 0.9991 | 0.9999 | — |
| inequality_no_flip | 10 | 0 | 0 | 32 | 0.9545 | 0.0152 | 0.9847 | [0.9255, 1.0000] | 0.9576 | 0.9947 | — |
| power_of_power_added | 7 | 0 | 0 | 23 | 0.9375 | 0.0208 | 0.9787 | [0.8999, 1.0000] | 0.9425 | 0.9926 | — |
| sqrt_of_sum_as_sum_of_sqrts | 30 | 0 | 0 | 2693 | 0.9839 | 0.0002 | 0.9998 | [0.9990, 1.0000] | 0.9994 | 0.9999 | — |
| square_of_sum_as_sum_of_squares | 48 | 0 | 0 | 2675 | 0.9898 | 0.0002 | 0.9998 | [0.9991, 1.0000] | 0.9994 | 0.9999 | — |
| subtract_negative_as_subtract | 4 | 0 | 0 | 29 | 0.9000 | 0.0167 | 0.9820 | [0.9138, 1.0000] | 0.9508 | 0.9938 | — |
| transpose_without_sign_change | 148 | 0 | 0 | 752 | 0.9966 | 0.0007 | 0.9993 | [0.9966, 1.0000] | 0.9980 | 0.9998 | — |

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
