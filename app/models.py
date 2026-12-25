"""Datamodel van de declaratietool."""

import enum
import secrets
from datetime import UTC, date, datetime

from sqlalchemy import ForeignKey, Integer, LargeBinary, String, Text, Date, DateTime, Boolean, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_token() -> str:
    return secrets.token_urlsafe(24)


class Role(str, enum.Enum):
    CHAIR = "chair"  # voorzitter: keurt goed en parafeert
    TREASURER = "treasurer"  # boekhouder/penningmeester: zet betaling klaar
    SECRETARY = "secretary"  # secretaris: voert de betaling uit bij de bank
    ADMIN = "admin"  # beheert gebruikers
    MEMBER = "member"  # gebruiker: dient eigen declaraties in en ziet alleen die


# Rollen die alle declaraties zien en mogen afhandelen.
STAFF_ROLES = (Role.CHAIR, Role.TREASURER, Role.SECRETARY, Role.ADMIN)


class Status(str, enum.Enum):
    RECEIVED = "received"  # bon ontvangen, wacht op gegevens van indiener
    SUBMITTED = "submitted"  # compleet, wacht op goedkeuring voorzitter
    APPROVED = "approved"  # goedgekeurd, wacht op klaarzetten betaling
    PAYMENT_PREPARED = "payment_prepared"  # klaargezet, wacht op uitvoering door secretaris
    PAID = "paid"  # betaald
    REJECTED = "rejected"  # afgewezen


# Welke rol aan zet is in welke status (None = de indiener of niemand).
ROLE_FOR_STATUS: dict[Status, Role] = {
    Status.SUBMITTED: Role.CHAIR,
    Status.APPROVED: Role.TREASURER,
    Status.PAYMENT_PREPARED: Role.SECRETARY,
}

OPEN_STATUSES = (Status.RECEIVED, Status.SUBMITTED, Status.APPROVED, Status.PAYMENT_PREPARED)


