# Civic Nexus AI service (`services/ai`)

Separate FastAPI microservice that will verify photo category, predict severity
(0-100 with a Low/Medium/High/Critical band and a one-line reason) and build the
bilingual complaint text. Vision inference runs on ONNX Runtime; the LLM is only
used to polish text, with deterministic templates as the fallback.

Chunk 0 contains the service skeleton and `/health`. Inference, ONNX Runtime and
the text pipeline arrive in later chunks.

Run locally:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv/Scripts/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8100
```

Tests and lint:

```bash
pytest -q
ruff check . && ruff format --check . && mypy
```
