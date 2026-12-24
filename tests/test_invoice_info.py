"""Omschrijving 1: leverancier en factuurnummer, voorgesteld op basis van de factuur."""

import io

from sqlalchemy import select

from app import invoice_reader, mailer, workflow
from app.models import Claim, Event, Status

from .conftest import login

IBAN = "NL91ABNA0417164300"


def invoice_pdf(lines) -> bytes:
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for i, line in enumerate(lines):
        c.drawString(72, 780 - i * 16, line)
    c.save()
    return buf.getvalue()


INVOICE = invoice_pdf([
    "Bouwmarkt Jansen B.V.", "Industrieweg 12", "3542 AB Utrecht", "KvK 12345678", "",
    "Aan: Mijn vereniging", "FACTUUR", "Factuurnummer: F2024-0193", "Factuurdatum: 12-03-2024",
    "Totaal EUR 45,50",
])


# ---------------------------------------------------------------- uitlezen


def test_invoice_number_variants():
    find = invoice_reader.find_invoice_number
    assert find("Factuurnummer: F2024-0193\nFactuurdatum: 12-03-2024") == "F2024-0193"
    assert find("Factuur nr. 88123") == "88123"
    assert find("Invoice No: INV-0042") == "INV-0042"
    assert find("Bonnummer 4711") == "4711"
    # Kop en waarde in een tabel onder elkaar.
    assert find("Factuurnummer    Factuurdatum\n2024117    01-02-2024") == "2024117"
    assert find("Factuurdatum    Factuurnummer\n01-02-2024    2024117") == "2024117"
    assert find("FACTUUR 2024-001") == "2024-001"
    # Een datum is geen factuurnummer.
    assert find("Factuurdatum 12-03-2024") == ""
    assert find("Bedankt voor uw aankoop") == ""


def test_supplier_variants():
    find = invoice_reader.find_supplier
    assert find("Bouwmarkt Jansen B.V.\nIndustrieweg 12", ["mijn vereniging"]) == "Bouwmarkt Jansen B.V."
    assert find("ALBERT HEIJN\nWinkel 1234\nBonnummer 88123") == "Albert Heijn"
    # De eigen vereniging (de ontvanger) is niet de leverancier.
    assert find("Vereniging Zambesidreef\nDe Drukkerij\nFactuur 12", ["Zambesidreef"]) == "De Drukkerij"
    assert find("Leverancier: Fietsenmaker Piet\nFactuur 12") == "Fietsenmaker Piet"
    assert find("12-03-2024\n€ 12,50\ninfo@drukwerkdeal.nl") == "Drukwerkdeal"


def test_read_invoice_from_pdf():
    info = invoice_reader.read_invoice("application/pdf", INVOICE, ["Mijn vereniging"])
    assert (info.supplier, info.number) == ("Bouwmarkt Jansen B.V.", "F2024-0193")
    assert invoice_reader.format_suggestion(info, "nl") == "Bouwmarkt Jansen B.V., factuur F2024-0193"
    assert invoice_reader.format_suggestion(invoice_reader.InvoiceInfo(number="12"), "en") == "Invoice 12"


def test_unreadable_attachment_gives_no_suggestion(monkeypatch):
    monkeypatch.setattr(invoice_reader, "ocr_available", lambda: False)
    assert invoice_reader.suggest([("x.jpg", "image/jpeg", b"geen afbeelding")], "nl") == ""
    assert invoice_reader.suggest([("x.pdf", "application/pdf", b"%PDF-kapot")], "nl") == ""


# ---------------------------------------------------------------- in de tool


def test_suggestion_filled_when_claim_is_created(db):
    submitter = workflow.get_or_create_submitter(db, "ina@example.org", "Ina")
    claim = workflow.create_claim(db, submitter, [("factuur.pdf", "application/pdf", INVOICE)])
    assert claim.invoice_info == "Bouwmarkt Jansen B.V., factuur F2024-0193"


def test_own_text_wins_in_portal(db, client, staff):
    login(client, "boekhouder@example.org")
    client.post(
        "/portal/claims/new",
        data={"email": "ina@example.org", "invoice_info": "Gamma, bon 1"},
        files=[("files", ("factuur.pdf", INVOICE, "application/pdf"))],
    )
    assert db.scalar(select(Claim)).invoice_info == "Gamma, bon 1"


def test_submitter_changes_suggestion_via_link(db, client, staff):
    submitter = workflow.get_or_create_submitter(db, "ina@example.org", "Ina")
    claim = workflow.create_claim(db, submitter, [("factuur.pdf", "application/pdf", INVOICE)])
    db.commit()
    page = client.get(f"/c/{claim.token}")
    assert "Bouwmarkt Jansen B.V., factuur F2024-0193" in page.text and "Omschrijving 1" in page.text
    client.post(f"/c/{claim.token}", data={
        "invoice_info": "Bouwmarkt Jansen, factuur F2024-0194", "description": "Verf voor het clubhuis",
        "amount": "45,50", "iban": IBAN, "account_holder": "I. Indiener",
    })
    db.expire_all()
    claim = db.get(Claim, claim.id)
    assert claim.invoice_info == "Bouwmarkt Jansen, factuur F2024-0194"
    assert claim.description == "Verf voor het clubhuis"
    assert claim.status_enum == Status.SUBMITTED
    # De voorzitter ziet beide omschrijvingen in de mail.
    body = mailer.outbox[-1].get_body().get_content()
    assert "Omschrijving 1: Bouwmarkt Jansen, factuur F2024-0194" in body
    assert "Omschrijving 2: Verf voor het clubhuis" in body


def _claim(db):
    submitter = workflow.get_or_create_submitter(db, "ina@example.org", "Ina")
    claim = workflow.create_claim(db, submitter, [("factuur.pdf", "application/pdf", INVOICE)])
    db.commit()
    return claim


def test_treasurer_and_secretary_can_edit(db, client, staff):
    claim = _claim(db)
    for email, text in (("boekhouder@example.org", "Jansen, F1"), ("secretaris@example.org", "Jansen, F2")):
        client.cookies.clear()
        login(client, email)
        page = client.get(f"/portal/claims/{claim.id}")
        assert 'action="/portal/claims/%d/invoice-info"' % claim.id in page.text
        r = client.post(f"/portal/claims/{claim.id}/invoice-info", data={"invoice_info": text}, follow_redirects=False)
        assert r.status_code == 303
        db.expire_all()
        assert db.get(Claim, claim.id).invoice_info == text
    notes = db.scalars(select(Event.note).where(Event.action == "edited")).all()
    assert notes == ["invoice_info", "invoice_info"]


def test_chair_cannot_edit(db, client, staff):
    claim = _claim(db)
    login(client, "voorzitter@example.org")
    assert "/invoice-info" not in client.get(f"/portal/claims/{claim.id}").text
    r = client.post(f"/portal/claims/{claim.id}/invoice-info", data={"invoice_info": "x"}, follow_redirects=False)
    assert r.status_code == 403
