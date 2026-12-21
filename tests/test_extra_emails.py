from sqlalchemy import select

from app import intake, mailer, workflow
from app.models import Claim, Submitter, User, UserEmail

from .conftest import jpeg_bytes, login
from .test_users import add_user
from .test_workflow import make_mail


def set_extra(client, user, extra, email=None):
    return client.post(
        f"/portal/users/{user.id}",
        data={"name": user.name, "email": email or user.email, "roles": user.roles.split(","), "active": "true",
              "extra_emails": extra},
        follow_redirects=False,
    )


def test_admin_adds_and_removes_extra_addresses(db, client, staff):
    member = add_user(db)
    login(client, "boekhouder@example.org")
    r = set_extra(client, member, "Werk@Example.org\nprive@example.org, lid@example.org")
    assert r.status_code == 303
    db.refresh(member)
    assert member.extra_addresses == ["prive@example.org", "werk@example.org"]
    page = client.get(f"/portal/users/{member.id}")
    assert "werk@example.org" in page.text
    assert "werk@example.org" in client.get("/portal/users").text

    r = set_extra(client, member, "werk@example.org")
    assert r.status_code == 303
    db.expire_all()
    assert db.get(User, member.id).extra_addresses == ["werk@example.org"]


def test_extra_address_must_be_free(db, client, staff):
    member = add_user(db)
    login(client, "boekhouder@example.org")
    assert set_extra(client, member, "voorzitter@example.org").status_code == 422
    assert set_extra(client, member, "geen-adres").status_code == 422
    assert set_extra(client, member, "werk@example.org").status_code == 303
    other = add_user(db, email="ander@example.org")
    assert set_extra(client, other, "werk@example.org").status_code == 422
    # Ook als hoofdadres of voor een nieuwe gebruiker is een extra adres bezet.
    assert set_extra(client, other, "", email="werk@example.org").status_code == 422
    r = client.post("/portal/users", data={"name": "X", "email": "werk@example.org", "password": "geheim12345"})
    assert r.status_code == 422


def test_mail_from_extra_address_counts_as_user(db, client, staff):
    member = add_user(db)
    login(client, "boekhouder@example.org")
    set_extra(client, member, "werk@example.org")
    mailer.outbox.clear()
    result = intake.process_message(
        db, make_mail([("bon.jpg", "image/jpeg", jpeg_bytes())], sender="Lies <werk@example.org>"))
    assert result.startswith("created:")
    claim = db.scalar(select(Claim))
    assert claim.submitter.email == "lid@example.org"
    assert db.scalar(select(Submitter).where(Submitter.email == "werk@example.org")) is None
    # De bevestiging gaat naar het hoofdadres.
    assert any("lid@example.org" in m["To"] for m in mailer.outbox)
    assert not any("werk@example.org" in m["To"] for m in mailer.outbox)

    client.cookies.clear()
    login(client, "lid@example.org")
    assert claim.reference in client.get("/portal?view=all").text


def test_login_with_extra_address(db, client, staff):
    member = add_user(db)
    db.add(UserEmail(user_id=member.id, email="werk@example.org"))
    db.commit()
    login(client, "Werk@Example.org")
    page = client.get("/account")
    assert page.status_code == 200 and "werk@example.org" in page.text


def test_earlier_claims_move_to_main_address(db, client, staff):
    member = add_user(db)
    intake.process_message(db, make_mail([("bon.jpg", "image/jpeg", jpeg_bytes())], sender="Lies <werk@example.org>"))
    claim = db.scalar(select(Claim))
    assert claim.submitter.email == "werk@example.org"
    login(client, "boekhouder@example.org")
    set_extra(client, member, "werk@example.org")
    db.expire_all()
    claim = db.get(Claim, claim.id)
    assert claim.submitter.email == "lid@example.org"
    assert db.scalars(select(Submitter)).all() == [claim.submitter]


def test_chair_submitting_from_extra_address_gets_substitute(db, staff):
    chair = staff["chair"]
    chair.extra_emails.append(UserEmail(email="vera@prive.example"))
    db.commit()
    claim = workflow.create_claim(db, workflow.get_or_create_submitter(db, "vera@prive.example"),
                                  [("bon.jpg", "image/jpeg", jpeg_bytes())], source="email")
    db.commit()
    assert workflow.submitting_chair(db, claim).id == chair.id


def test_deleting_user_frees_extra_addresses(db, client, staff):
    member = add_user(db)
    db.add(UserEmail(user_id=member.id, email="werk@example.org"))
    db.commit()
    login(client, "boekhouder@example.org")
    client.post(f"/portal/users/{member.id}/delete")
    db.expire_all()
    assert db.scalar(select(UserEmail)) is None
