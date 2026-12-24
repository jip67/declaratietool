"""Leest de leverancier en het factuurnummer van een bijgevoegde factuur, als voorstel voor omschrijving 1.

Alles gebeurt op de eigen server: tekst uit een digitale pdf via pypdf, en van een foto of gescande pdf
via Tesseract (OCR). Het resultaat is alleen een voorstel; indiener, boekhouder en secretaris kunnen het
aanpassen. Ontbreekt Tesseract, of lukt het uitlezen niet, dan blijft het veld gewoon leeg."""

import io
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass

from PIL import Image, ImageOps

try:  # pdf-pagina naar afbeelding (voor gescande pdf's)
    import pypdfium2 as pdfium
except ImportError:  # pragma: no cover
    pdfium = None

try:  # foto's van iPhones
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:  # pragma: no cover
    pass

log = logging.getLogger(__name__)

OCR_TIMEOUT = 60  # seconden per afbeelding
OCR_MAX_SIDE = 2600  # grotere foto's eerst verkleinen: sneller, en niet minder leesbaar
PDF_MAX_PAGES = 2
MAX_LENGTH = 500


@dataclass
class InvoiceInfo:
    supplier: str = ""
    number: str = ""


# ---------------------------------------------------------------- tekst uit de bijlage


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def _ocr(image: Image.Image) -> str:
    if not ocr_available():
        return ""
    image = ImageOps.exif_transpose(image).convert("L")
    if max(image.size) > OCR_MAX_SIDE:
        image.thumbnail((OCR_MAX_SIDE, OCR_MAX_SIDE))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", _languages(), "--psm", "3"],
            input=buf.getvalue(), capture_output=True, timeout=OCR_TIMEOUT, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        log.warning("Tesseract liep vast of ontbreekt", exc_info=True)
        return ""
    return result.stdout.decode("utf-8", errors="replace")


def _languages() -> str:
    """Nederlands en Engels als die geïnstalleerd zijn; anders wat er is."""
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, timeout=10, check=False)
        installed = set(out.stdout.decode(errors="replace").split())
    except (OSError, subprocess.TimeoutExpired):
        installed = set()
    wanted = [lang for lang in ("nld", "eng") if lang in installed]
    return "+".join(wanted) or "eng"


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        texts = [(page.extract_text() or "") for page in reader.pages[:PDF_MAX_PAGES]]
    except Exception:  # kapotte of versleutelde pdf
        log.info("Tekst uit pdf lezen mislukt", exc_info=True)
        texts = []
    text = "\n".join(texts)
    if len(re.sub(r"\s", "", text)) >= 30 or pdfium is None:
        return text
    # Geen (bruikbare) tekstlaag: waarschijnlijk een scan. Eerste pagina omzetten en OCR'en.
    try:
        pdf = pdfium.PdfDocument(data)
        image = pdf[0].render(scale=300 / 72).to_pil()
    except Exception:
        log.info("Pdf omzetten naar afbeelding mislukt", exc_info=True)
        return text
    return _ocr(image)


def extract_text(content_type: str, data: bytes) -> str:
    if content_type == "application/pdf":
        return _pdf_text(data)
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:
        log.info("Afbeelding openen mislukt", exc_info=True)
        return ""
    return _ocr(image)


# ---------------------------------------------------------------- factuurnummer

_NUMBER_LABEL = re.compile(
    r"(?:factuur|nota|rekening|bon|kassabon|ticket|invoice|receipt|rechnungs?|facture)"
    r"\s*[-.]?\s*(?:nummer|number|nr|no|num|#|n°|nº)\.?",
    re.IGNORECASE,
)
_NUMBER_TOKEN = re.compile(r"[A-Z0-9][A-Z0-9\-/.]*", re.IGNORECASE)
_DATE = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}$")
_PLAIN_LABEL = re.compile(r"^\s*(?:factuur|invoice|nota|rechnung|facture)\b[\s:#]*", re.IGNORECASE)


def _number_from(text: str) -> str:
    """Het eerste woord met een cijfer erin, als het geen datum of bedrag is."""
    for token in _NUMBER_TOKEN.findall(text):
        token = token.strip(".-/")
        if len(token) < 2 or not any(c.isdigit() for c in token):
            continue
        if _DATE.match(token) or re.fullmatch(r"\d+[.,]\d{2}", token):
            continue
        return token[:40]
    return ""


