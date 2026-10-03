"""The DAG frontier, shared by the grade-agnostic engine verifier (D91).

Class 5's per-topic verifiers keep their own `_frontier` copies on purpose
— their tuned behavior (e.g. subtraction's whole-graph search, D44) is
pinned by golden suites and isn't touched by the engine refactor."""

from studyhelp.schemas.step_schema import Problem


def frontier_ids(problem: Problem, accepted_step_ids: list[str]) -> set[str]:
    """Entry nodes before anything is accepted; afterwards, every node an
    accepted node points to, minus nodes already accepted."""
    if not accepted_step_ids:
        return set(problem.entry_step_ids())
    frontier: set[str] = set()
    for step_id in accepted_step_ids:
        node = problem.node(step_id)
        if node is not None:
            frontier.update(node.next)
    return frontier - set(accepted_step_ids)