class User(Base):
    """Een medewerker die kan inloggen op het portaal."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str] = mapped_column(String(255))
    roles: Mapped[str] = mapped_column(String(255), default="")  # komma-gescheiden
    language: Mapped[str] = mapped_column(String(8), default="nl")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Tweestapsverificatie: via authenticator-app (totp_secret) of een code per e-mail (email_2fa).
    totp_secret: Mapped[str] = mapped_column(String(64), default="", server_default="")
    totp_last_step: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    email_2fa: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    email_code_hash: Mapped[str] = mapped_column(String(64), default="", server_default="")
    email_code_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recovery_codes: Mapped[str] = mapped_column(Text, default="", server_default="")  # sha256-hashes, komma-gescheiden
    # Eenvoudige weergave: alleen eigen taken, grote knoppen, geen instellingen.
    simple_view: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Meldingen per e-mail die deze gebruiker wil krijgen (komma-gescheiden soorten, zie notifications.py).
    notify: Mapped[str] = mapped_column(String(255), default="", server_default="")
    # Na hoeveel dagen een openstaande taak een melding oplevert (soort 'overdue').
    notify_overdue_days: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    # Voorzitter mag goedkeuren via een link in de mail, zonder inloggen (zie approval_links.py).
    approve_by_link: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Bewaarde getekende paraaf (PNG) van de voorzitter, als die ervoor kiest hem te onthouden.
    signature: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    # Mag de paraaf zetten als de voorzitter zelf een declaratie indient (zie workflow.assign_substitute).
    signs_for_chair: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Extra e-mailadressen van deze gebruiker: om in te loggen en om vanaf te declareren (zie UserEmail).
    extra_emails: Mapped[list["UserEmail"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin", order_by="UserEmail.email"
    )

    # Niet opgeslagen: de beheerder die op dit moment met deze gebruiker meekijkt (alleen-lezen).
    viewed_by = None

    @property
    def twofa_method(self) -> str:
        """'app', 'email' of '' (uit)."""
        if self.totp_secret:
            return "app"
        return "email" if self.email_2fa else ""

    @property
    def has_2fa(self) -> bool:
        return bool(self.twofa_method)

    def clear_2fa(self) -> None:
        self.totp_secret = ""
        self.totp_last_step = 0
        self.email_2fa = False
        self.email_code_hash = ""
        self.email_code_sent_at = None
        self.recovery_codes = ""

    @property
    def extra_addresses(self) -> list[str]:
        return [e.email for e in self.extra_emails]

    @property
    def role_list(self) -> list[Role]:
        return [Role(r) for r in self.roles.split(",") if r]

    def has_role(self, role: Role) -> bool:
        return role in self.role_list

    @property
    def is_staff(self) -> bool:
        return any(self.has_role(r) for r in STAFF_ROLES)


class UserEmail(Base):
    """Een extra e-mailadres van een gebruiker.

    Wie vanaf zo'n adres een bon mailt of ermee inlogt, wordt herkend als die gebruiker. De declaratie komt
    dan op naam van het hoofdadres, zodat de gebruiker al zijn declaraties op één plek ziet. Mail van de
    tool gaat altijd naar het hoofdadres."""

    __tablename__ = "user_emails"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    user: Mapped[User] = relationship(back_populates="extra_emails")


class Submitter(Base):
    """Iemand die declaraties indient. Rekeninggegevens worden onthouden."""

    __tablename__ = "submitters"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    iban: Mapped[str] = mapped_column(String(64), default="")
    account_holder: Mapped[str] = mapped_column(String(255), default="")
    language: Mapped[str] = mapped_column(String(8), default="nl")
    # Ook een mail bij de tussenstappen (ingediend, goedgekeurd, betaling klaargezet)?
    # Ontvangen, betaald en afgewezen krijgt iedereen altijd.
    status_updates: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    claims: Mapped[list["Claim"]] = relationship(back_populates="submitter")


class Claim(Base):
    """Een declaratie."""

    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(32), unique=True, index=True, default="")
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True, default=new_token)
    submitter_id: Mapped[int] = mapped_column(ForeignKey("submitters.id"))
    status: Mapped[str] = mapped_column(String(32), default=Status.RECEIVED.value, index=True)
    source: Mapped[str] = mapped_column(String(16), default="email")  # email | portal

    # Omschrijving 1: leverancier en factuurnummer, voorgesteld op basis van de factuur (aan te passen).
    invoice_info: Mapped[str] = mapped_column(String(500), default="", server_default="")
    # Omschrijving 2: de omschrijving van de indiener.
    description: Mapped[str] = mapped_column(Text, default="")
    amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    iban: Mapped[str] = mapped_column(String(64), default="")
    account_holder: Mapped[str] = mapped_column(String(255), default="")

    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    prepared_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    paid_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    rejected_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    rejection_reason: Mapped[str] = mapped_column(Text, default="")
    # De paraaf (PNG) die de voorzitter bij het goedkeuren tekende; nodig om een vervangen bon opnieuw te paraferen.
    approval_signature: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    # Testdeclaratie: deze beheerder speelt alle rollen en is de enige die hem ziet of er mail over krijgt.
    test_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    # De voorzitter die de bon al op papier (of in het bestand) tekende; dan slaat de tool de paraafstap over.
    signed_on_paper_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    # Diende de voorzitter de declaratie zelf in, dan zet deze vervanger de paraaf in plaats van de voorzitter.
    substitute_signer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    prepared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # De datum waarop de secretaris de betaling bij de bank deed of inplande (kan in de toekomst liggen).
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    submitter: Mapped[Submitter] = relationship(back_populates="claims")
    attachments: Mapped[list["Attachment"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan", order_by="Attachment.id"
    )
    events: Mapped[list["Event"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan", order_by="Event.id"
    )
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan", order_by="Comment.id"
    )
    approved_by: Mapped[User | None] = relationship(foreign_keys=[approved_by_id])
    signed_on_paper_by: Mapped[User | None] = relationship(foreign_keys=[signed_on_paper_by_id])
    substitute_signer: Mapped[User | None] = relationship(foreign_keys=[substitute_signer_id])

    @property
    def status_enum(self) -> Status:
        return Status(self.status)

    @property
    def is_test(self) -> bool:
        return self.test_user_id is not None

    def acts_as(self, user: User, role: Role) -> bool:
        """Mag deze gebruiker bij deze declaratie de stap van deze rol zetten?

        Bij een testdeclaratie is dat alleen de beheerder die hem aanmaakte, voor elke rol."""
        if self.is_test:
            return user.id == self.test_user_id
        if role == Role.CHAIR and self.substitute_signer_id is not None:
            # De voorzitter diende hem zelf in: alleen de vervanger zet de paraaf.
            return user.id == self.substitute_signer_id
        return user.has_role(role)

    def visible_to(self, user: User) -> bool:
        """Een testdeclaratie hoort alleen bij de beheerder die hem aanmaakte."""
        return not self.is_test or user.id == self.test_user_id

    @property
    def is_complete(self) -> bool:
        return bool(self.description and self.iban and self.account_holder and self.amount_cents)

    @property
    def amount_display(self) -> str:
        if self.amount_cents is None:
            return "-"
        euros, cents = divmod(self.amount_cents, 100)
        return f"€ {euros:,}".replace(",", ".") + f",{cents:02d}"


class Attachment(Base):
    """Een bon of factuur (foto of pdf) bij een declaratie."""

    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(512))
    content_type: Mapped[str] = mapped_column(String(128))
    size: Mapped[int] = mapped_column(Integer, default=0)
    stamped_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    claim: Mapped[Claim] = relationship(back_populates="attachments")

    @property
    def version(self) -> str:
        """Verandert als het bestand wordt vervangen; in de url zodat de browser geen oude versie toont."""
        return self.stored_path.rsplit("/", 1)[-1].split(".")[0][:12]


class Event(Base):
    """Logboek: wie deed wat en wanneer."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(64))
    note: Mapped[str] = mapped_column(Text, default="")

    claim: Mapped[Claim] = relationship(back_populates="events")
    user: Mapped[User | None] = relationship()


