FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY src ./src
COPY alembic.ini ./
COPY alembic ./alembic
COPY scripts ./scripts

# CPU-only torch first, from PyTorch's own CPU wheel index -- sentence-
# transformers (ARCHITECTURE.md D83, local embeddings for the RAG stage)
# pulls in torch, and letting pip resolve it from the default index grabs
# the full CUDA-enabled build (multi-GB) for a container that only ever
# does small-batch CPU inference on an 80MB embedding model.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir -e ".[dev]"

EXPOSE 8000

CMD ["uvicorn", "studyhelp.main:app", "--host", "0.0.0.0", "--port", "8000"]
