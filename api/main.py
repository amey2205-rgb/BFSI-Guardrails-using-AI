import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from guard.pipeline import fail_closed, guard

log = logging.getLogger("guard.api")
app = FastAPI(title="BFSI Guardrail Service", version="0.3.0")


class GuardRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=2000)


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": "invalid request"})


@app.get("/")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "BFSI Guardrail Service"}


@app.post("/guard")
def guard_endpoint(request: GuardRequest) -> dict:
    try:
        return guard(request.session_id, request.text)
    except Exception as exc:  # noqa: BLE001
        log.error("guard failed (%s)\n%s", type(exc).__name__, "".join(traceback.format_tb(exc.__traceback__)))
        return fail_closed()
