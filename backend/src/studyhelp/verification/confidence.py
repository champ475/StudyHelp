"""Named confidence thresholds — the false-negative bias (ARCHITECTURE.md D2)
implemented as explicit, tested constants rather than emergent behavior."""

ACCEPT_THRESHOLD: float = 0.9
"""Confidence at or above which a match is a clean, unambiguous accept."""

REJECT_THRESHOLD: float = 0.75
"""Minimum confidence-of-wrongness required to flag a step as an error.
Below this, the verifier does not interrupt — bias toward false negatives
(CLAUDE.md; ARCHITECTURE.md D2). Wrongly telling a child a correct step is
wrong is worse than occasionally missing a real error."""

NON_ADJACENT_MATCH_CONFIDENCE: float = 0.85
"""Confidence assigned to an exact match against a graph-valid but
non-adjacent node (step-graph DAG, ARCHITECTURE.md D11). Accepted, but below
ACCEPT_THRESHOLD so it's surfaced (`non_adjacent_valid_match`) for review
rather than treated identically to a clean frontier hit."""

NUMERIC_EQUIVALENCE_CONFIDENCE: float = 0.95
"""Engine verifier (ARCHITECTURE.md D91): an accept whose equivalence was
established by numeric probing alone (every probe point agreed, but the
bounded symbolic steps couldn't confirm a zero difference — `mathexpr/
equivalence.py`). Above ACCEPT_THRESHOLD — probing at 40 digits over
several random rational points is strong evidence — but kept distinct
from a symbolic 1.0 so the two are separately calibratable."""

UNDECIDED_PASSTHROUGH_CONFIDENCE: float = 0.5
"""Engine verifier: the maths couldn't be settled either way (solver gave
up, too few usable probe points). Passed through, never rejected — D2's
bias toward false negatives applied to genuine undecidability."""
