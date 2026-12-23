"""Links om een wachtwoord in te stellen: in de welkomstmail en bij 'Wachtwoord vergeten?'.

Zo blijft het veilig genoeg, zonder extra tabel in de database:
- de link is ondertekend met SECRET_KEY, dus niemand kan er zelf een maken;
- in de link zit een vingerafdruk van het huidige wachtwoord: zodra het wachtwoord is gewijzigd,
  werkt de link niet meer (dus maar één keer, en een oudere link vervalt ook);
- een welkomstlink is WELCOME_DAYS dagen geldig, een link van 'Wachtwoord vergeten?' RESET_HOURS uur;
- tweestapsverificatie blijft gewoon gelden: na het instellen logt iemand daarna nog normaal in.
"""

import hashlib
from datetime import timedelta

from itsdangerous import BadData, URLSafeTimedSerializer

from . import mailconfig, mailer
from .config import get_settings
from .i18n import translate
from .models import Role, User

WELCOME = "welcome"
RESET = "reset"
WELCOME_DAYS = 7
RESET_HOURS = 2
MAX_AGE = {WELCOME: timedelta(days=WELCOME_DAYS), RESET: timedelta(hours=RESET_HOURS)}


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().secret_key, salt="password-link")


def _fingerprint(user: User) -> str:
    return hashlib.sha256(user.password_hash.encode()).hexdigest()[:16]


def make_url(user: User, kind: str) -> str:
    token = _serializer().dumps({"u": user.id, "p": _fingerprint(user), "k": kind})
    return f"{get_settings().base_url}/login/password/{token}"


def check(db, token: str) -> tuple[User, str] | None:
    """De gebruiker en het soort link, of None als de link ongeldig, verlopen of al gebruikt is."""
    if not token or len(token) > 512:
        return None
    try:
        data = _serializer().loads(token, max_age=int(MAX_AGE[WELCOME].total_seconds()))
        kind = data["k"]
        if kind not in MAX_AGE:
            return None
        _serializer().loads(token, max_age=int(MAX_AGE[kind].total_seconds()))
        user = db.get(User, int(data["u"]))
    except (BadData, KeyError, TypeError, ValueError):
        return None
    if user is None or not user.active or data["p"] != _fingerprint(user):
        return None
    return user, kind


# Volgorde van de rollen in de uitleg: zoals een declaratie door het proces gaat.
GUIDE_ROLES = (Role.CHAIR, Role.TREASURER, Role.SECRETARY, Role.ADMIN, Role.MEMBER)


def guide(user: User, mailbox: str) -> str:
    """Korte uitleg voor de welkomstmail: hoe het proces loopt en wat deze gebruiker zelf doet."""
    settings = get_settings()
    lang = user.language
    parts = [translate("welcome.guide.process", lang)]
    if "@" in mailbox:
        parts.append(translate("welcome.guide.mailbox", lang, mailbox=mailbox))
    roles = [translate(f"welcome.guide.role.{r.value}", lang) for r in GUIDE_ROLES if user.has_role(r)]
    if roles:
        parts.append(translate("welcome.guide.your_role", lang) + "\n" + "\n".join(f"- {r}" for r in roles))
    parts.append(translate("welcome.guide.help", lang, help=f"{settings.base_url}/help"))
    return "\n\n".join(parts)


def welcome_mail(user: User, invited_by: User | None = None) -> mailer.Mail:
    settings = get_settings()
    lang = user.language
    return mailer.Mail(
        to=[user.email],
        subject=translate("welcome.mail.subject", lang, app=settings.app_name),
        body=translate(
            "welcome.mail.body", lang,
            name=user.name, app=settings.app_name, org=settings.organisation_name,
            by=invited_by.name if invited_by else settings.app_name,
            email=user.email, url=make_url(user, WELCOME), days=WELCOME_DAYS,
            login=f"{settings.base_url}/login",
            guide=guide(user, mailconfig.load().imap_user),
        ),
    )


def reset_mail(user: User) -> mailer.Mail:
    settings = get_settings()
    lang = user.language
    return mailer.Mail(
        to=[user.email],
        subject=translate("forgot.mail.subject", lang, app=settings.app_name),
        body=translate(
            "forgot.mail.body", lang,
            name=user.name, app=settings.app_name, url=make_url(user, RESET), hours=RESET_HOURS,
        ),
    )
