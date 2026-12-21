"""Dient de voorzitter zelf een declaratie in, dan zet iemand anders de paraaf."""

from datetime import timedelta

from sqlalchemy import select

from app import intake, mailer, reminders
from app.models import Claim, Event, Status, User, utcnow
from app.security import hash_password

from .conftest import SIGNATURE, login, pdf_bytes
from .test_workflow import IBAN, make_mail, sent_to

DETAILS = {"iban": IBAN, "account_holder": "V. Voorzitter", "description": "Bloemen", "amount": "25,00"}


def text(msg):
    return msg.get_body(("plain",)).get_content()


def _claim_from(db, client, sender):
    intake.process_message(db, make_mail([("bon.pdf", "application/pdf", pdf_bytes())], sender=sender))
    claim = db.scalars(select(Claim).order_by(Claim.id.desc())).first()
    mailer.outbox.clear()
    client.post(f"/c/{claim.token}", data=DETAILS)
    db.expire_all()
    assert claim.status == Status.SUBMITTED.value
    return claim


def _chair_claim(db, client):
    return _claim_from(db, client, "Vera Voorzitter <voorzitter@example.org>")


def _enable(db, *users):
    for u in users:
        u.signs_for_chair = True
    db.commit()


def test_substitute_signs_claim_of_chair(db, client, staff):
    _enable(db, staff["secretary"])
    claim = _chair_claim(db, client)
    assert claim.substitute_signer_id == staff["secretary"].id
    # De vervanger krijgt de taak met uitleg; de voorzitter niet.
    task = [m for m in sent_to("secretaris@example.org") if "Actie nodig" in m["Subject"]]
    assert task and "in plaats van de voorzitter" in text(task[0])
    assert not [m for m in sent_to("voorzitter@example.org") if "Actie nodig" in m["Subject"]]

    # De voorzitter kan zijn eigen declaratie niet goedkeuren.
    login(client, "voorzitter@example.org")
    r = client.post(f"/portal/claims/{claim.id}/action", data={"action": "approve", "signature": SIGNATURE},
                    follow_redirects=False)
    assert "error=not_allowed" in r.headers["location"]
    db.expire_all()
    assert claim.status == Status.SUBMITTED.value

    login(client, "secretaris@example.org")
    page = client.get(f"/portal/claims/{claim.id}").text
    assert "Daarom zet jij de paraaf" in page
    mailer.outbox.clear()
    r = client.post(f"/portal/claims/{claim.id}/action", data={"action": "approve", "signature": SIGNATURE},
                    follow_redirects=False)
    assert "error" not in r.headers["location"]
    db.expire_all()
    assert claim.status == Status.APPROVED.value
    assert claim.approved_by_id == staff["secretary"].id
    assert all(att.stamped_path for att in claim.attachments)

    # De boekhouder ziet in de taakmail waarom iemand anders parafeerde.
    task = [m for m in sent_to("boekhouder@example.org") if "Actie nodig" in m["Subject"]]
    assert task and "Geparafeerd door Sam Secretaris in plaats van de voorzitter" in text(task[0])
    page = client.get(f"/portal/claims/{claim.id}").text
    assert "Geparafeerd door Sam Secretaris in plaats van de voorzitter" in page

    # En de secretaris bij de volgende stap ook.
    login(client, "boekhouder@example.org")
    mailer.outbox.clear()
    client.post(f"/portal/claims/{claim.id}/action", data={"action": "prepare"})
    task = [m for m in sent_to("secretaris@example.org") if "Actie nodig" in m["Subject"]]
    assert task and "in plaats van de voorzitter" in text(task[0])


def test_random_choice_among_several_never_the_chair(db, client, staff):
    _enable(db, staff["secretary"], staff["treasurer"], staff["chair"])
    chosen = set()
    for _ in range(12):
        claim = _chair_claim(db, client)
        chosen.add(claim.substitute_signer_id)
    assert chosen <= {staff["secretary"].id, staff["treasurer"].id}
    assert len(chosen) == 2  # kans dat het 12 keer dezelfde is: 1 op 2048


def test_normal_flow_when_not_chair_or_nobody_set(db, client, staff):
    _enable(db, staff["secretary"])
    claim = _claim_from(db, client, "Piet Jansen <piet@example.org>")
    assert claim.substitute_signer_id is None
    assert [m for m in sent_to("voorzitter@example.org") if "Actie nodig" in m["Subject"]]

    staff["secretary"].signs_for_chair = False
    db.commit()
    claim = _chair_claim(db, client)
    assert claim.substitute_signer_id is None
    assert [m for m in sent_to("voorzitter@example.org") if "Actie nodig" in m["Subject"]]


def test_reminder_goes_to_substitute(db, client, staff):
    _enable(db, staff["secretary"])
    claim = _chair_claim(db, client)
    claim.status_changed_at = utcnow() - timedelta(days=1)
    db.commit()
    mailer.outbox.clear()
    reminders.send_reminders(db)
    assert any(claim.reference in text(m) for m in sent_to("secretaris@example.org"))
    assert not any(claim.reference in text(m) for m in sent_to("voorzitter@example.org"))


def test_admin_setting_and_reassign_when_turned_off(db, client, staff):
    extra = User(email="lid@example.org", name="Lies Lid", password_hash=hash_password("geheim12345"),
                 roles="secretary", signs_for_chair=True)
    db.add(extra)
    db.commit()
    _enable(db, staff["secretary"])
    claim = _chair_claim(db, client)
    current = db.get(User, claim.substitute_signer_id)
    other = extra if current.id == staff["secretary"].id else staff["secretary"]

    login(client, "boekhouder@example.org")  # beheerder
    page = client.get(f"/portal/users/{current.id}").text
    assert "Mag de paraaf zetten als de voorzitter zelf een declaratie indient" in page
    mailer.outbox.clear()
    r = client.post(f"/portal/users/{current.id}", data={
        "name": current.name, "email": current.email, "language": "nl", "roles": ["secretary"], "active": "true"},
        follow_redirects=False)
    assert r.status_code == 303
    db.expire_all()
    assert current.signs_for_chair is False
    assert claim.substitute_signer_id == other.id
    assert [m for m in sent_to(other.email) if "Actie nodig" in m["Subject"]]
    actions = [e.action for e in db.scalars(select(Event).where(Event.claim_id == claim.id))]
    assert actions.count("substitute_signer") == 2


def test_substitute_may_approve_by_link(db, client, staff):
    staff["secretary"].approve_by_link = True
    staff["chair"].approve_by_link = True
    _enable(db, staff["secretary"])
    claim = _chair_claim(db, client)
    mail = [m for m in sent_to("secretaris@example.org") if "Actie nodig" in m["Subject"]][0]
    assert "/a/" in text(mail)
    assert not any("/a/" in text(m) for m in sent_to("voorzitter@example.org"))
    assert claim.status == Status.SUBMITTED.value