def find_invoice_number(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    for i, line in enumerate(lines):
        match = _NUMBER_LABEL.search(line)
        if not match:
            continue
        rest = line[match.end():].lstrip(" :#\t")
        # Waarde op dezelfde regel, of (bij tabellen) op de regel eronder.
        number = _number_from(rest.split("  ")[0]) if rest else ""
        if not number and i + 1 < len(lines):
            column = len(re.findall(r"\S+(?:\s\S+)*", line[:match.start()]))
            cells = re.split(r"\s{2,}|\t", lines[i + 1])
            candidates = [cells[column]] if column < len(cells) else []
            number = next((n for n in map(_number_from, candidates + cells) if n), "")
        if number:
            return number
    for line in lines:  # "Factuur 2024-0012"
        match = _PLAIN_LABEL.match(line)
        if match and not re.match(r"\s*\w*datum|\s*date", line[match.end():], re.IGNORECASE):
            number = _number_from(line[match.end():])
            if number:
                return number
    return ""


# ---------------------------------------------------------------- leverancier

_LEGAL_FORM = re.compile(
    r"\b(?:B\.?\s?V\.?|N\.?\s?V\.?|V\.?O\.?F\.?|C\.?V\.?|GmbH|Ltd\.?|Limited|Inc\.?|LLC|S\.?A\.?|S\.?R\.?L\.?|"
    r"AG|Stichting|Vereniging|Coöperatie|Cooperatie)(?=\W|$)",
)
_SUPPLIER_LABEL = re.compile(r"^\s*(?:leverancier|verkoper|supplier|seller|vendor|van|from)\s*:\s*(.+)", re.IGNORECASE)
_DOMAIN = re.compile(r"(?:www\.|@)([a-z0-9][a-z0-9-]{1,40})\.(?:nl|be|com|de|eu|net|org|shop|store)\b", re.IGNORECASE)
_NOISE = re.compile(
    r"factuur|invoice|nota\b|rechnung|kassabon|bon\b|datum|date|klant|customer|debiteur|aan\b|to\b|"
    r"iban|bic|btw|vat|kvk|coc|tel|telefoon|phone|e-?mail|www\.|http|@|pagina|page|totaal|total|"
    r"bedrag|amount|ordernummer|order|afleveradres|factuuradres|postbus|referentie|reference",
    re.IGNORECASE,
)
_ADDRESS = re.compile(r"\b\d{4}\s?[A-Z]{2}\b|\b[a-z]+(?:straat|weg|laan|plein|dreef|kade|gracht|singel|dijk)\b", re.IGNORECASE)
_GENERIC_DOMAINS = {"gmail", "hotmail", "outlook", "live", "yahoo", "icloud", "ziggo", "kpnmail", "xs4all", "me"}


def _clean(line: str) -> str:
    line = re.sub(r"\s+", " ", line).strip(" ,:;-|*_")
    if line.isupper() and len(line) > 3:
        # Kassabonnen zijn vaak in hoofdletters; B.V. en dergelijke laten we staan.
        line = " ".join(w if _LEGAL_FORM.fullmatch(w) else w.capitalize() for w in line.split(" "))
    return line[:80]


def _excluded(line: str, exclude: list[str]) -> bool:
    low = line.lower()
    return any(e and e in low for e in exclude)


def _letters(line: str) -> int:
    return sum(c.isalpha() for c in line)


def find_supplier(text: str, exclude: list[str] | None = None) -> str:
    """exclude: namen die niet de leverancier zijn (de eigen vereniging, de indiener)."""
    exclude = [e.strip().lower() for e in (exclude or []) if e and len(e.strip()) >= 3]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        match = _SUPPLIER_LABEL.match(line)
        if match and not _excluded(match.group(1), exclude) and _letters(match.group(1)) >= 2:
            return _clean(match.group(1))
    for line in lines[:40]:
        if _LEGAL_FORM.search(line) and not _excluded(line, exclude) and _letters(line) >= 3:
            # Alleen het stuk tot en met de rechtsvorm ("Gamma B.V. Postbus 1" -> "Gamma B.V.").
            match = _LEGAL_FORM.search(line)
            name = line[:match.end()] if match.start() > 0 else line
            name = re.sub(r"^.*?:\s*", "", name)
            if _letters(name) >= 3:
                return _clean(name)
    for line in lines[:8]:
        if _excluded(line, exclude) or _NOISE.search(line) or _ADDRESS.search(line):
            continue
        if _letters(line) < 3 or _letters(line) < len(line.replace(" ", "")) * 0.6:
            continue
        return _clean(line)
    for match in _DOMAIN.finditer(text):
        name = match.group(1)
        if name.lower() not in _GENERIC_DOMAINS and not _excluded(name, exclude):
            return name.replace("-", " ").title()
    return ""


# ---------------------------------------------------------------- samen


def read_invoice(content_type: str, data: bytes, exclude: list[str] | None = None) -> InvoiceInfo:
    text = extract_text(content_type, data)
    if not text.strip():
        return InvoiceInfo()
    return InvoiceInfo(supplier=find_supplier(text, exclude), number=find_invoice_number(text))


def format_suggestion(info: InvoiceInfo, lang: str) -> str:
    from .i18n import translate

    if info.supplier and info.number:
        text = translate("invoice.suggestion", lang, supplier=info.supplier, number=info.number)
    elif info.number:
        text = translate("invoice.suggestion_number", lang, number=info.number)
    else:
        text = info.supplier
    return text[:MAX_LENGTH]


def suggest(files: list[tuple[str, str, bytes]], lang: str, exclude: list[str] | None = None) -> str:
    """Voorstel voor omschrijving 1 op basis van de eerste bijlage waar iets uit te halen is."""
    for _name, ctype, data in files:
        try:
            info = read_invoice(ctype, data, exclude)
        except Exception:  # een voorstel mag het indienen nooit tegenhouden
            log.exception("Factuur uitlezen mislukt")
            continue
        if info.supplier or info.number:
            return format_suggestion(info, lang)
    return ""
