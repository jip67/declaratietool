"""Portaal voor voorzitter, boekhouder, secretaris en beheerder."""

import secrets
import shutil

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from .. import activity, invoice_reader, mailconfig, mailer, notifications, password_links, stamping, storage, updates, workflow
from ..config import get_settings
from ..db import get_db
from ..i18n import available_languages
from ..models import (
    OPEN_STATUSES, ROLE_FOR_STATUS, Attachment, Claim, Comment, Event, IncomingMail, LoginAttempt, Role, Status, Submitter, User,
)
from ..security import hash_password, is_valid_iban, normalize_iban, parse_amount
from ..web import current_user, file_response, logged_in_user, is_my_task, my_task_count, render, require_admin, require_staff
from .public import validate_details

router = APIRouter(prefix="/portal")


def can_see(claim: Claim, user: User) -> bool:
    """Medewerkers zien alles; een gebruiker alleen zijn eigen declaraties.

    Een testdeclaratie ziet alleen de beheerder die hem maakte."""
    if claim.is_test:
        return claim.test_user_id == user.id
    return user.is_staff or claim.submitter.email == user.email


def visible(query, user: User):
    """Laat testdeclaraties van anderen weg uit een lijst."""
    return query.where(or_(Claim.test_user_id.is_(None), Claim.test_user_id == user.id))


def _claim(db: Session, claim_id: int, user: User) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None or not can_see(claim, user):
        raise HTTPException(status_code=404)
    return claim


@router.get("")
def dashboard(request: Request, view: str = "open", user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = visible(select(Claim).order_by(Claim.created_at.desc()), user)
    if not user.is_staff:
        claims = db.scalars(query.join(Claim.submitter).where(Submitter.email == user.email).limit(500)).all()
        return render(
            request, "portal/dashboard.html", user.language,
            user=user, claims=claims, view="all", my_count=0, is_my_task=is_my_task,
        )
    if user.simple_view and view in ("open", "mine"):
        # Eenvoudige weergave: alleen wat op deze persoon wacht, als grote kaarten.
        open_claims = db.scalars(query.where(Claim.status.in_([s.value for s in ROLE_FOR_STATUS]))).all()
        tasks = [c for c in open_claims if is_my_task(c, user)]
        done = db.scalar(select(Claim).where(Claim.reference == request.query_params.get("done", ""))) \
            if request.query_params.get("done") else None
        return render(
            request, "portal/simple.html", user.language,
            user=user, claims=tasks, my_count=len(tasks), done=done,
        )
    if view == "open":
        query = query.where(Claim.status.in_([s.value for s in OPEN_STATUSES]))
    elif view in {s.value for s in Status}:
        query = query.where(Claim.status == view)
    claims = db.scalars(query.limit(500)).all()
    if view == "mine":
        claims = [c for c in claims if is_my_task(c, user)]
    my_count = my_task_count(db, user)
    return render(
        request, "portal/dashboard.html", user.language,
        user=user, claims=claims, view=view, my_count=my_count, is_my_task=is_my_task,
        comments=comment_summary(db, [c.id for c in claims]),
        backup_warning=user.has_role(Role.ADMIN) and updates.backup_needs_attention(),
        test_count=_test_count(db, user),
    )


def _test_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count(Claim.id)).where(Claim.test_user_id == user.id)) or 0


def comment_summary(db: Session, claim_ids: list[int]) -> dict[int, tuple[int, Comment]]:
    """Per declaratie: aantal interne opmerkingen en de laatste, voor het icoontje in het overzicht."""
    if not claim_ids:
        return {}
    summary: dict[int, tuple[int, Comment]] = {}
    for comment in db.scalars(select(Comment).where(Comment.claim_id.in_(claim_ids)).order_by(Comment.id)):
        count = summary.get(comment.claim_id, (0, comment))[0]
        summary[comment.claim_id] = (count + 1, comment)
    return summary


def _signers(db: Session, user: User) -> list[User]:
    """De voorzitters die je op Nieuwe declaratie kunt kiezen als 'al getekend door'; leeg als dat voor jou niet kan."""
    if not (user.has_role(Role.TREASURER) or user.has_role(Role.ADMIN)):
        return []
    return workflow.chairs(db)


def _parse_id(value: str) -> int | None:
    value = (value or "").strip()
    return int(value) if value.isdigit() else None


