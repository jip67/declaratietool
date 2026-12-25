"""Opmerkingen: standaard intern, optioneel zichtbaar voor de indiener; de indiener kan zelf een opmerking meegeven."""

from sqlalchemy import select

from app import mailer, workflow
from app.models import Claim, Comment, User
from app.security import hash_password

from .conftest import login, pdf_bytes

IBAN = "NL91ABNA0417164300"


def _mail_claim(db):
    submitter = workflow.get_or_create_submitter(db, "indiener@example.org", "Ina Indiener")
    claim = workflow.create_claim(db, submitter, [("bon.pdf", "application/pdf", pdf_bytes())], source="mail")
    db.commit()
    return claim


def _details(**extra):
    return {"iban": IBAN, "account_holder": "I. Indiener", "description": "Koffie", "amount": "8,50", **extra}


def test_comment_is_internal_by_default_and_external_when_ticked(db, client, staff):
    claim = _mail_claim(db)
    login(client, "boekhouder@example.org")
    client.post(f"/portal/claims/{claim.id}/comments", data={"text": "Alleen voor ons"})
    client.post(f"/portal/claims/{claim.id}/comments", data={"text": "Graag de originele bon bewaren", "external": "true"})
    comments = db.scalars(select(Comment).order_by(Comment.id)).all()
    assert [c.external for c in comments] == [False, True]

    page = client.get(f"/portal/claims/{claim.id}").text
    assert "badge-internal" in page and "badge-external" in page and 'name="external"' in page

    public = client.get(f"/c/{claim.token}").text
    assert "Graag de originele bon bewaren" in public and "Alleen voor ons" not in public
    assert all("Graag de originele bon bewaren" not in str(m) for m in mailer.outbox)


def test_submitter_adds_comment_when_submitting(db, client, staff):
    claim = _mail_claim(db)
    assert 'name="comment"' in client.get(f"/c/{claim.token}").text
    r = client.post(f"/c/{claim.token}", data=_details(comment="Bon is van de ALV"), follow_redirects=False)
    assert r.status_code == 303
    comment = db.scalar(select(Comment))
    assert comment.text == "Bon is van de ALV" and comment.external and comment.by_submitter and comment.user_id is None
    assert "Bon is van de ALV" in client.get(f"/c/{claim.token}").text

    login(client, "voorzitter@example.org")
    page = client.get(f"/portal/claims/{claim.id}").text
    assert "Bon is van de ALV" in page and "(indiener)" in page


def test_submitter_comment_is_optional_and_kept_on_error(db, client, staff):
    claim = _mail_claim(db)
    r = client.post(f"/c/{claim.token}", data=_details(iban="NL00", comment="Toelichting"))
    assert r.status_code == 422 and "Toelichting" in r.text
    assert db.scalar(select(Comment)) is None
    client.post(f"/c/{claim.token}", data=_details())
    assert db.scalar(select(Comment)) is None


def test_member_sees_only_external_comments_and_can_add_one_when_creating(db, client, staff):
    db.add(User(email="lid@example.org", name="Lies Lid", password_hash=hash_password("geheim12345"), roles="member"))
    db.commit()
    login(client, "lid@example.org")
    client.post("/portal/claims/new", data=_details(comment="Voor de jeugdafdeling"),
                files=[("files", ("bon.pdf", pdf_bytes(), "application/pdf"))])
    claim = db.scalar(select(Claim))
    own = db.scalar(select(Comment))
    assert own.external and own.by_submitter

    client.cookies.clear()
    login(client, "boekhouder@example.org")
    client.post(f"/portal/claims/{claim.id}/comments", data={"text": "Intern: budget checken"})
    client.post(f"/portal/claims/{claim.id}/comments", data={"text": "Wordt deze week betaald", "external": "true"})

    client.cookies.clear()
    login(client, "lid@example.org")
    page = client.get(f"/portal/claims/{claim.id}").text
    assert "Voor de jeugdafdeling" in page and "Wordt deze week betaald" in page
    assert "Intern: budget checken" not in page and 'name="external"' not in page
    assert "comment-flag" not in client.get("/portal").text


def test_staff_comment_on_new_claim_internal_unless_ticked(db, client, staff):
    login(client, "boekhouder@example.org")
    client.post("/portal/claims/new",
                data={"email": "indiener@example.org", "name": "Ina", "comment": "Via de post ontvangen"},
                files=[("files", ("bon.pdf", pdf_bytes(), "application/pdf"))])
    client.post("/portal/claims/new",
                data={"email": "indiener@example.org", "name": "Ina", "comment": "Welkom!", "comment_external": "true"},
                files=[("files", ("bon.pdf", pdf_bytes(), "application/pdf"))])
    comments = db.scalars(select(Comment).order_by(Comment.id)).all()
    assert [(c.text, c.external, c.by_submitter) for c in comments] == [
        ("Via de post ontvangen", False, False), ("Welkom!", True, False)]
