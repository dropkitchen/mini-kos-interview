"""Cooking-session business logic (transport-agnostic)."""

from __future__ import annotations

from kitchenos.core.bus import publish_event
from kitchenos.core.config import get_settings
from kitchenos.core.events import EventType
from kitchenos.core.storage import Repository

from .models import CookingSession, SessionStatus, StartSessionRequest

SOURCE = "kitchenos.cooking-sessions"


def _repo() -> Repository:
    return Repository(get_settings().sessions_table)


def start_session(req: StartSessionRequest) -> CookingSession:
    session = CookingSession(recipe_id=req.recipe_id, device_id=req.device_id)
    _repo().put(_to_item(session))
    publish_event(
        SOURCE,
        EventType.SESSION_STARTED,
        {
            "session_id": session.session_id,
            "recipe_id": session.recipe_id,
            "device_id": session.device_id,
        },
    )
    return session


def get_session(session_id: str) -> CookingSession | None:
    item = _repo().get(_pk(session_id))
    return CookingSession.model_validate(item) if item else None


def advance_step(session_id: str) -> CookingSession:
    session = _require(session_id)
    session.current_step += 1
    _repo().put(_to_item(session))
    return session


def complete_session(session_id: str) -> CookingSession:
    session = _require(session_id)
    session.status = SessionStatus.COMPLETED
    _repo().put(_to_item(session))
    publish_event(SOURCE, EventType.SESSION_COMPLETED, {"session_id": session_id})
    return session


def on_device_telemetry(detail: dict) -> None:
    """Event consumer: stamp the latest device temperature onto active sessions
    for that device."""
    device_id = detail.get("device_id")
    temperature = detail.get("temperature_c")
    if device_id is None or temperature is None:
        return
    for item in _repo().scan():
        session = CookingSession.model_validate(item)
        if session.device_id == device_id and session.status == SessionStatus.ACTIVE:
            session.last_temperature_c = float(temperature)
            _repo().put(_to_item(session))


def _require(session_id: str) -> CookingSession:
    session = get_session(session_id)
    if session is None:
        raise KeyError(f"unknown session {session_id}")
    return session


def _pk(session_id: str) -> str:
    return f"SESSION#{session_id}"


def _to_item(session: CookingSession) -> dict:
    item = session.model_dump(mode="json")
    item["pk"] = _pk(session.session_id)
    return item
