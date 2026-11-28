"""PRO-299: the estimate turn ends on a question, and the price is kept.

The staging chat: after the photo question the customer wrote "אין לי תמונות"
and the model answered with the estimate and nothing to answer, so the chat
dead-ended. The same reply carried "הערכת מחיר: 250 ₪" while `quoted_price` was
null, so the lead never held the figure the customer had read.

Driven through the real orchestrator (assigned-pro fast path: a CONTACTED lead
with its pro and no street). The decision itself, the helpers' guards and the
price fallback are unit-tested in `tests/test_next_step_question.py`.
"""

import pytest

from app.core.constants import LeadStatus
from app.core.messages import Messages
from app.services.reply_copy import copy_violations
from tests.copy_util import static_prefix
from tests.e2e import reserved_numbers as R
from tests.e2e.ai_replay import reply

NAME = "נתנאל"
PHOTO_QUESTION = f"{NAME}, תוכל לשלוח תמונה של הנזילה?"
# The staging reply, verbatim in shape: three estimate sentences, no question.
ESTIMATE_NO_QUESTION = (
    f"זה בסדר גמור {NAME}. לפי המחירון של [E2E] אינסטלטור תל אביב, ביקור לצורך "
    "אבחון ותיקון עולה 250₪. הערכת מחיר: 250 ₪. המחיר הסופי ייקבע במקום."
)
ESTIMATE_WITH_QUESTION = (
    f"זה בסדר גמור {NAME}. הערכת מחיר: 250 ₪. המחיר הסופי ייקבע במקום. "
    "באיזו כתובת מדובר?"
)
ADDRESS_MISSING_PREFIX = static_prefix(Messages.Customer.ADDRESS_MISSING_PARTS)


async def _reach_the_photo_question(world, estimate_reply: str) -> None:
    """Name question, then the matched turn that asks for a photo, with the
    estimate reply queued for the customer's "no photos" answer."""
    await world.standard_cast()
    world.ai.script(
        reply("היי, איך קוראים לך ומה קרה?"),
        reply("מעולה.", customer_name=NAME, city="תל אביב", issue="נזילה מתחת לכיור"),
        reply(PHOTO_QUESTION),
        reply(estimate_reply, quoted_price=None),
    )
    await world.send("היי")
    await world.send(f"{NAME} ויש לי נזילה מתחת לכיור בתל אביב")

    lead = await world.lead()
    assert lead is not None and lead["pro_id"], "the pro is matched on this turn"
    assert not lead.get("street"), "no street yet: the address is still to ask"
    assert not lead.get("quoted_price")


@pytest.mark.asyncio
async def test_an_estimate_that_asks_nothing_is_sent_with_the_next_step_and_priced(
    world,
):
    await _reach_the_photo_question(world, ESTIMATE_NO_QUESTION)
    before = len(world.recorder.bodies_to(world.customer))

    await world.send("אין לי תמונות")

    sent = world.recorder.bodies_to(world.customer)
    estimate_turn = sent[before:]
    assert len(estimate_turn) == 1, world.recorder.transcript()
    body = estimate_turn[0]
    # The model's estimate stays, then the ask: the address fields still missing
    # and the time, all in the one bubble. Floor and apartment are both missing,
    # so the private-home hint closes it, after the time question.
    assert body.startswith(ESTIMATE_NO_QUESTION)
    assert ADDRESS_MISSING_PREFIX in body
    for field in ("street", "street_number", "floor", "apartment"):
        assert Messages.Customer.ADDRESS_FIELD_LABELS[field] in body
    time_question = Messages.Customer.ASK_APPOINTMENT_TIME_AFTER_ADDRESS
    assert body.index(ADDRESS_MISSING_PREFIX) < body.index(time_question)
    assert body.endswith(Messages.Customer.ADDRESS_PRIVATE_HOME_HINT)
    assert body.index(time_question) < body.rindex(
        Messages.Customer.ADDRESS_PRIVATE_HOME_HINT
    )
    assert "?" in body
    # No model message in the chat leaves the customer with nothing to answer.
    for message in sent:
        assert (
            "?" in message or ADDRESS_MISSING_PREFIX in message
        ), world.recorder.transcript()
        assert copy_violations(message) == []
    # The figure the customer read is the one the pro's offer will carry.
    lead = await world.lead()
    assert lead["quoted_price"] == "250"
    assert world.ai.pending_script == 0


@pytest.mark.asyncio
async def test_an_estimate_that_already_asks_is_sent_unchanged(world):
    await _reach_the_photo_question(world, ESTIMATE_WITH_QUESTION)
    before = len(world.recorder.bodies_to(world.customer))

    await world.send("אין לי תמונות")

    estimate_turn = world.recorder.bodies_to(world.customer)[before:]
    assert estimate_turn == [ESTIMATE_WITH_QUESTION], world.recorder.transcript()
    assert copy_violations(estimate_turn[0]) == []
    lead = await world.lead()
    assert lead["quoted_price"] == "250"


@pytest.mark.asyncio
async def test_an_offered_leads_stored_price_is_not_overwritten_on_the_fast_path(
    world,
):
    """PRO-271: a NEW lead's pro already holds the figure it was offered, so a
    later estimate the model gives in chat must not rewrite it."""
    await world.standard_cast()
    pro = world.pros[R.PRO_PRIMARY]
    offered = await world.awaiting_approval_job(pro, quoted_price="300")
    await world.expire_state()
    world.ai.script(reply(ESTIMATE_WITH_QUESTION, quoted_price=None))

    await world.send("הצינור ישן מאוד")

    assert world.ai.pending_script == 0, "the turn reached the assigned-pro fast path"
    assert world.recorder.bodies_to(world.customer) == [ESTIMATE_WITH_QUESTION]
    stored = await world.lead_by_id(offered["_id"])
    assert stored["status"] == LeadStatus.NEW
    assert stored["quoted_price"] == "300"
