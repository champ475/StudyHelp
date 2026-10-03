# Content templates (ARCHITECTURE.md D95)

One JSON file per template, under `class<NN>/`. Each names a registered
generator in `studyhelp/content/generators.py` and is expanded by
`scripts/generate_problems.py` into ordinary problem fixtures under
`../problems/<topic>/`, which are committed and reviewed. CI fails if a
committed fixture is stale (`--check`).

```json
{
  "template_id": "c07.simple_equations.two_step",
  "generator": "linear_equation_two_step",
  "count": 10,
  "seed": 7,
  "ncert_ref": {"class": 7, "chapter": 4, "chapter_title": "...", "topic": "c07.simple_equations"},
  "params": {"coefficient": [2, 9], "solution": [-10, 12]}
}
```

Every generated problem must pass `validate_engine_problem()` (CAS-checked)
before anything is written. Templates are added per grade, after that
grade's chapter audit is confirmed with Arnav.
