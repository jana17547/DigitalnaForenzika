"""Pravljenje tabele poruka (pandas DataFrame) od arhive.

Jedan red tabele = jedna poruka. Nad ovom tabelom rade sve analize.
"""

from collections import Counter

import pandas as pd

from .integrity import hash_file
from .parser import normalize_address, parse_message, read_archive

TIMEZONE = "Europe/Belgrade"


def guess_owner(messages):
    """Vlasnik naloga = adresa koja se najčešće javlja u zaglavlju Delivered-To - upisuje Gmail kada poruka stigne u sanduče vlasnika."""
    
    counts = Counter(m["delivered_to"] for m in messages if m["delivered_to"])
    return counts.most_common(1)[0][0] if counts else None


def load_archive(path, owner=None):
    """Učitava arhivu i vraća (tabela poruka, adresa vlasnika, SHA-256 arhive)."""
    evidence_hash = hash_file(path)
    messages, skipped = [], 0
    for data in read_archive(path):
        try:
            messages.append(parse_message(data))
        except Exception:
            skipped += 1        # oštećena poruka – preskačemo je, ali je brojimo
    if not messages:
        raise ValueError("Arhiva ne sadrži nijednu poruku.")

    owner = owner or guess_owner(messages)
    owner_key = normalize_address(owner)

    df = pd.DataFrame(messages)

    # Identične kopije (isti SHA-256) brojimo samo jednom
    df["duplicate"] = df.duplicated("sha256")

    # Za vreme koristimo trenutak prijema kod Gmail-a (pouzdano),
    # a ako ga nema – vreme iz zaglavlja Date (upisuje ga računar pošiljaoca)
    df["date_utc"] = pd.to_datetime(df["date_utc"], utc=True)
    df["received_utc"] = pd.to_datetime(df["received_utc"], utc=True)
    df["time"] = df["received_utc"].fillna(df["date_utc"]).dt.tz_convert(TIMEZONE)
    df["day"] = df["time"].dt.date
    df["hour"] = df["time"].dt.hour
    df["weekday"] = df["time"].dt.day_of_week      # 0 = ponedeljak
    df["day_of_month"] = df["time"].dt.day         # 1–31
    df["month"] = df["time"].dt.strftime("%Y-%m")

    # Smer poruke u odnosu na vlasnika naloga. Poslata je ako je From vlasnik ili ako je
    # Gmail stavio oznaku Sent (vlasnik je mogao da pošalje i sa druge svoje adrese – "Send mail as")
    df["direction"] = "primljeno"
    sent_label = df["labels"].apply(lambda labels: "Sent" in labels)
    df.loc[(df["from_address"] == owner_key) | sent_label, "direction"] = "poslato"

    df["spam"] = df["labels"].apply(lambda labels: "Spam" in labels)
    df.attrs["skipped"] = skipped
    return df, owner, evidence_hash


def select_period(df, start, end, include_spam=True):
    """Poruke iz izabranog perioda (oba datuma uključena), bez identičnih kopija."""
    mask = (~df["duplicate"]) & (df["day"] >= start) & (df["day"] <= end)
    if not include_spam:
        mask &= ~df["spam"]
    return df[mask]