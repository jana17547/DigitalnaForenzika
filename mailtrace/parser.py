"""Čitanje arhive i izdvajanje metapodataka iz zaglavlja poruka."""

import hashlib
from email import policy
from email.parser import BytesParser
import re
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

GMAIL_DOMAINS = ("gmail.com", "googlemail.com")
TRUSTED_SERVER = "mx.google.com"     # verujemo samo zapisima koje je dodao Gmail

AUTH_RE = re.compile(r"\b(spf|dkim|dmarc)\s*=\s*([a-z]+)", re.IGNORECASE)

def read_mbox(path):
    """Vraća listu poruka (sirovi bajtovi) iz .mbox fajla."""
    messages = []
    current = None          # lista redova poruke koju trenutno čitamo 
    previous_blank = True   # početak fajla se računa kao "posle praznog reda"
    with open(path, "rb") as f:
        for line in f:
            if line.startswith(b"From ") and previous_blank:
                if current is not None:
                    messages.append(b"".join(current))
                current = []
            elif current is not None:
                current.append(line)
            previous_blank = line in (b"\n", b"\r\n")
    if current is not None:
        messages.append(b"".join(current))
    # prazan red na kraju poruke je samo razdvajač u mbox formatu
    return [m[:-2] if m.endswith(b"\r\n\r\n") else m[:-1] if m.endswith(b"\n\n") else m for m in messages]
    

def read_archive(path):
    """Čita .mbox fajl, .eml fajl ili folder sa .eml fajlovima."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Ne postoji: {path}")
    if path.is_dir():
        return [f.read_bytes() for f in sorted(path.glob("*.eml"))]
    if path.suffix.lower() == ".eml":
        return [path.read_bytes()]
    if path.suffix.lower() == ".mbox":
        return read_mbox(path)
    raise ValueError("Podržani su samo .mbox i .eml fajlovi.")


def normalize_address(address):
    """Svodi adresu na jedan oblik da bi se ista adresa uvek prepoznala.

    Za Gmail se tačke ignorišu, a sve posle "+" je alias istog naloga:
    Nikola.Ilic+banka@gmail.com  ->  nikolailic@gmail.com
    """
    if not address:
        return None
    address = address.strip().strip("<>").lower()
    if "@" not in address:
        return address
    local, domain = address.rsplit("@", 1)
    if domain in GMAIL_DOMAINS:
        local = local.split("+")[0].replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


def domain_of(address):
    if isinstance(address, str) and "@" in address:
        return address.rsplit("@", 1)[1]
    return None


def parse_time(text):
    """Tekst datuma iz zaglavlja -> datetime u UTC (ili None ako ne može da se pročita)."""
    try:
        dt = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def received_time(msg):
    """Vreme iz najgornjeg Received zaglavlja – kada je Gmail primio poruku."""
    values = msg.get_all("Received") or []
    if not values:
        return None
    top = str(values[0])
    if ";" not in top:
        return None
    return parse_time(top.rsplit(";", 1)[1].strip())


def auth_results(msg):
    """SPF/DKIM/DMARC rezultati koje je zabeležio Gmail (mx.google.com)."""
    for value in msg.get_all("Authentication-Results") or []:
        value = str(value)
        server = value.split(";")[0].strip().lower()
        if server == TRUSTED_SERVER:
            results = {}
            for method, result in AUTH_RE.findall(value):
                method, result = method.lower(), result.lower()
                # poruka može imati više DKIM potpisa – dovoljan je jedan ispravan (pass)
                if method not in results or result == "pass":
                    results[method] = result
            return results
    return {}


def addresses(msg, header):
    """Lista normalizovanih adresa iz zaglavlja (To, Cc, Bcc...)."""
    result = []
    for value in msg.get_all(header) or []:
        try:
            for a in value.addresses:
                if a.addr_spec:
                    result.append(normalize_address(a.addr_spec))
        except Exception:
            pass        # neispravno zaglavlje – preskačemo
    return result


def first_name(msg, header):
    """Prikazano ime iz zaglavlja (npr. "Nikola Ilić")."""
    try:
        value = msg[header]
        return value.addresses[0].display_name if value and value.addresses else ""
    except Exception:
        return ""


_parser = BytesParser(policy=policy.default)


def parse_message(data):
    """Od sirovih bajtova poruke pravi rečnik sa metapodacima."""
    msg = _parser.parsebytes(data)
    auth = auth_results(msg)
    sender = addresses(msg, "From")
    reply_to = addresses(msg, "Reply-To")
    labels = str(msg["X-Gmail-Labels"] or "")

    attachments = []
    for part in msg.walk():
        if not part.is_multipart() and (part.get_content_disposition() == "attachment" or part.get_filename()):
            attachments.append(part.get_filename() or "(bez naziva)")

    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "message_id": str(msg["Message-ID"]).strip() if msg["Message-ID"] else None,
        "subject": str(msg["Subject"] or ""),
        "date_raw": str(msg["Date"] or ""),
        "date_utc": parse_time(str(msg["Date"])) if msg["Date"] else None,
        "received_utc": received_time(msg),
        "from_address": sender[0] if sender else None,
        "from_name": first_name(msg, "From"),
        "to": addresses(msg, "To"),
        "cc": addresses(msg, "Cc"),
        "bcc": addresses(msg, "Bcc"),
        "reply_to": reply_to[0] if reply_to else None,
        "delivered_to": str(msg["Delivered-To"] or "").strip("<> ").lower() or None,
        "spf": auth.get("spf"),
        "dkim": auth.get("dkim"),
        "dmarc": auth.get("dmarc"),
        "labels": [x.strip() for x in labels.split(",") if x.strip()],
        "attachments": len(attachments),
        "attachment_names": ", ".join(attachments),
    }
