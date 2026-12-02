"""Statistika komunikacije – brojanje poruka po vremenu, kontaktima i domenima."""

import pandas as pd

WEEKDAYS = ["pon", "uto", "sre", "čet", "pet", "sub", "ned"]


def summary(df):
    """Osnovni brojevi za izabrani period."""
    return {
        "poruka": len(df),
        "poslato": int((df["direction"] == "poslato").sum()),
        "primljeno": int((df["direction"] == "primljeno").sum()),
        "sa_prilozima": int((df["attachments"] > 0).sum()),
        "prva": df["time"].min(),
        "poslednja": df["time"].max(),
    }


def count_by(df, column, values):
    """Broj poslatih i primljenih poruka za svaku vrednost kolone (npr. svaki sat)."""
    table = pd.crosstab(df[column], df["direction"])
    table = table.reindex(index=values, columns=["poslato", "primljeno"], fill_value=0)
    return table


def by_hour(df):
    return count_by(df, "hour", range(24))


def by_weekday(df):
    table = count_by(df, "weekday", range(7))
    table.index = WEEKDAYS
    return table


def by_day_of_month(df):
    """Zbir poruka po danu u mesecu: za 15. dan sabiraju se 15. januar, 15. februar..."""
    return count_by(df, "day_of_month", range(1, 32))


def by_month(df):
    return count_by(df, "month", sorted(df["month"].unique()))


def daily_counts(df, start, end):
    """Broj poruka za svaki dan perioda (dani bez poruka imaju 0) – za kalendar."""
    days = pd.date_range(start, end, freq="D").date
    return df.groupby("day").size().reindex(days, fill_value=0)


def contacts(df, owner_key):
    """Tabela korespondenata: koliko poruka je vlasnik poslao svakom i primio od svakog."""
    sent = df[df["direction"] == "poslato"]
    # set() – ako je ista adresa i u To i u Cc, poruka se broji jednom
    recipients = (sent["to"] + sent["cc"] + sent["bcc"]).apply(set).explode().dropna()
    received = df.loc[df["direction"] == "primljeno", "from_address"].dropna()

    table = pd.DataFrame({
        "poslato": recipients.value_counts(),
        "primljeno": received.value_counts(),
    }).fillna(0).astype(int)
    table = table.drop(index=owner_key, errors="ignore")
    table["ukupno"] = table["poslato"] + table["primljeno"]
    table.index.name = "adresa"
    return table.sort_values("ukupno", ascending=False)


def domains(df, owner_key, top=10):
    """Broj poruka po domenu korespondenta"""
    table = contacts(df, owner_key)
    table["domen"] = table.index.str.split("@", n=1).str[1]
    result = table.groupby("domen")[["poslato", "primljeno", "ukupno"]].sum()
    return result.sort_values("ukupno", ascending=False).head(top)
