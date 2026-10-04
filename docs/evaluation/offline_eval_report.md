# Offline evaluations (no LLM)

> **Generated file.** Produced by `backend/scripts/run_offline_evals.py`; do not edit by hand (ARCHITECTURE.md D109). These are the evaluations the Groq rate limit does not block. The LLM-judged suite (RAGAS, judged retrieval, classify-LLM/decide/generate calibration) is TODO.md #10.

## 1. Retrieval — chapter-level silver labels, all of a class's passages pooled

| Class | Passages | Topics | Queries | Hit@1 | Hit@1 95% CI | Hit@5 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| 5 | 987 | 11 | 121 | 0.6198 | [0.5309, 0.7014] | 0.7355 | 0.6779 | 0.72 |
| 6 | 923 | 10 | 107 | 0.8879 | [0.8141, 0.9347] | 0.972 | 0.9214 | 0.9259 |
| 7 | 1183 | 15 | 157 | 0.6815 | [0.6051, 0.7493] | 0.9554 | 0.7959 | 0.8409 |
| 8 | 1040 | 14 | 154 | 0.8312 | [0.7641, 0.8821] | 0.9286 | 0.8797 | 0.8922 |
| 9 | 1001 | 16 | 170 | 0.8412 | [0.7788, 0.8885] | 0.9529 | 0.8975 | 0.9098 |
| 10 | 562 | 16 | 160 | 0.9688 | [0.9289, 0.9866] | 1.0 | 0.9844 | 0.982 |
| 11 | 822 | 14 | 143 | 0.9091 | [0.8507, 0.9461] | 0.986 | 0.944 | 0.9483 |
| 12 | 1034 | 13 | 128 | 0.8203 | [0.7448, 0.8772] | 0.9766 | 0.8954 | 0.9157 |

Runtime retrieval searches only the topic's own chapters, so these pooled numbers are a lower bound on how often the runtime passage comes from the right chapter. They are not judged relevance — that needs the LLM judge (TODO.md #10).

## 2. Leakage gate — answer-stating drafts caught, neutral drafts passed

| Band | Leaky drafts | Recall | Recall 95% CI | Safe drafts | False-positive rate | FP 95% CI |
|---|---|---|---|---|---|---|
| middle | 1078 | 0.9666 | [0.9541, 0.9758] | 1895 | 0.0026 | [0.0011, 0.0062] |
| secondary | 857 | 0.965 | [0.9505, 0.9754] | 1490 | 0.0 | [0.0, 0.0026] |
| senior | 732 | 0.9344 | [0.9141, 0.9502] | 1220 | 0.0 | [0.0, 0.0031] |

**Missed leaks (first few):**

- `c07.averages.mean-003`: You should get $29$ at the end.
- `c07.averages.mean-003`: Great, it works out to 29 — check it!
- `c07.averages.median-001`: You should get $51$ at the end.
- `c07.averages.median-001`: Great, it works out to 51 — check it!
- `c07.averages.median-002`: You should get $84$ at the end.
- `c07.averages.median-002`: Great, it works out to 84 — check it!
- `c07.averages.median-003`: You should get $46$ at the end.
- `c07.averages.median-003`: Great, it works out to 46 — check it!
- `c07.averages.median-004`: You should get $66$ at the end.
- `c07.averages.median-004`: Great, it works out to 66 — check it!

**False positives (first few):**

- `c07.integer_mul_div-002`: Read it again: Find 16 ÷ (-4)
- `c07.integer_mul_div-008`: Read it again: Find 18 ÷ (-9)
- `c07.integer_mul_div-009`: Read it again: Find 14 ÷ (-2)
- `c07.integer_mul_div-010`: Read it again: Find (-36) ÷ 12
- `c07.tilings-004`: Read it again: Can regular pentagons tile a floor with no gaps?

## 3. Readability gate — authored teacher lines (misconception bank) by class

| Class | Lines | FK ceiling | Pass rate | False-reject 95% CI | Median FK grade |
|---|---|---|---|---|---|
| 5 | 116 | 5.0 | 0.6379 | [0.2803, 0.4527] | 4.21 |
| 6 | 16 | 6.0 | 0.875 | [0.035, 0.3602] | 2.66 |
| 7 | 22 | 7.0 | 1.0 | [0.0, 0.1487] | 2.58 |
| 8 | 22 | 8.0 | 1.0 | [0.0, 0.1487] | 1.66 |
| 9 | 29 | 9.0 | 1.0 | [0.0, 0.117] | 3.65 |
| 10 | 26 | 10.0 | 1.0 | [0.0, 0.1287] | 2.59 |
| 11 | 21 | 10.0 | 0.9524 | [0.0085, 0.2267] | 1.03 |
| 12 | 19 | 10.0 | 1.0 | [0.0, 0.1682] | 0.8 |

**Rejected authored lines (first few):**

- Class 5, FK 8.0: If you covered this rectangle with tiny square tiles, would you be counting tiles, or walking around the edge?
- Class 5, FK 6.9: If one row has 5 tiles, and there are 3 rows, does adding 5 + 3 tell us how many tiles are in the whole grid?
- Class 5, FK 6.9: Right — to count every tile in 3 rows of 5, what should we do with 5 and 3 instead of adding them?
- Class 5, FK 11.5: If you walked all the way around the edge of this rectangle, would you be walking in a straight line the whole time, or turning corners and adding up distances?
- Class 5, FK 6.7: Exactly — so which four numbers should we add together to find that distance?
- Class 5, FK 10.0: Let's reread the question together — is it asking how much space is inside the rectangle, or the distance around its edge?
- Class 5, FK 6.6: If you picked this box up and turned it around, is there a face on the back that we can't see in this drawing?
- Class 5, FK 5.2: Right! So which column should the 4 go in when we write two decimal places?
- Class 5, FK 5.9: Exactly. Where do you think the decimal point should really go?
- Class 5, FK 5.8: Is 4 tenths the same amount as 25 hundredths, or a different amount?
