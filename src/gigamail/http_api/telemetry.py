"""The anonymous daily ping's switch, and the notice the console shows.

For the console's windows only: these routes are not MCP tools, and what
the telemetry server sends never reaches the agent."""
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from gigamail import policy
from gigamail.core import telemetry

from . import console_click
from .common import _who

router = APIRouter()

PRIVACY_URL = "https://gigamail.ai/privacy.html"


def _status() -> Dict[str, Any]:
    return {"enabled": telemetry.enabled(),
            # GIGAMAIL_TELEMETRY=0: the switch shows off and cannot be turned on
            "forced_off": telemetry.forced_off(),
            "privacy_url": PRIVACY_URL}


@router.get("/telemetry")
def telemetry_status():
    return _status()


class TelemetryRequest(BaseModel):
    enabled: bool


@router.post("/telemetry")
def set_telemetry(req: TelemetryRequest, request: Request):
    """The person's choice, from the console's own window only."""
    if not console_click.is_console_click(request.headers):
        raise HTTPException(403, "Solo dalla console")
    telemetry.set_enabled(req.enabled)
    policy.audit("telemetry", {"enabled": req.enabled}, "telemetry_switch", detail=_who())
    return _status()


def _lang(lang: str) -> str:
    return lang if lang in ("it", "en") else policy.user_lang()


@router.get("/notice")
def notice(lang: str = ""):
    """The message or survey waiting to be shown, {"notice": null} for none."""
    return {"notice": telemetry.pending_notice(_lang(lang))}


@router.post("/notice/{notice_id}/seen")
def notice_seen(notice_id: str):
    """Shown, and closed without answering: not shown again."""
    telemetry.mark_seen(notice_id)
    return {"ok": True}


class AnswersRequest(BaseModel):
    answers: Dict[str, Any]


@router.post("/notice/{notice_id}/answers")
def notice_answers(notice_id: str, req: AnswersRequest):
    """The person pressed Send on a survey."""
    return {"sent": telemetry.send_answers(notice_id, req.answers)}
