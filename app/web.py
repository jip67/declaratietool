"""Gedeelde hulpmiddelen voor de webpagina's."""

import base64
from datetime import timedelta
from pathlib import Path

from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import updates
from .config import get_settings
from .db import get_db, new_session
from .i18n import available_languages, pick_language, translator
from .models import ROLE_FOR_STATUS, Claim, Role, Status, User
from .security import format_iban
from .workflow import local_time, long_date_text, payment_date_bounds, payment_note, payment_scheduled, substitute_note

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.filters["localtime"] = local_time
templates.env.filters["iban"] = format_iban
templates.env.globals["payment_note"] = payment_note
templates.env.globals["payment_scheduled"] = payment_scheduled
templates.env.globals["substitute_note"] = substitute_note
templates.env.globals["payment_date_bounds"] = payment_date_bounds
templates.env.globals["timedelta"] = timedelta
templates.env.filters["longdate"] = long_date_text

# Bijlagen die een browser zelf kan tonen; HEIC/HEIF lukt alleen in Safari.
PREVIEW_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def preview_kind(content_type: str) -> str | None:
    if content_type == "application/pdf":
        return "pdf"
    if content_type in PREVIEW_IMAGE_TYPES:
        return "image"
    return None


templates.env.filters["preview_kind"] = preview_kind


def png_data_url(data: bytes | None) -> str:
    """Een PNG (zoals een bewaarde paraaf) direct in de pagina, zonder aparte url."""
    return "data:image/png;base64," + base64.b64encode(data).decode() if data else ""


templates.env.filters["png_data_url"] = png_data_url


def file_response(path: Path, media_type: str, filename: str) -> FileResponse:
    """Stuur een bijlage zo dat de browser hem op de pagina kan tonen (inline) in plaats van te downloaden."""
    return FileResponse(
        path,
        media_type=media_type,
        filename=filename,
        content_disposition_type="inline",
        # Altijd opnieuw controleren: een vervangen bijlage houdt hetzelfde adres.
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-cache"},
    )


class LoginRequired(Exception):
    pass


def logged_in_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Wie echt is ingelogd, ook tijdens meekijken."""
    user_id = request.session.get("user_id")
    user = db.get(User, user_id) if user_id else None
    if user is None or not user.active:
        raise LoginRequired()
    return user


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """De gebruiker van wie het portaal getoond wordt.

    Kijkt een beheerder mee met iemand anders, dan is dat die ander; user.viewed_by is dan de beheerder.
    Opslaan of afhandelen is tijdens meekijken geblokkeerd (zie block_while_viewing in main.py).
    """
    user = logged_in_user(request, db)
    view_as = request.session.get("view_as")
    if view_as:
        target = db.get(User, view_as)
        if user.has_role(Role.ADMIN) and target is not None and target.active and target.id != user.id:
            target.viewed_by = user
            return target
        request.session.pop("view_as", None)
    return user


def require_staff(user: User = Depends(current_user)) -> User:
    """Bestuursleden en beheerders; gewone gebruikers (rol Gebruiker) niet."""
    if not user.is_staff:
        raise HTTPException(status_code=403)
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if not user.has_role(Role.ADMIN):
        raise HTTPException(status_code=403)
    return user


def request_language(request: Request, preferred: str | None = None) -> str:
    """Kies de taal: expliciete keuze via ?lang=, dan de opgeslagen keuze, dan de standaardtaal.

    De taal van de browser telt bewust niet mee, zodat iedereen standaard
    DEFAULT_LANGUAGE (Nederlands) ziet en zelf kan wisselen.
    """
    chosen = request.query_params.get("lang")
    if chosen in available_languages():
        request.session["lang"] = chosen
        return chosen
    return pick_language(preferred, request.session.get("lang"))


def is_my_task(claim: Claim, user: User) -> bool:
    role = ROLE_FOR_STATUS.get(claim.status_enum)
    return role is not None and claim.acts_as(user, role)


def my_task_count(db: Session, user: User) -> int:
    """Aantal declaraties dat op een actie van deze gebruiker wacht (voor het menu)."""
    claims = db.scalars(select(Claim).where(Claim.status.in_([s.value for s in ROLE_FOR_STATUS])))
    return sum(1 for c in claims if is_my_task(c, user))


def render(request: Request, name: str, lang: str, status_code: int = 200, **context):
    settings = get_settings()
    user = context.get("user")
    if user is not None and user.is_staff and "my_count" not in context:
        db = new_session()
        try:
            context["my_count"] = my_task_count(db, user)
        finally:
            db.close()
    if user is not None and user.has_role(Role.ADMIN) and "update_ready" not in context:
        # Leest alleen status.json van de updater op de server; geen externe aanroep.
        try:
            context["update_ready"] = updates.update_available(updates.status())
        except Exception:
            context["update_ready"] = False
    if "view_as" in request.session:
        context["view_blocked"] = request.session.pop("view_as_blocked", False)
    context.update(
        t=translator(lang),
        lang=lang,
        languages=available_languages(),
        settings=settings,
        Status=Status,
        Role=Role,
        ROLE_FOR_STATUS=ROLE_FOR_STATUS,
    )
    return templates.TemplateResponse(request, name, context, status_code=status_code)
