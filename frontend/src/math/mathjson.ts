// LaTeX (what the MathLive editor holds) -> NON-canonical MathJSON (what the
// backend verifies), via the same Compute Engine version whose real output
// the backend's contract test pins (backend/tests/unit/mathexpr/
// test_compute_engine_contract.py, ARCHITECTURE.md D96).
//
// `canonical: false` is load-bearing: canonicalisation reduces 4/6 to 2/3
// and reorders terms, destroying the literal form the backend's form
// constraints ("is it simplified?") read.
//
// The engine is loaded lazily on first use: it is a large dependency and
// Class 5 (free-text) sessions never need it.

type Engine = { parse: (latex: string, options: { canonical: boolean }) => { json: unknown } };

let enginePromise: Promise<Engine> | null = null;

async function engine(): Promise<Engine> {
  enginePromise ??= import("@cortex-js/compute-engine").then(
    ({ ComputeEngine }) => new ComputeEngine() as unknown as Engine,
  );
  return enginePromise;
}

export async function latexToMathJson(latex: string): Promise<unknown> {
  const ce = await engine();
  return ce.parse(latex, { canonical: false }).json;
}
