"""Confidence calibration for every pipeline stage (ARCHITECTURE.md D86).

D84 introduced one confidence number per stage, but most of those numbers
were hand-set constants or formulas (a rule match is "1.0", an LLM pick is
"1/len(candidates)", `decide` falls linearly with the repeat count). A
constant can't be defended in a paper: nothing ties it to how often the
stage is actually right. This package replaces that with one uniform
definition for every stage:

    confidence = an estimate of P(this stage's output is correct),
                 measured on a labeled evaluation set.

Each stage still emits a *raw signal* at runtime (verifier tier, buggy-rule
id, self-consistency agreement, top-1 cosine, gate features). The raw
signal is mapped to a probability by a calibrator fitted offline by
`scripts/run_calibration.py` and stored in a committed, versioned artifact
(`seed/fixtures/calibration/calibration.json`). Every calibrated score
carries its sample size and a 95% interval, so a reader can see how much
evidence stands behind it. A stage with no fitted calibrator reports its raw
signal with `calibrated=False` rather than pretending to be calibrated.

`metrics.py` holds the evaluation metrics (ECE, Brier, AUROC, binomial
intervals), `calibrators.py` the fitting/apply code, `artifact.py` the
runtime loader, `stage.py` the `StageConfidence` value passed around the
pipeline.
"""
