"""Follow-ups after opening a saved research answer keep that answer in context."""

from types import SimpleNamespace
from uuid import uuid4

from app.services.session_context import (
    SESSION_HISTORY_TURN_LIMIT,
    expand_query_for_retrieval,
    format_session_context,
    is_new_topic_query,
    prepend_anchor_log,
    trim_session_logs,
)


def _log(query: str, answer: str = "answer", visa: str = "h4_ead"):
    return SimpleNamespace(
        id=uuid4(),
        query=query,
        answer=answer,
        visa_type_detected=visa,
    )


def test_prepend_anchor_when_the_new_session_does_not_contain_it():
    anchor = _log("What are the requirements for H4 EAD eligibility?")
    newer = _log("What forms are needed for that?")
    merged = prepend_anchor_log([newer], anchor)
    assert [log.id for log in merged] == [anchor.id, newer.id]


def test_prepend_ignores_missing_anchor():
    newer = _log("What forms are needed for that?")
    assert prepend_anchor_log([newer], None) == [newer]


def test_prepend_skips_duplicate_anchor():
    anchor = _log("What are the requirements for H4 EAD eligibility?")
    merged = prepend_anchor_log([anchor], anchor)
    assert merged == [anchor]


def test_full_session_window_drops_the_anchor():
    anchor = _log("What are the requirements for H4 EAD eligibility?")
    followups = [_log(f"Follow-up {i}") for i in range(SESSION_HISTORY_TURN_LIMIT)]
    trimmed = trim_session_logs(prepend_anchor_log(followups, anchor))
    assert len(trimmed) == SESSION_HISTORY_TURN_LIMIT
    assert all(log.id != anchor.id for log in trimmed)
    assert trimmed[0] is followups[0]


def test_resumed_history_follow_up_uses_the_visible_question():
    """Opening Recent Research shows one answer, then the user asks about it.

    The saved row is not in the new session. Prepending it is what makes
    "What forms are needed for that?" retrieve the H-4 EAD question on screen.
    """
    anchor = _log(
        "What are the requirements for H4 EAD eligibility?",
        answer="H-4 spouses may apply for an EAD when the principal has an approved I-140.",
        visa="h4_ead",
    )
    resumed = format_session_context(trim_session_logs(prepend_anchor_log([], anchor)))
    follow = "What forms are needed for that?"

    assert resumed.turn_count == 1
    assert resumed.last_query == anchor.query
    assert resumed.last_visa_type == "h4_ead"
    assert not is_new_topic_query(follow, resumed)

    expanded = expand_query_for_retrieval(follow, resumed, new_topic=False)
    assert "H4 EAD eligibility" in expanded
    assert follow in expanded


def test_empty_session_without_anchor_drops_the_follow_up_reference():
    """The bug: a brand-new session id has no prior turn, so 'that' has no referent."""
    empty = format_session_context([])
    follow = "What forms are needed for that?"
    assert empty.turn_count == 0
    assert is_new_topic_query(follow, empty)
    assert expand_query_for_retrieval(follow, empty, new_topic=True) == follow


def test_later_follow_up_keeps_the_opened_answer_ahead_of_new_turns():
    anchor = _log("What are the requirements for H4 EAD eligibility?")
    first_follow = _log("What forms are needed for that?")
    merged = trim_session_logs(prepend_anchor_log([first_follow], anchor))
    session = format_session_context(merged)
    second = "Which filing fee applies?"
    assert session.turn_count == 2
    assert session.last_query == first_follow.query
    assert "H4 EAD eligibility" in session.text
    expanded = expand_query_for_retrieval(second, session, new_topic=False)
    assert first_follow.query in expanded
