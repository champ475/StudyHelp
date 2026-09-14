"""Embed every `rag_corpus/<topic>.json` passage file and write the
corresponding flat cosine index (ARCHITECTURE.md D83). Run this after
`build_rag_corpus.py`, and re-run it any time the corpus changes — it's a
full rebuild per topic, not an incremental update.

Run: `python scripts/build_rag_index.py` from `backend/`.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from studyhelp.rag.corpus import PassageFile  # noqa: E402
from studyhelp.rag.embeddings import embed  # noqa: E402
from studyhelp.rag.index import FlatIndex  # noqa: E402

BACKEND_ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = BACKEND_ROOT / "src" / "studyhelp" / "seed" / "fixtures" / "rag_corpus"
INDEX_DIR = BACKEND_ROOT / "src" / "studyhelp" / "seed" / "fixtures" / "rag_index"


def main() -> None:
    if not CORPUS_DIR.exists():
        print(f"{CORPUS_DIR} does not exist — run build_rag_corpus.py first", file=sys.stderr)
        raise SystemExit(1)

    for corpus_path in sorted(CORPUS_DIR.glob("*.json")):
        passage_file = PassageFile.model_validate_json(corpus_path.read_text(encoding="utf-8"))
        if not passage_file.passages:
            print(f"{passage_file.topic}: 0 passages, skipping index build")
            continue
        vectors = embed([p.text for p in passage_file.passages])
        ids = [p.id for p in passage_file.passages]
        FlatIndex(ids=ids, vectors=vectors).save(INDEX_DIR, passage_file.topic)
        print(f"{passage_file.topic}: indexed {len(ids)} passages -> {INDEX_DIR}")


if __name__ == "__main__":
    main()
