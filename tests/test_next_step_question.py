"""PRO-299: a pro-phase reply never leaves the customer with nothing to answer.

The staging chat that motivated it: after "אין לי תמונות" the model gave the
estimate and stopped, so the conversation dead-ended and the lead carried no
`quoted_price`. The whole turn through the real orchestrator is in
`tests/e2e/test_e2e_next_step_question.py`; what is pinned here is the pure
decision (`reply_copy`) and the pipeline helpers' guard branches, which the e2e
flow does not reach (a deal turn, a failed lead read, the lead's stored time).
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import app.services.conversation_pipeline as conversation_pipeline
import app.services.workflow_service as workflow_service
from app.core.messages import Messages
from app.services.lead_manager_service import is_address_complete
from app.services.reply_copy import next_step_question, price_in_estimate

NO_QUESTION = "זה בסדר גמור. הערכת מחיר: 250 ₪. המחיר הסופי ייקבע במקום."


HINT = Messages.Customer.ADDRESS_PRIVATE_HOME_HINT
TIME_AFTER_ADDRESS = Messages.Customer.ASK_APPOINTMENT_TIME_AFTER_ADDRESS


def _address(kind: str) -> SimpleNamespace:
    """ "complete": every part; "city_only": floor and apartment missing too, so the
    gate's sentence carries the private-home hint; "apartment_only": one part
    missing, so it does not."""
    parts = dict(
        street="הרצל", street_number="5", city="תל אביב", floor="2", apartment="4"
    )
    if kind == "city_only":
        parts.update(street=None, street_number=None, floor=None, apartment=None)
    elif kind == "apartment_only":
        parts.update(apartment=None)
    return SimpleNamespace(**parts)


def _gate_sentence(kind: str) -> str:
    return is_address_complete(_address(kind))[1]


# ---------------------------------------------------------------------------
# price_in_estimate
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("הערכת מחיר: 250 ₪", "250"),
        ("הערכת מחיר: 300-450 ₪", "300-450"),
        ("הערכת מחיר: 300 - 450 ₪", "300-450"),
        ("הערכת מחיר: 1,200 ₪", "1200"),
        ("הערכת מחיר: 1,200-1,500 ₪", "1200-1500"),
        (NO_QUESTION, "250"),
        # Only the prescribed line is a quote: a figure inside a sentence, or a
        # reply with no estimate at all, quotes nothing.
        ("ביקור לצורך אבחון ותיקון עולה 250₪ בדרך כלל", None),
        ("אין לי תמונות", None),
        ("", None),
    ],
)
def test_price_in_estimate_reads_only_the_estimate_line(text, expected):
    assert price_in_estimate(text) == expected


# ---------------------------------------------------------------------------
# next_step_question
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, kind, has_time, expect",
    [
        # The model asked: its question is left alone, whatever is missing.
        ("באיזו קומה זה?", "city_only", False, "none"),
        (NO_QUESTION, "city_only", True, "sentence"),
        (NO_QUESTION, "apartment_only", False, "sentence_then_time"),
        (NO_QUESTION, "city_only", False, "sentence_then_time_then_hint"),
        (NO_QUESTION, "complete", False, "time"),
        (NO_QUESTION, "complete", True, "none"),
    ],
    ids=[
        "model_already_asked",
        "address_missing_time_known",
        "one_part_missing_no_time",
        "private_home_hint_goes_last",
        "address_known_time_missing",
        "nothing_left_to_ask",
    ],
)
def test_next_step_question_asks_what_is_still_missing(text, kind, has_time, expect):
    sentence = _gate_sentence(kind)
    bare = sentence[: -len(HINT)] if sentence.endswith(HINT) else sentence
    expected = {
        "none": None,
        "sentence": sentence,
        "sentence_then_time": f"{sentence}\n{TIME_AFTER_ADDRESS}",
        "sentence_then_time_then_hint": f"{bare}\n{TIME_AFTER_ADDRESS}{HINT}",
        "time": Messages.Customer.ASK_APPOINTMENT_TIME,
    }[expect]
    if expect == "sentence_then_time_then_hint":
        assert sentence.endswith(HINT), "this row needs the hint to be in play"

    got = next_step_question(text, _address(kind), has_time, is_address_complete)

    assert got == expected
    if expect == "sentence_then_time":
        assert got.endswith("?"), "with no hint the chat ends on the time question"


@pytest.mark.parametrize("kind", ["city_only", "apartment_only"])
def test_next_step_question_leaves_the_address_gates_own_reask_alone(kind):
    """The gate's re-ask ends with a full stop, not "?", and is itself the ask:
    appending the time question to it would double the question."""
    reply = _gate_sentence(kind)
    assert "?" not in reply

    got = next_step_question(reply, _address(kind), False, is_address_complete)

    assert got is None


# ---------------------------------------------------------------------------
# _known_booking: what the conversation holds after this turn
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lead_time, extracted_time, expected",
    [
        ("pending", None, False),
        ("not specified", None, False),
        ("", None, False),
        (None, None, False),
        ("מחר ב-10:00", None, True),
        ("pending", "מחר ב-10:00", True),
    ],
)
def test_known_booking_counts_a_time_only_when_a_real_one_is_held(
    lead_time, extracted_time, expected
):
    lead = {"appointment_time": lead_time}
    extracted = SimpleNamespace(appointment_time=extracted_time)

    _address_held, has_time = conversation_pipeline._known_booking(
        lead, extracted, "תל אביב"
    )

    assert has_time is expected


def test_known_booking_overlays_this_turns_extraction_on_the_stored_address():
    lead = {"street": "הרצל", "street_number": "5", "floor": "1", "city": "חיפה"}
    extracted = SimpleNamespace(floor="3", appointment_time=None)

    address, _ = conversation_pipeline._known_booking(lead, extracted, "תל אביב")

    assert (address.street, address.street_number) == ("הרצל", "5")
    assert address.floor == "3", "this turn's value wins over the stored one"
    assert address.city == "חיפה", "the lead's city is read before the turn's"
    assert address.apartment is None

    no_city, _ = conversation_pipeline._known_booking({}, extracted, "תל אביב")
    assert no_city.city == "תל אביב", "the turn's city fills in when none is stored"


# ---------------------------------------------------------------------------
# _with_next_step: the guards that leave the model's reply alone
# ---------------------------------------------------------------------------


def _response(is_deal: bool) -> SimpleNamespace:
    return SimpleNamespace(is_deal=is_deal, extracted_data=SimpleNamespace())


@pytest.mark.asyncio
async def test_with_next_step_leaves_a_deal_turn_alone_without_reading_the_lead():
    leads = AsyncMock()

    got = await conversation_pipeline._with_next_step(
        NO_QUESTION, _response(True), "lead-1", None, leads, is_address_complete, "c"
    )

    assert got == NO_QUESTION
    leads.find_one.assert_not_awaited()


@pytest.mark.asyncio
async def test_with_next_step_fails_open_when_the_lead_cannot_be_read():
    leads = AsyncMock()
    leads.find_one.side_effect = RuntimeError("mongo down")

    got = await conversation_pipeline._with_next_step(
        NO_QUESTION, _response(False), "lead-1", None, leads, is_address_complete, "c"
    )

    assert got == NO_QUESTION, "the customer still gets the model's reply"


# ---------------------------------------------------------------------------
# _quoted_price_of: the model's figure first, else the line the customer read
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "model_price, sent, expected",
    [
        ("300", NO_QUESTION, "300"),
        (None, NO_QUESTION, "250"),
        (None, "הערכת מחיר: 1,200-1,500 ₪", "1200-1500"),
        (None, "ביקור עולה 250₪", None),
        # An unusable model value does not hide the figure the customer read.
        ("שלחו הודעה ל-0501234567", NO_QUESTION, "250"),
    ],
)
def test_quoted_price_of_falls_back_to_the_estimate_line(model_price, sent, expected):
    response = SimpleNamespace(extracted_data=SimpleNamespace(quoted_price=model_price))

    got = conversation_pipeline._quoted_price_of(
        response, sent, workflow_service._clean_quoted_price
    )

    assert got == expected
