from backend.app.services.text_utils import (
    estimate_requirement_counts,
    is_small_talk,
    parse_json_response,
)


def test_standalone_greeting_is_small_talk():
    assert is_small_talk("Hello!")
    assert is_small_talk("how are you")
    assert is_small_talk("Thank you.")


def test_question_with_requirement_is_not_small_talk():
    assert not is_small_talk("Hello, what are the password requirements?")
    assert not is_small_talk("What APIs are available?")


def test_requirement_and_story_heuristics():
    text = """
    The system shall lock a user after five failed attempts.
    Password length must be at least 10 characters.
    As a merchant, I want to create a shipment.
    The screen should display the delivery fee.
    """
    req_count, story_count = estimate_requirement_counts(text)
    assert req_count == 3
    assert story_count == 1


def test_parse_json_response_with_fence_and_leading_text():
    assert parse_json_response('```json\n{"items": [{"id": "TC-001"}]}\n```') == {
        "items": [{"id": "TC-001"}]
    }
    assert parse_json_response('Result follows: {"ok": true}') == {"ok": True}
    assert parse_json_response("not JSON") is None
