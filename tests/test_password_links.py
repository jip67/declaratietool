import re

from app import mailer
from app.models import User
from app.routes import auth
from app.security import hash_password, verify_password

from .conftest import login

LINK = re.compile(r"http://testserver(/login/password/\S+)")


def _link(msg) -> str:
    return LINK.search(msg.get_content()).group(1)


def test_login_page_has_forgot_link(client):
    assert 'href="/login/forgot"' in client.get("/login").text


def test_create_user_without_password_sends_welcome(db, client, staff):
    login(client, "boekhouder@example.org")
    r = client.post("/portal/users", data={"email": "Nieuw@Example.org", "name": "Nina Nieuw", "send_welcome": "true",
                                           "roles": ["admin"]})
    assert r.status_code == 200 and "welkomstmail" in r.text.lower()
    msg = mailer.outbox[-1]
    assert msg["To"] == "nieuw@example.org"
    assert "Bob Boekhouder" in msg.get_content()
    link = _link(msg)

    other = client.__class__(client.app)
    page = other.get(link)
    assert page.status_code == 200 and "nieuw@example.org" in page.text
    r = other.post(link, data={"password": "mijn-eigen-ww", "password2": "anders-ww-123"})
    assert r.status_code == 422
    r = other.post(link, data={"password": "mijn-eigen-ww", "password2": "mijn-eigen-ww"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login?password_set=1"
    db.expire_all()
    user = db.query(User).filter_by(email="nieuw@example.org").one()
    assert verify_password("mijn-eigen-ww", user.password_hash)
    # Werkt maar één keer.
    assert other.get(link).status_code == 410
    r = other.post("/login", data={"email": "nieuw@example.org", "password": "mijn-eigen-ww"}, follow_redirects=False)
    assert r.status_code == 303


def test_create_user_needs_password_or_welcome(db, client, staff):
    login(client, "boekhouder@example.org")
    r = client.post("/portal/users", data={"email": "x@example.org", "name": "X"})
    assert r.status_code == 422
    assert db.query(User).filter_by(email="x@example.org").first() is None
    # Met wachtwoord en zonder welkomstmail gaat het als voorheen.
    r = client.post("/portal/users", data={"email": "x@example.org", "name": "X", "password": "geheim12345"})
    assert r.status_code == 200 and not mailer.outbox


def test_resend_welcome_from_edit_page(db, client, staff):
    login(client, "boekhouder@example.org")
    chair = staff["chair"]
    assert "send-welcome" in client.get(f"/portal/users/{chair.id}").text
    client.post(f"/portal/users/{chair.id}/send-welcome")
    assert mailer.outbox[-1]["To"] == "voorzitter@example.org"
    # Alleen beheerders.
    other = client.__class__(client.app)
    login(other, "secretaris@example.org")
    assert other.post(f"/portal/users/{chair.id}/send-welcome").status_code == 403


def test_forgot_password(db, client, staff):
    r = client.post("/login/forgot", data={"email": "secretaris@example.org"})
    assert r.status_code == 200
    msg = mailer.outbox[-1]
    assert msg["To"] == "secretaris@example.org"
    link = _link(msg)
    # Het oude wachtwoord blijft werken tot er een nieuw is gekozen.
    login(client.__class__(client.app), "secretaris@example.org")
    client.post(link, data={"password": "heel-nieuw-ww", "password2": "heel-nieuw-ww"})
    r = client.post("/login", data={"email": "secretaris@example.org", "password": "heel-nieuw-ww"}, follow_redirects=False)
    assert r.status_code == 303


def test_forgot_password_same_answer_for_unknown_and_inactive(db, client, staff):
    staff["chair"].active = False
    db.commit()
    known = client.post("/login/forgot", data={"email": "secretaris@example.org"}).text
    unknown = client.post("/login/forgot", data={"email": "niemand@example.org"}).text
    inactive = client.post("/login/forgot", data={"email": "voorzitter@example.org"}).text
    assert known == unknown == inactive
    assert [m["To"] for m in mailer.outbox] == ["secretaris@example.org"]


def test_forgot_password_goes_to_main_address(db, client, staff):
    from app.models import UserEmail

    db.add(UserEmail(user_id=staff["secretary"].id, email="sam@prive.example"))
    db.commit()
    client.post("/login/forgot", data={"email": "sam@prive.example"})
    assert mailer.outbox[-1]["To"] == "secretaris@example.org"


def test_forgot_password_is_rate_limited(db, client, staff):
    for _ in range(auth.MAX_RESET_MAILS + 2):
        client.post("/login/forgot", data={"email": "secretaris@example.org"})
    assert len(mailer.outbox) == auth.MAX_RESET_MAILS


def test_link_invalid_after_password_change_or_tampering(db, client, staff):
    client.post("/login/forgot", data={"email": "secretaris@example.org"})
    link = _link(mailer.outbox[-1])
    assert client.get(link + "x").status_code == 410
    staff["secretary"].password_hash = hash_password("iets-anders-123")
    db.commit()
    assert client.get(link).status_code == 410
    assert client.post(link, data={"password": "poging-12345", "password2": "poging-12345"}).status_code == 410


def test_reset_link_expires_but_welcome_link_lasts_longer(db, client, staff, monkeypatch):
    import time

    from app import password_links

    client.post("/login/forgot", data={"email": "secretaris@example.org"})
    reset = _link(mailer.outbox[-1])
    welcome = password_links.make_url(staff["secretary"], password_links.WELCOME).removeprefix("http://testserver")
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 3 * 3600)
    assert client.get(reset).status_code == 410
    assert client.get(welcome).status_code == 200
    monkeypatch.setattr(time, "time", lambda: real() + 8 * 24 * 3600)
    assert client.get(welcome).status_code == 410


def test_welcome_mail_explains_process_and_own_role(db, client, staff):
    login(client, "boekhouder@example.org")
    client.post("/portal/users", data={"email": "nieuw@example.org", "name": "Nina Nieuw", "send_welcome": "true",
                                       "language": "nl", "roles": ["chair", "admin"]})
    body = mailer.outbox[-1].get_content()
    assert "Zo werkt het" in body
    assert "Voorzitter:" in body and "Beheerder:" in body
    assert "Secretaris:" not in body
    assert "http://testserver/help" in body