class Comment(Base):
    """Opmerking bij een declaratie.

    Standaard intern: alleen bestuursleden zien hem. Met ``external`` ziet ook de indiener hem
    (op /c/<token> en, als hij een account heeft, in het portaal). Opmerkingen van de indiener zelf
    (``by_submitter``) zijn altijd extern.
    """

    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    text: Mapped[str] = mapped_column(Text, default="")
    external: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    by_submitter: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    claim: Mapped[Claim] = relationship(back_populates="comments")
    user: Mapped[User | None] = relationship()


class ApprovalLink(Base):
    """Eenmalige link waarmee een voorzitter een declaratie goedkeurt zonder in te loggen."""

    __tablename__ = "approval_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # sha256 van het token
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    used_ip: Mapped[str] = mapped_column(String(64), default="")

    claim: Mapped[Claim] = relationship()
    user: Mapped[User] = relationship()


class KeyValue(Base):
    """Kleine sleutel/waarde-opslag, bijvoorbeeld voor de datum van de laatste herinneringsronde."""

    __tablename__ = "key_values"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


class OverdueNotice(Base):
    """Onthoudt dat een gebruiker al gemeld is dat een taak te lang openstaat.

    Een taak is een declaratie in één status; since is het moment waarop die status begon.
    Verandert de status, dan is het een nieuwe taak en mag er weer één melding komen.
    """

    __tablename__ = "overdue_notices"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoginAttempt(Base):
    """Logboek voor de beheerder: geslaagde en mislukte inlogpogingen."""

    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    email: Mapped[str] = mapped_column(String(255), default="")
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    # Waarom het mislukte: unknown_user | wrong_password | inactive | locked
    reason: Mapped[str] = mapped_column(String(32), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    user_agent: Mapped[str] = mapped_column(String(255), default="")

    user: Mapped[User | None] = relationship()


class IncomingMail(Base):
    """Logboek voor de beheerder: binnengekomen mail en wat ermee gebeurde."""

    __tablename__ = "incoming_mails"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    sender: Mapped[str] = mapped_column(String(255), default="")
    subject: Mapped[str] = mapped_column(String(255), default="")
    attachments: Mapped[int] = mapped_column(Integer, default=0)
    # Uitkomst zoals intake.process_message die teruggeeft, bijv. created:D-2026-001 of rejected:no_attachment
    result: Mapped[str] = mapped_column(String(64), default="")
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("claims.id", ondelete="SET NULL"), nullable=True)

    claim: Mapped[Claim | None] = relationship()
