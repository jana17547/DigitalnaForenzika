"""Forenzički indikatori – pravila koja označavaju poruke za dodatnu proveru.

Indikator NIJE dokaz: uz svaki nalaz navodi se i moguće legitimno objašnjenje.

    DATE_PRIJEM      vreme u zaglavlju Date se mnogo razlikuje od vremena prijema kod Gmail-a
    AUTENTIFIKACIJA  Gmail je zabeležio neuspešnu SPF/DKIM/DMARC proveru
    REPLY_TO         odgovor bi otišao na drugi domen nego što je domen pošiljaoca
"""

import pandas as pd

from .parser import domain_of

# Date postavlja računar pošiljaoca, pa male razlike mogu biti zbog netačnog sata.
TOLERANCE_AFTER_MIN = 15      # Date sme biti najviše 15 minuta POSLE prijema
TOLERANCE_BEFORE_H = 24       # Date sme biti najviše 24 sata PRE prijema


def finding(rule, row, description, explanation):
    return {
        "pravilo": rule,
        "vreme": row.time,
        "pošiljalac": row.from_address,
        "naslov": row.subject,
        "opis": description,
        "moguće objašnjenje": explanation,
        "message_id": row.message_id,
    }


def check_date(df):
    results = []
    diff_seconds = (df["date_utc"] - df["received_utc"]).dt.total_seconds()
    for row, diff in zip(df.itertuples(), diff_seconds):
        if pd.isna(diff):
            continue
        if diff > TOLERANCE_AFTER_MIN * 60 or diff < -TOLERANCE_BEFORE_H * 3600:
            hours = abs(diff) / 3600
            amount = f"{hours / 24:.1f} dana" if hours >= 24 else f"{hours:.1f} h"
            when = "pre" if diff < 0 else "posle"
            results.append(finding(
                "DATE_PRIJEM", row,
                f"Date ({row.date_raw}) je {amount} {when} vremena prijema kod Gmail-a.",
                "Netačan sat na računaru pošiljaoca ili poruka koja je dugo čekala na slanje."))
    return results


def check_authentication(df):
    results = []
    for row in df[df["direction"] == "primljeno"].itertuples():
        failed = [name for name, value in (("SPF", row.spf), ("DKIM", row.dkim), ("DMARC", row.dmarc))
                  if value in ("fail", "softfail")]
        if failed:
            results.append(finding(
                "AUTENTIFIKACIJA", row,
                f"Gmail je zabeležio neuspešnu proveru: {', '.join(failed)}."
                + (" Poruka je u Spam folderu." if row.spam else " Poruka NIJE u Spam folderu."),
                "Loše podešen SPF/DKIM kod pošiljaoca ili prosleđivanje preko drugog servera."))
    return results


def same_organization(domain_a, domain_b):
    """Isti domen ili poddomen (news.firma.example i firma.example se računaju kao isti)."""
    if not domain_a or not domain_b:
        return False
    return domain_a == domain_b or domain_a.endswith("." + domain_b) or domain_b.endswith("." + domain_a)


def check_reply_to(df):
    results = []
    for row in df[df["direction"] == "primljeno"].itertuples():
        if pd.notna(row.reply_to) and not same_organization(domain_of(row.reply_to), domain_of(row.from_address)):
            results.append(finding(
                "REPLY_TO", row,
                f"Pošiljalac je {row.from_address}, a odgovor bi otišao na {row.reply_to}.",
                "Uobičajeno kod newsletter-a i sistema za podršku."))
    return results


def evaluate(df):
    """Primenjuje sva tri pravila i vraća tabelu nalaza."""
    results = check_date(df) + check_authentication(df) + check_reply_to(df)
    columns = ["pravilo", "vreme", "pošiljalac", "naslov", "opis", "moguće objašnjenje", "message_id"]
    return pd.DataFrame(results, columns=columns)
