"""Request-ID correlation, access logging and readiness checks."""
import contextvars
import logging
import time
import uuid

from fastapi import APIRouter, Response
from sqlalchemy import func, select, text
from starlette.middleware.base import BaseHTTPMiddleware

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default="-"
)
logger = logging.getLogger("app.access")

LOG_FORMAT = "%(asctime)s [%(levelname)s] [%(request_id)s] %(name)s: %(message)s"


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    for handler in logging.getLogger().handlers:
        handler.addFilter(RequestIdFilter())
        if handler.formatter and "request_id" not in (handler.formatter._fmt or ""):
            handler.setFormatter(logging.Formatter(LOG_FORMAT))


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Tag each request with an ID (honouring a sane inbound X-Request-ID).

    Only method, path, status and duration are logged -- never query strings
    or bodies, which can contain patient identifiers.
    """

    async def dispatch(self, request, call_next):
        inbound = request.headers.get("x-request-id", "")
        rid = inbound if 0 < len(inbound) <= 64 and inbound.isprintable() else uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("%s %s -> unhandled error", request.method, request.url.path)
            raise
        else:
            duration_ms = (time.perf_counter() - started) * 1000
            response.headers["X-Request-ID"] = rid
            if request.url.path != "/health":
                logger.info(
                    "%s %s -> %s %.0fms",
                    request.method, request.url.path, response.status_code, duration_ms,
                )
            return response
        finally:
            request_id_var.reset(token)


router = APIRouter()


@router.get("/health/ready", tags=["Health"])
async def readiness(response: Response):
    """Readiness: DB reachable, plus casesheet pipeline backlog counts."""
    from app.casesheet.models import CasesheetSession, SessionStatus
    from app.config.database import AsyncSessionLocal

    checks: dict = {}
    ok = True
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
            rows = await db.execute(
                select(CasesheetSession.status, func.count())
                .where(CasesheetSession.status.in_([
                    SessionStatus.PROCESSING, SessionStatus.FAILED,
                ]))
                .group_by(CasesheetSession.status)
            )
            checks["database"] = "ok"
            checks["casesheet_sessions"] = {status: n for status, n in rows.all()}
    except Exception:
        logging.getLogger(__name__).exception("Readiness DB check failed")
        checks["database"] = "unavailable"
        ok = False
    if not ok:
        response.status_code = 503
    return {"status": "ready" if ok else "unavailable", "checks": checks}
