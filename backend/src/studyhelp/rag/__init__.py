"""Textbook-grounding RAG stage (ARCHITECTURE.md D83).

Grounds `generate()`'s child-facing message in the actual NCERT textbook
chapter (and a paraphrased solution-bank), instead of the LLM's own
unconstrained phrasing. A confidence-gated *optional* input to `generate()`
— never a correctness authority (that remains the deterministic verifier,
D1) and never itself shown to the child; retrieval failure or a below-
threshold match simply means `textbook_context` is `None` and `generate()`
proceeds exactly as it did before this stage existed.

Scoped to 11 of the 14 NCERT topics — `subtraction_borrowing`, `decimals`,
and `boxes_sketches` have no real counterpart in the current textbook
edition (D82) and are deliberately left with no corpus at all, rather than
grounded against a thematically-adjacent-but-wrong chapter.
"""
