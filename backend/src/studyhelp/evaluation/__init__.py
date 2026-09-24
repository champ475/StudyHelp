"""Offline evaluation harnesses behind the calibration artifact (ARCHITECTURE.md
D86). Never imported on the live request path — only by
`scripts/run_calibration.py` and the tests that pin the harnesses' own
behaviour.

Each module builds a *labeled* evaluation set whose labels come from how the
example was constructed (an injected bug, a random slip, a correct step), from
an independent oracle (plain field equality, not the verifier's own code
path), or from a judge that is kept separate from the model being judged —
never from the stage being evaluated.
"""
