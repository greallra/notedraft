"""HTTP layer: auth, request checks, error mapping. Runs locally with uvicorn and on Lambda through Mangum."""

import hmac
import logging
import os
import time
import uuid

import anthropic
import groq
from fastapi import Depends, FastAPI, Header, HTTPException
from mangum import Mangum

from notedraft.draft import DraftError, draft_note
from notedraft.schemas import DraftRequest
from notedraft.secrets import load_secrets

load_secrets()  # on Lambda: read the API keys from SSM, once per cold start (no-op locally)

log = logging.getLogger("notedraft")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="NoteDraft API")


def require_api_key(x_api_key: str = Header(default="")) -> None:
    expected = os.environ.get("NOTEDRAFT_API_KEY", "")
    # Fail closed if the server has no key configured. compare_digest avoids leaking the key through timing.
    if not expected or not hmac.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/draft-note", dependencies=[Depends(require_api_key)])
def post_draft_note(req: DraftRequest) -> dict:
    request_id = uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        result = draft_note(req.text, req.client_name, req.minutes)
    except DraftError as e:
        log.warning("draft failed id=%s reason=%s", request_id, type(e).__name__)
        raise HTTPException(status_code=422, detail=str(e)) from e
    # Both providers (see llm.py) get the same handling.
    except (anthropic.RateLimitError, groq.RateLimitError) as e:
        log.warning("rate limited id=%s", request_id)
        raise HTTPException(status_code=503, detail="Busy, try again shortly.") from e
    except (anthropic.APIError, groq.APIError) as e:
        # The provider's error message describes the request problem (bad param, bad key), never the note text.
        log.error(
            "model error id=%s type=%s status=%s message=%s",
            request_id,
            type(e).__name__,
            getattr(e, "status_code", None),
            getattr(e, "message", str(e)),
        )
        raise HTTPException(status_code=502, detail="The model call failed.") from e

    # Lengths and timings only, never the text (CLAUDE.md).
    log.info(
        "drafted id=%s model=%s input_chars=%d code=%s warnings=%d ms=%d",
        request_id,
        result["model"],
        len(req.text),
        result["billing"]["code"],
        len(result["warnings"]),
        (time.perf_counter() - start) * 1000,
    )
    return result


handler = Mangum(app)