@router.get("/claims/new")
def new_claim_page(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return render(request, "portal/new.html", user.language, user=user, form={}, errors={}, signers=_signers(db, user))


@router.post("/claims/new")
async def new_claim(
    request: Request,
    email: str = Form(""),
    name: str = Form(""),
    iban: str = Form(""),
    account_holder: str = Form(""),
    description: str = Form(""),
    invoice_info: str = Form(""),
    amount: str = Form(""),
    signed_by: str = Form(""),
    comment: str = Form(""),
    comment_external: bool = Form(False),
    files: list[UploadFile] = File(default=[]),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if not user.is_staff:
        # Een gebruiker dient altijd voor zichzelf in.
        email, name = user.email, user.name
    form = {"email": email, "name": name, "iban": iban, "account_holder": account_holder,
            "description": description, "invoice_info": invoice_info, "amount": amount, "signed_by": signed_by,
            "comment": comment, "comment_external": comment_external}
    errors = {}
    signers = _signers(db, user)
    signer = None
    if signed_by.strip():
        signer = next((c for c in signers if c.id == _parse_id(signed_by)), None)
        if signer is None:
            errors["signed_by"] = "error.chair_required"
    if "@" not in email:
        errors["email"] = "error.email"
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    uploads = []
    for upload in files:
        if not upload.filename:
            continue
        data = await upload.read()
        ctype = storage.guess_type(upload.filename, upload.content_type)
        if ctype is None or len(data) > max_bytes:
            errors["files"] = "error.file_type"
            continue
        uploads.append((upload.filename, ctype, data))
    if not uploads and "files" not in errors:
        errors["files"] = "error.file_required"
    # Gegevens zijn optioneel; als ze (deels) zijn ingevuld moeten ze kloppen.
    details_given = any(v.strip() for v in (iban, account_holder, description, amount))
    cents = None
    if details_given:
        detail_errors, cents = validate_details(iban, account_holder, description, amount)
        errors.update(detail_errors)
    if errors:
        return render(request, "portal/new.html", user.language, status_code=422, user=user, form=form, errors=errors,
                      signers=signers)

    submitter = workflow.get_or_create_submitter(db, email, name)
    # Zelf ingevulde omschrijving 1 gaat voor; anders stelt de tool hem voor op basis van de factuur.
    claim = workflow.create_claim(db, submitter, uploads, source="portal", created_by=user,
                                  invoice_info=invoice_info if invoice_info.strip() else None)
    if signer is not None:
        # Factuur die de voorzitter al tekende: de paraafstap vervalt zodra de gegevens compleet zijn.
        workflow.mark_signed_on_paper(db, claim, user, signer)
    # Een gebruiker dient voor zichzelf in: zijn opmerking is altijd zichtbaar voor hem (extern).
    # Een bestuurslid kiest zelf; standaard intern.
    workflow.add_comment(db, claim, comment, user=user, external=comment_external, by_submitter=not user.is_staff)
    if details_given:
        workflow.complete_details(
            db, claim, iban=iban, account_holder=account_holder, description=description,
            amount_cents=cents, remember=True, user=user, inform=False,
        )
    db.commit()
    if not details_given:
        workflow.notify_received(claim)
    notifications.new_claim(db, claim, user)
    return RedirectResponse(f"/portal/claims/{claim.id}", status_code=303)


@router.get("/claims/{claim_id}")
def claim_detail(claim_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    claim = _claim(db, claim_id, user)
    return render(
        request, "portal/claim.html", user.language,
        user=user, claim=claim, my_task=is_my_task(claim, user), can_undo=workflow.can_undo(claim, user),
        can_mark_signed=workflow.can_mark_signed(claim, user), can_cancel_signed=workflow.can_cancel_signed(claim, user),
        signers=workflow.chairs(db, claim) if workflow.can_mark_signed(claim, user) else [],
        error=request.query_params.get("error"), link=workflow.claim_link(claim),
        can_edit_invoice_info=can_edit_invoice_info(claim, user),
    )


ACTIONS = {
    "approve": workflow.approve,
    "prepare": workflow.prepare_payment,
    "pay": workflow.mark_paid,
}


@router.post("/claims/{claim_id}/action")
def claim_action(
    claim_id: int,
    action: str = Form(...),
    reason: str = Form(""),
    signature: str = Form(""),
    remember_signature: bool = Form(False),
    payment_date: str = Form(""),
    payment_when: str = Form(""),
    scheduled_date: str = Form(""),
    earlier_date: str = Form(""),
    chair_id: str = Form(""),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if not user.is_staff:
        raise HTTPException(status_code=403)
    claim = _claim(db, claim_id, user)
    stale: list[str] = []
    try:
        if action == "approve":
            # De voorzitter tekent zijn paraaf; zonder paraaf geen goedkeuring.
            # (Mag deze gebruiker niet goedkeuren, dan meldt approve dat, ook zonder paraaf.)
            can_approve = claim.acts_as(user, Role.CHAIR) and claim.status == Status.SUBMITTED.value
            drawn = workflow.parse_signature(signature) if can_approve else None
            workflow.approve(db, claim, user, signature=drawn, remember_signature=remember_signature)
        elif action == "pay":
            # Alleen de datum controleren als deze gebruiker de stap ook mag zetten; anders meldt mark_paid dat.
            when = (
                workflow.choose_payment_date(payment_when, scheduled_date, earlier_date, legacy=payment_date)
                if claim.acts_as(user, Role.SECRETARY)
                else None
            )
            workflow.mark_paid(db, claim, user, payment_date=when)
        elif action == "signed_on_paper":
            chair = db.get(User, cid) if (cid := _parse_id(chair_id)) else None
            workflow.mark_signed_on_paper(db, claim, user, chair)
        elif action == "signed_on_paper_cancel":
            workflow.cancel_signed_on_paper(db, claim, user)
        elif action == "undo":
            stale = workflow.undo(db, claim, user)
        elif action == "reject":
            if not reason.strip():
                raise workflow.WorkflowError("reason_required")
            workflow.reject(db, claim, user, reason)
        elif action in ACTIONS:
            ACTIONS[action](db, claim, user)
        else:
            raise HTTPException(status_code=400)
    except workflow.WorkflowError as exc:
        db.rollback()
        return RedirectResponse(f"/portal/claims/{claim_id}?error={exc}", status_code=303)
    db.commit()
    workflow.remove_files(stale)
    if user.simple_view and action in ACTIONS:
        # Terug naar de takenlijst, met een bevestiging bovenaan.
        return RedirectResponse(f"/portal?done={claim.reference}", status_code=303)
    return RedirectResponse(f"/portal/claims/{claim_id}", status_code=303)


# ---------------------------------------------------------------- opmerkingen


@router.post("/claims/{claim_id}/comments")
def add_comment(
    claim_id: int,
    text: str = Form(""),
    external: bool = Form(False),
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    """Opmerking van een bestuurslid; standaard intern, met 'external' ziet de indiener hem ook."""
    claim = _claim(db, claim_id, user)
    if workflow.add_comment(db, claim, text, user=user, external=external) is None:
        return RedirectResponse(f"/portal/claims/{claim_id}?error=comment_required#comments", status_code=303)
    db.commit()
    return RedirectResponse(f"/portal/claims/{claim_id}#comments", status_code=303)


# ---------------------------------------------------------------- bewerken en wissen (beheerder)


def _claim_form(claim: Claim) -> dict:
    return {
        "name": claim.submitter.name,
        "email": claim.submitter.email,
        "invoice_info": claim.invoice_info,
        "description": claim.description,
        "amount": f"{claim.amount_cents / 100:.2f}".replace(".", ",") if claim.amount_cents is not None else "",
        "iban": claim.iban,
        "account_holder": claim.account_holder,
    }


def _render_claim_edit(request: Request, user: User, claim: Claim, form: dict, errors: dict, status_code: int = 200):
    return render(
        request, "portal/claim_edit.html", user.language, status_code=status_code,
        user=user, claim=claim, form=form, errors=errors,
    )


@router.get("/claims/{claim_id}/edit")
def edit_claim_page(claim_id: int, request: Request, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    claim = _claim(db, claim_id, user)
    return _render_claim_edit(request, user, claim, _claim_form(claim), {})


@router.post("/claims/{claim_id}/edit")
def edit_claim(
    claim_id: int,
    request: Request,
    name: str = Form(""),
    email: str = Form(""),
    resend: str = Form(""),
    invoice_info: str | None = Form(None),
    description: str = Form(""),
    amount: str = Form(""),
    iban: str = Form(""),
    account_holder: str = Form(""),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """De beheerder past de gegevens van een declaratie aan, in elke status. De status verandert niet."""
    claim = _claim(db, claim_id, user)
    form = {"name": name, "email": email, "invoice_info": invoice_info or "", "description": description, "amount": amount,
            "iban": iban, "account_holder": account_holder}
    email = email.strip().lower()
    if claim.status_enum == Status.RECEIVED:
        # Nog niet compleet ingediend: lege velden mogen, ingevulde velden moeten kloppen.
        errors = {}
        if iban.strip() and not is_valid_iban(iban):
            errors["iban"] = "error.iban"
        cents = parse_amount(amount) if amount.strip() else None
        if amount.strip() and cents is None:
            errors["amount"] = "error.amount"
    else:
        errors, cents = validate_details(iban, account_holder, description, amount)
    if email and "@" not in email:
        errors["email"] = "error.email"
    if errors:
        return _render_claim_edit(request, user, claim, form, errors, status_code=422)
    before = _claim_form(claim)
    email_changed = bool(email) and email != claim.submitter.email
    new_iban = normalize_iban(iban) if iban.strip() else ""
    new_holder = account_holder.strip()
    if email_changed:
        old = claim.submitter
        old_name, old_iban, old_holder = old.name, old.iban, old.account_holder
        same_person = workflow.change_submitter(db, claim, email)
        # Een andere persoon (bijvoorbeeld de boekhouder die de factuur doorstuurde): velden die nog zijn
        # naam of bewaarde rekening tonen niet overnemen.
        if not same_person and name.strip() == old_name:
            name = ""
        if not same_person and claim.status_enum == Status.RECEIVED:
            if new_iban and new_iban == old_iban:
                new_iban = claim.iban
            if new_holder and new_holder == old_holder:
                new_holder = claim.account_holder
    if name.strip():
        claim.submitter.name = name.strip()
    if invoice_info is not None:
        claim.invoice_info = invoice_info.strip()[:invoice_reader.MAX_LENGTH]
    claim.description = description.strip()
    claim.amount_cents = cents
    claim.iban = new_iban
    claim.account_holder = new_holder
    changed = [k for k, v in _claim_form(claim).items() if v != before[k]]
    workflow.log_event(db, claim, "edited", user, note=",".join(changed))
    db.commit()
    if email_changed and resend == "yes":
        # De eerdere berichten gingen naar het verkeerde adres: stuur het nieuwe adres de laatste stand.
        if claim.status_enum == Status.RECEIVED:
            workflow.notify_received(claim)
        else:
            workflow.notify_submitter_status(claim, always=True)
    return RedirectResponse(f"/portal/claims/{claim_id}", status_code=303)


def can_edit_invoice_info(claim: Claim, user: User) -> bool:
    """Boekhouder, secretaris en beheerder passen omschrijving 1 aan, in elke status (de indiener via zijn link)."""
    if claim.is_test:
        return user.id == claim.test_user_id
    return any(user.has_role(r) for r in (Role.TREASURER, Role.SECRETARY, Role.ADMIN))


@router.post("/claims/{claim_id}/invoice-info")
def edit_invoice_info(
    claim_id: int,
    invoice_info: str = Form(""),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    claim = _claim(db, claim_id, user)
    if not can_edit_invoice_info(claim, user):
        raise HTTPException(status_code=403)
    value = invoice_info.strip()[:invoice_reader.MAX_LENGTH]
    if value != claim.invoice_info:
        claim.invoice_info = value
        workflow.log_event(db, claim, "edited", user, note="invoice_info")
        db.commit()
    return RedirectResponse(f"/portal/claims/{claim_id}", status_code=303)


@router.post("/claims/{claim_id}/attachments/{attachment_id}/replace")
async def replace_attachment(
    claim_id: int,
    attachment_id: int,
    file: UploadFile | None = File(None),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """De beheerder vervangt een bijlage, bijvoorbeeld door een met de hand getekende factuur."""
    claim = _claim(db, claim_id, user)
    att = db.get(Attachment, attachment_id)
    if att is None or att.claim_id != claim.id:
        raise HTTPException(status_code=404)
    data = await file.read() if file is not None and file.filename else b""
    ctype = storage.guess_type(file.filename, file.content_type) if data else None
    if not data:
        error = "file_required"
    elif ctype is None or len(data) > get_settings().max_upload_mb * 1024 * 1024:
        error = "file_type"
    else:
        error = ""
    if error:
        return RedirectResponse(f"/portal/claims/{claim_id}?error={error}#attachments", status_code=303)
    stale = workflow.replace_attachment(db, claim, att, file.filename, ctype, data, user)
    db.commit()
    workflow.remove_files(stale)
    return RedirectResponse(f"/portal/claims/{claim_id}#attachments", status_code=303)


@router.post("/claims/{claim_id}/delete")
def delete_claim(
    claim_id: int,
    confirm: str = Form(""),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Wis een declaratie definitief, inclusief bijlagen, geschiedenis en interne opmerkingen."""
    claim = _claim(db, claim_id, user)
    if confirm != "yes":
        return RedirectResponse(f"/portal/claims/{claim_id}?error=delete_confirm#delete", status_code=303)
    _delete_claims(db, [claim])
    return RedirectResponse("/portal?deleted=1", status_code=303)


def _delete_claims(db: Session, claims: list[Claim]) -> None:
    """Wis declaraties met bijlagen, geschiedenis en opmerkingen; bestanden pas na de commit."""
    paths, folders = [], []
    for claim in claims:
        for att in claim.attachments:
            for rel in (att.stored_path, att.stamped_path):
                if rel:
                    try:
                        paths.append(storage.absolute(rel))
                    except ValueError:
                        pass
        folders.append(storage.upload_root() / str(claim.id))
        db.execute(update(IncomingMail).where(IncomingMail.claim_id == claim.id).values(claim_id=None))
        db.delete(claim)
    db.commit()
    # Bestanden pas weghalen als de database-wijziging gelukt is.
    for path in paths:
        path.unlink(missing_ok=True)
    for folder in folders:
        shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------- testdeclaraties


@router.post("/test-claims")
async def new_test_claim(
    files: list[UploadFile] = File(default=[]),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Testdeclaratie: de beheerder speelt alle rollen; niemand anders merkt er iets van."""
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    uploads = []
    for upload in files:
        if not upload.filename:
            continue
        data = await upload.read()
        ctype = storage.guess_type(upload.filename, upload.content_type)
        if ctype is None or len(data) > max_bytes:
            return RedirectResponse("/portal/claims/new?error=file_type#test", status_code=303)
        uploads.append((upload.filename, ctype, data))
    claim = workflow.create_test_claim(db, user, uploads)
    db.commit()
    # Net als een echte indiener krijgt de beheerder de bevestiging met de link om de gegevens in te vullen.
    workflow.notify_received(claim)
    return RedirectResponse(f"/portal/claims/{claim.id}", status_code=303)


@router.post("/test-claims/delete")
def delete_test_claims(confirm: str = Form(""), user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Wis al je eigen testdeclaraties in één keer."""
    if confirm != "yes":
        return RedirectResponse("/portal?error=delete_confirm", status_code=303)
    claims = db.scalars(select(Claim).where(Claim.test_user_id == user.id)).all()
    _delete_claims(db, list(claims))
    return RedirectResponse(f"/portal?tests_deleted={len(claims)}", status_code=303)


@router.get("/files/{attachment_id}")
def portal_file(attachment_id: int, stamped: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db)):
    att = db.get(Attachment, attachment_id)
    if att is None or not can_see(att.claim, user):
        raise HTTPException(status_code=404)
    if stamped and att.stamped_path:
        name = att.original_filename.rsplit(".", 1)[0] + "-paraaf.pdf"
        return file_response(storage.absolute(att.stamped_path), "application/pdf", name)
    return file_response(storage.absolute(att.stored_path), att.content_type, att.original_filename)


@router.get("/files/{attachment_id}/paraaf.png")
def portal_file_preview(attachment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """De eerste pagina met paraaf als afbeelding: op een telefoon in één oogopslag te zien.

    Voor goedkeuringen van voor deze functie wordt het voorbeeld bij de eerste keer gemaakt."""
    att = db.get(Attachment, attachment_id)
    if att is None or not att.stamped_path or not can_see(att.claim, user):
        raise HTTPException(status_code=404)
    try:
        path = stamping.render_preview(storage.absolute(att.stamped_path))
    except Exception:
        raise HTTPException(status_code=404)
    name = att.original_filename.rsplit(".", 1)[0] + "-paraaf.png"
    return file_response(path, "image/png", name)


# ---------------------------------------------------------------- gebruikersbeheer


DELETED_DOMAIN = "@invalid"


def list_users(db: Session) -> list[User]:
    """Alle gebruikers, zonder de verwijderde (geanonimiseerde) accounts."""
    return db.scalars(select(User).where(User.email.not_like(f"%{DELETED_DOMAIN}")).order_by(User.name)).all()


@router.get("/users")
def users_page(request: Request, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    users = list_users(db)
    error = request.query_params.get("error")
    sent = next((u for u in users if str(u.id) == request.query_params.get("sent")), None)
    return render(
        request, "portal/users.html", user.language,
        user=user, users=users, error=f"error.{error}" if error else None, sent=sent,
    )


@router.post("/users")
def create_user(
    request: Request,
    background: BackgroundTasks,
    email: str = Form(...),
    name: str = Form(...),
    password: str = Form(""),
    send_welcome: bool = Form(False),
    language: str = Form("nl"),
    roles: list[str] = Form(default=[]),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email = email.strip().lower()
    error = None
    if "@" not in email:
        error = "error.email"
    elif password and len(password) < 10:
        error = "error.password_short"
    elif not password and not send_welcome:
        error = "error.password_or_welcome"
    elif workflow.user_by_email(db, email) is not None:
        error = "error.user_exists"
    if error:
        users = list_users(db)
        return render(request, "portal/users.html", user.language, status_code=422, user=user, users=users, error=error)
    new_user = User(
        email=email,
        name=name.strip(),
        # Zonder wachtwoord een willekeurig wachtwoord dat niemand kent; de gebruiker kiest zelf een via de welkomstmail.
        password_hash=hash_password(password or secrets.token_urlsafe(32)),
        roles=",".join(r for r in roles if r in {x.value for x in Role}),
        language=language if language in available_languages() else "nl",
    )
    db.add(new_user)
    db.commit()
    if send_welcome:
        background.add_task(mailer.send, password_links.welcome_mail(new_user, invited_by=user))
        return RedirectResponse(f"/portal/users?sent={new_user.id}", status_code=303)
    return RedirectResponse("/portal/users", status_code=303)


@router.post("/users/{user_id}/send-welcome")
def send_welcome_mail(user_id: int, background: BackgroundTasks, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Opnieuw een welkomstmail met een link om zelf een (nieuw) wachtwoord te kiezen."""
    target = _target(db, user_id)
    if not target.active or target.email.endswith(DELETED_DOMAIN):
        raise HTTPException(status_code=400)
    background.add_task(mailer.send, password_links.welcome_mail(target, invited_by=user))
    return RedirectResponse(f"/portal/users?sent={target.id}", status_code=303)


def _target(db: Session, user_id: int) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404)
    return target


def _render_edit(request: Request, db: Session, user: User, target: User, error: str | None = None, status_code: int = 200):
    return render(
        request, "portal/user_edit.html", user.language, status_code=status_code,
        user=user, target=target, error=error, has_history=has_history(db, target),
    )


def has_history(db: Session, target: User) -> bool:
    """Komt deze gebruiker voor in een declaratie of het logboek? Dan niet echt verwijderen."""
    fields = (Claim.created_by_id, Claim.approved_by_id, Claim.prepared_by_id, Claim.paid_by_id, Claim.rejected_by_id,
              Claim.signed_on_paper_by_id, Claim.substitute_signer_id)
    if db.scalar(select(Claim.id).where(or_(*(f == target.id for f in fields))).limit(1)):
        return True
    if db.scalar(select(Comment.id).where(Comment.user_id == target.id).limit(1)):
        return True
    return db.scalar(select(Event.id).where(Event.user_id == target.id).limit(1)) is not None


@router.get("/users/{user_id}")
def edit_user_page(user_id: int, request: Request, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _render_edit(request, db, user, _target(db, user_id))


@router.post("/users/{user_id}")
def update_user(
    user_id: int,
    request: Request,
    name: str = Form(""),
    email: str = Form(""),
    language: str = Form(""),
    roles: list[str] = Form(default=[]),
    active: bool = Form(False),
    simple_view: bool = Form(False),
    approve_by_link: bool = Form(False),
    signs_for_chair: bool = Form(False),
    extra_emails: str | None = Form(None),
    password: str = Form(""),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = _target(db, user_id)
    email = email.strip().lower()
    error = None
    if email and "@" not in email:
        error = "error.email"
    elif email and email != target.email and (workflow.user_by_email(db, email) or target).id != target.id:
        error = "error.user_exists"
    elif password and len(password) < 10:
        error = "error.password_short"
    extra = workflow.parse_addresses(extra_emails) if extra_emails is not None else None
    if not error and extra is not None:
        error = workflow.check_extra_emails(db, target, extra)
    if error:
        return _render_edit(request, db, user, target, error=error, status_code=422)

    new_roles = [r for r in roles if r in {x.value for x in Role}]
    # Voorkom dat je jezelf buitensluit; zo blijft er ook altijd een beheerder over.
    if target.id == user.id:
        active = True
        if Role.ADMIN.value not in new_roles:
            new_roles.append(Role.ADMIN.value)
    target.roles = ",".join(new_roles)
    target.active = active
    target.simple_view = simple_view
    target.approve_by_link = approve_by_link
    target.signs_for_chair = signs_for_chair
    if name.strip():
        target.name = name.strip()
    if language in available_languages():
        target.language = language
    if email and email != target.email:
        # Een gebruiker ziet zijn declaraties via het e-mailadres van de indiener; verhuis dat mee.
        submitter = db.scalar(select(Submitter).where(Submitter.email == target.email))
        if submitter and not db.scalar(select(Submitter).where(Submitter.email == email)):
            submitter.email = email
        target.email = email
    if extra is not None:
        workflow.set_extra_emails(db, target, extra)
    if password:
        target.password_hash = hash_password(password)
    db.flush()
    # Mag deze gebruiker niet meer vervangen, dan zet iemand anders de paraaf bij openstaande declaraties.
    workflow.reassign_substitute_claims(db, target)
    db.commit()
    return RedirectResponse("/portal/users", status_code=303)


@router.post("/users/{user_id}/delete")
def delete_user(user_id: int, request: Request, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    target = _target(db, user_id)
    if target.id == user.id:
        return _render_edit(request, db, user, target, error="error.delete_self", status_code=422)
    # Testdeclaraties ziet niemand anders; ze gaan mee met de gebruiker.
    tests = db.scalars(select(Claim).where(Claim.test_user_id == target.id)).all()
    if tests:
        _delete_claims(db, list(tests))
    target.signs_for_chair = False
    db.flush()
    workflow.reassign_substitute_claims(db, target)
    if has_history(db, target):
        # Bewaar het logboek: maak het account onbruikbaar en anoniem in plaats van het te wissen.
        target.name = f"Verwijderde gebruiker {target.id}"
        target.email = f"verwijderd-{target.id}{DELETED_DOMAIN}"
        target.extra_emails.clear()
        target.password_hash = hash_password(secrets.token_urlsafe(32))
        target.roles = ""
        target.active = False
        target.approve_by_link = False
        target.signs_for_chair = False
        target.signature = None
    else:
        db.delete(target)
    db.commit()
    return RedirectResponse("/portal/users", status_code=303)


@router.post("/users/{user_id}/reset-2fa")
def reset_user_2fa(user_id: int, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Voor wie de telefoon en de herstelcodes kwijt is: daarna logt diegene weer in met alleen het wachtwoord."""
    target = _target(db, user_id)
    target.clear_2fa()
    db.commit()
    return RedirectResponse(f"/portal/users/{target.id}", status_code=303)


# ---------------------------------------------------------------- meekijken (alleen-lezen)


@router.post("/users/{user_id}/view-as")
def start_view_as(user_id: int, request: Request, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """De beheerder ziet het portaal zoals deze gebruiker het ziet, zonder iets te kunnen wijzigen."""
    target = _target(db, user_id)
    if target.id == user.id or not target.active:
        raise HTTPException(status_code=400)
    request.session["view_as"] = target.id
    activity.record_view_as(db, user, target, request.client.host if request.client else "")
    return RedirectResponse("/portal", status_code=303)


@router.post("/view-as/stop")
def stop_view_as(request: Request, user: User = Depends(logged_in_user)):
    target = request.session.pop("view_as", None)
    request.session.pop("view_as_blocked", None)
    return RedirectResponse(f"/portal/users/{target}" if target else "/portal", status_code=303)


# ---------------------------------------------------------------- bijwerken


UPDATE_ERRORS = {"update.not_configured", "update.busy"}


@router.get("/update")
def update_page(request: Request, user: User = Depends(require_admin)):
    current = updates.status()
    return render(
        request, "portal/update.html", user.language,
        user=user, available=updates.available(), status=current, pending=updates.pending(),
        busy=updates.is_busy(current), update_available=updates.update_available(current),
        running_version=updates.running_version(), log=updates.log_tail(), backup=updates.backup_status(),
        error=request.query_params.get("error") if request.query_params.get("error") in UPDATE_ERRORS else None,
    )


@router.post("/update")
def request_update(action: str = Form(...), user: User = Depends(require_admin)):
    if action not in updates.ACTIONS:
        raise HTTPException(status_code=400)
    if not updates.available():
        return RedirectResponse("/portal/update?error=update.not_configured", status_code=303)
    if updates.is_busy():
        return RedirectResponse("/portal/update?error=update.busy", status_code=303)
    updates.request(action, user.email)
    return RedirectResponse("/portal/update", status_code=303)


# ---------------------------------------------------------------- mailinstellingen


MAIL_ACTIONS = {"save", "test_smtp", "test_imap", "reset"}


def _mail_form(form: dict) -> tuple[mailconfig.MailConfig, dict[str, str]]:
    """Formulier -> MailConfig, plus fouten per veld."""
    config = mailconfig.MailConfig()
    errors = {}
    for name in mailconfig.TEXT_FIELDS + mailconfig.SECRET_FIELDS:
        value = str(form.get(name, ""))
        setattr(config, name, value if name in mailconfig.SECRET_FIELDS else value.strip())
    for name in mailconfig.INT_FIELDS:
        try:
            value = int(str(form.get(name, "")).strip())
            if not 1 <= value <= 65535:
                raise ValueError
            setattr(config, name, value)
        except ValueError:
            errors[name] = "error.port"
    for name in mailconfig.BOOL_FIELDS:
        setattr(config, name, name in form)
    config.imap_folder = config.imap_folder or "INBOX"
    if config.mail_from and "@" not in config.mail_from:
        errors["mail_from"] = "error.email"
    return config, errors


def _render_mail(request: Request, db: Session, user: User, form: mailconfig.MailConfig | None = None,
                 errors: dict | None = None, message: tuple[str, str, str] | None = None, status_code: int = 200):
    current = mailconfig.load(db)
    return render(
        request, "portal/mail.html", user.language, status_code=status_code,
        user=user, form=form or current, current=current, errors=errors or {}, message=message,
    )


@router.get("/mail")
def mail_page(request: Request, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    saved = request.query_params.get("saved")
    message = ("success", "mail.saved", "") if saved == "1" else ("success", "mail.reset_done", "") if saved == "reset" else None
    return _render_mail(request, db, user, message=message)


@router.post("/mail")
async def mail_save(request: Request, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    form = await request.form()
    action = form.get("action", "save")
    if action not in MAIL_ACTIONS:
        raise HTTPException(status_code=400)
    if action == "reset":
        mailconfig.reset(db)
        db.commit()
        return RedirectResponse("/portal/mail?saved=reset", status_code=303)

    config, errors = _mail_form(form)
    if errors:
        return _render_mail(request, db, user, form=config, errors=errors, status_code=422)
    if action == "save":
        mailconfig.save(db, config, keep_passwords="clear_passwords" not in form)
        db.commit()
        return RedirectResponse("/portal/mail?saved=1", status_code=303)

    # Testen met wat in het formulier staat; een leeg wachtwoordveld betekent "het opgeslagen wachtwoord".
    current = mailconfig.load(db)
    for name in mailconfig.SECRET_FIELDS:
        if not getattr(config, name):
            setattr(config, name, getattr(current, name))
    kind = "smtp" if action == "test_smtp" else "imap"
    ok, detail = mailconfig.check_smtp(config) if kind == "smtp" else mailconfig.check_imap(config)
    if ok:
        message = ("success", f"mail.test_{kind}_ok", detail)
    elif detail == "no_host":
        message = ("error", f"mail.test_{kind}_no_host", "")
    else:
        message = ("error", f"mail.test_{kind}_failed", detail)
    # Ingevulde wachtwoorden niet terug in de pagina zetten.
    for name in mailconfig.SECRET_FIELDS:
        setattr(config, name, "")
    return _render_mail(request, db, user, form=config, message=message)


# ---------------------------------------------------------------- meldingen (persoonlijke instelling)


@router.get("/notifications")
def notifications_page(request: Request, user: User = Depends(require_staff)):
    return render(
        request, "portal/notifications.html", user.language,
        user=user, choices=notifications.load(user), staff_kinds=notifications.STAFF_KINDS,
        admin_kinds=notifications.ADMIN_KINDS if user.has_role(Role.ADMIN) else (),
        max_days=notifications.MAX_OVERDUE_DAYS, saved=request.query_params.get("saved") == "1",
    )


@router.post("/notifications")
async def notifications_save(request: Request, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    form = await request.form()
    try:
        days = int(str(form.get("overdue_days", "")).strip())
    except ValueError:
        days = None
    notifications.save(user, {kind: kind in form for kind in notifications.KINDS}, days)
    db.commit()
    return RedirectResponse("/portal/notifications?saved=1", status_code=303)


# ---------------------------------------------------------------- logboek

LOG_TABS = ("logins", "failed", "mails")
LOG_PAGE_SIZE = 50


@router.get("/log")
def log_page(
    request: Request,
    tab: str = "logins",
    q: str = "",
    page: int = 1,
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    if tab not in LOG_TABS:
        tab = "logins"
    q = q.strip()
    page = max(page, 1)
    if tab == "mails":
        query = select(IncomingMail)
        if q:
            like = f"%{q}%"
            query = query.where(or_(
                IncomingMail.sender.ilike(like), IncomingMail.subject.ilike(like), IncomingMail.result.ilike(like),
            ))
        order = IncomingMail.at.desc()
    else:
        query = select(LoginAttempt).where(LoginAttempt.success.is_(tab == "logins"))
        if q:
            like = f"%{q}%"
            query = query.where(or_(LoginAttempt.email.ilike(like), LoginAttempt.ip.ilike(like)))
        order = LoginAttempt.at.desc()
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(order).offset((page - 1) * LOG_PAGE_SIZE).limit(LOG_PAGE_SIZE)).all()
    return render(
        request, "portal/log.html", user.language,
        user=user, tab=tab, tabs=LOG_TABS, q=q, page=page, rows=rows, total=total,
        pages=max(1, -(-total // LOG_PAGE_SIZE)), retention_days=get_settings().log_retention_days,
    )
