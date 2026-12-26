"""De secretaris kiest de datum van de betaling; de indiener ziet 'ingepland op' of 'betaald op'."""

from datetime import timedelta

from sqlalchemy import select

from app import intake, workflow
from app.models import Claim, Status

from .conftest import SIGNATURE, jpeg_bytes, login
from .test_workflow import IBAN, make_mail, sent_to


def _prepared_claim(db, client):
    intake.process_message(db, make_mail([("bon.jpg", "image/jpeg", jpeg_bytes())]))
    claim = db.scalar(select(Claim))
    client.post(f"/c/{claim.token}", data={"iban": IBAN, "account_holder": "P. Jansen",
                                          "description": "Boodschappen", "amount": "12,50"})
    for email, action in (("voorzitter@example.org", "approve"), ("boekhouder@example.org", "prepare")):
        login(client, email)
        client.post(f"/portal/claims/{claim.id}/action", data={"action": action, "signature": SIGNATURE})
    db.expire_all()
    assert claim.status == Status.PAYMENT_PREPARED.value
    login(client, "secretaris@example.org")
    return claim


def _pay(client, claim, payment_date):
    return client.post(f"/portal/claims/{claim.id}/action", data={"action": "pay", "payment_date": payment_date},
                       follow_redirects=False)


def _choose(client, claim, **data):
    return client.post(f"/portal/claims/{claim.id}/action", data={"action": "pay", **data}, follow_redirects=False)


def test_form_asks_today_or_scheduled(db, client, staff):
    claim = _prepared_claim(db, client)
    page = client.get(f"/portal/claims/{claim.id}").text
    assert "Vandaag betaald" in page and "Ingepland op" in page and "Eerder betaald op" in page
    # Geen keuze vooraf: de secretaris moet zelf kiezen, zodat hij de datum niet over het hoofd ziet.
    assert 'value="today" required data-button' in page and "checked" not in page.split('class="pay"')[1].split("</form>")[0]
    tomorrow = (workflow.local_today() + timedelta(days=1)).isoformat()
    assert f'name="scheduled_date" aria-label="Datum waarop de betaling is ingepland"\n                   min="{tomorrow}"' in page


def test_choice_today(db, client, staff):
    claim = _prepared_claim(db, client)
    _choose(client, claim, payment_when="today", scheduled_date="", earlier_date="")
    db.expire_all()
    assert claim.status == Status.PAID.value and claim.payment_date == workflow.local_today()
    assert "Betaald" in sent_to("piet@example.org")[-1]["Subject"]


def test_choice_scheduled_mail_is_clear(db, client, staff):
    claim = _prepared_claim(db, client)
    when = workflow.local_today() + timedelta(days=5)
    _choose(client, claim, payment_when="scheduled", scheduled_date=when.isoformat())
    db.expire_all()
    assert claim.payment_date == when
    long = workflow.long_date(when, "nl")
    mail = sent_to("piet@example.org")[-1]
    assert mail["Subject"].endswith(f"Betaling ingepland op {long}")
    body = mail.get_content()
    assert f"De betaling wordt uitgevoerd op {long}" in body
    assert "€ 12,50" in body and "P. Jansen" in body
    portal = client.get(f"/portal/claims/{claim.id}").text
    assert 'status-scheduled">Betaling ingepland' in portal


def test_choice_earlier(db, client, staff):
    claim = _prepared_claim(db, client)
    when = workflow.local_today() - timedelta(days=3)
    _choose(client, claim, payment_when="earlier", earlier_date=when.isoformat())
    db.expire_all()
    assert claim.payment_date == when


def test_choice_dates_must_fit_the_choice(db, client, staff):
    claim = _prepared_claim(db, client)
    today = workflow.local_today()
    for data, error in (
        ({"payment_when": "scheduled", "scheduled_date": ""}, "payment_scheduled_missing"),
        ({"payment_when": "scheduled", "scheduled_date": today.isoformat()}, "payment_scheduled_future"),
        ({"payment_when": "earlier", "earlier_date": ""}, "payment_earlier_missing"),
        ({"payment_when": "earlier", "earlier_date": (today + timedelta(days=2)).isoformat()}, "payment_earlier_past"),
        ({"payment_when": "scheduled", "scheduled_date": (today + timedelta(days=400)).isoformat()}, "payment_date_range"),
        ({"payment_when": "gisteren"}, "payment_date_invalid"),
    ):
        r = _choose(client, claim, **data)
        assert f"error={error}" in r.headers["location"], data
        db.expire_all()
        assert claim.status == Status.PAYMENT_PREPARED.value


def test_scheduled_payment_is_shown_to_submitter(db, client, staff):
    claim = _prepared_claim(db, client)
    when = workflow.local_today() + timedelta(days=2)
    _pay(client, claim, when.isoformat())
    db.expire_all()
    assert claim.status == Status.PAID.value
    assert claim.payment_date == when
    text = f"De betaling is ingepland op {workflow.long_date(when, 'nl')}"
    mail = sent_to("piet@example.org")[-1]
    assert "Betaling ingepland" in mail["Subject"]
    assert f"De betaling wordt uitgevoerd op {workflow.long_date(when, 'nl')}" in mail.get_content()
    assert text in client.get(f"/c/{claim.token}").text
    portal = client.get(f"/portal/claims/{claim.id}").text
    assert text in portal and "betaaldatum" in portal


def test_today_or_past_shows_paid_on(db, client, staff):
    claim = _prepared_claim(db, client)
    when = workflow.local_today() - timedelta(days=1)
    _pay(client, claim, when.isoformat())
    db.expire_all()
    mail = sent_to("piet@example.org")[-1]
    assert "Betaald" in mail["Subject"]
    assert f"Betaald op {workflow.long_date(when, 'nl')}" in mail.get_content()


def test_scheduled_becomes_paid_when_date_passes(db, client, staff, monkeypatch):
    claim = _prepared_claim(db, client)
    when = workflow.local_today() + timedelta(days=2)
    _pay(client, claim, when.isoformat())
    db.expire_all()
    monkeypatch.setattr(workflow, "local_today", lambda: when)
    assert workflow.payment_note(claim, "nl") == f"Betaald op {workflow.long_date(when, 'nl')}."


def test_invalid_or_out_of_range_dates_are_refused(db, client, staff):
    claim = _prepared_claim(db, client)
    for value, error in (("morgen", "payment_date_invalid"),
                         ((workflow.local_today() + timedelta(days=400)).isoformat(), "payment_date_range"),
                         ((workflow.local_today() - timedelta(days=100)).isoformat(), "payment_date_range")):
        r = _pay(client, claim, value)
        assert f"error={error}" in r.headers["location"]
        db.expire_all()
        assert claim.status == Status.PAYMENT_PREPARED.value


def test_undo_clears_payment_date(db, client, staff):
    claim = _prepared_claim(db, client)
    _pay(client, claim, workflow.local_today().isoformat())
    client.post(f"/portal/claims/{claim.id}/action", data={"action": "undo"})
    db.expire_all()
    assert claim.status == Status.PAYMENT_PREPARED.value and claim.payment_date is None


def test_old_paid_claims_fall_back_to_click_date(db, client, staff):
    claim = _prepared_claim(db, client)
    _pay(client, claim, "")
    db.expire_all()
    claim.payment_date = None
    db.commit()
    assert workflow.payment_note(claim, "en") == f"Paid on {workflow.long_date(workflow.local_today(), 'en')}."


def test_long_date():
    from datetime import date
    assert workflow.long_date(date(2026, 11, 10), "nl") == "10 november 2026"
    assert workflow.long_date(date(2026, 11, 10), "en") == "November 10, 2026"
