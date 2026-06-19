from kitchenos.services.cooking_sessions import service
from kitchenos.services.cooking_sessions.models import SessionStatus, StartSessionRequest


def test_start_and_advance_session():
    session = service.start_session(StartSessionRequest(recipe_id="r1", device_id="oven-1"))
    assert session.status == SessionStatus.ACTIVE
    advanced = service.advance_step(session.session_id)
    assert advanced.current_step == 1


def test_complete_session():
    session = service.start_session(StartSessionRequest(recipe_id="r1", device_id="oven-1"))
    completed = service.complete_session(session.session_id)
    assert completed.status == SessionStatus.COMPLETED
