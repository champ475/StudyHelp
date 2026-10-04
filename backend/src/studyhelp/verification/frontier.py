"""The DAG frontier, shared by the grade-agnostic engine verifier (D91).

Class 5's per-topic verifiers keep their own `_frontier` copies on purpose
— their tuned behavior (e.g. subtraction's whole-graph search, D44) is
pinned by golden suites and isn't touched by the engine refactor."""

from studyhelp.schemas.step_schema import Problem


def frontier_ids(problem: Problem, accepted_step_ids: list[str]) -> set[str]:
    """Entry nodes before anything is accepted; afterwards, every node an
    accepted node points to, minus nodes already accepted.

    A structured proof's graph is a dependency graph instead (D102): its
    frontier is every unproved statement whose premises (the nodes that
    point at it) are all proved."""
    if any(n.check is not None and n.check.kind == "proof_step" for n in problem.step_graph):
        accepted = set(accepted_step_ids)
        return {
            n.step_id
            for n in problem.step_graph
            if n.step_id not in accepted
            and all(n.step_id not in m.next or m.step_id in accepted for m in problem.step_graph)
        }
    if not accepted_step_ids:
        return set(problem.entry_step_ids())
    frontier: set[str] = set()
    for step_id in accepted_step_ids:
        node = problem.node(step_id)
        if node is not None:
            frontier.update(node.next)
    return frontier - set(accepted_step_ids)
