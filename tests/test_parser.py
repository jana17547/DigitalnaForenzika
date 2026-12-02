"""Testovi čitanja arhive i izdvajanja metapodataka."""

from pathlib import Path

import pytest

from mailtrace.parser import normalize_address, parse_message, read_archive

DATA = Path(__file__).parent.parent / "data" / "synthetic"
OWNER = "nikola.ilic.alfa@gmail.com"


@pytest.mark.parametrize("variant", [
    "nikola.ilic.alfa@gmail.com",
    "Nikola.Ilic.Alfa@gmail.com",
    "nikolailicalfa@gmail.com",
    "nikola.ilic.alfa+banka@gmail.com",
    "<nikola.ilic.alfa@googlemail.com>",
])
def test_gmail_aliasi_su_ista_adresa(variant):
    assert normalize_address(variant) == normalize_address(OWNER)


def test_ostali_domeni_samo_mala_slova():
    assert normalize_address("Marko.Petrovic+x@Firma.example") == "marko.petrovic+x@firma.example"


def test_broj_poruka_u_mbox_fajlu():
    assert len(read_archive(DATA / "gmail_takeout_sinteticki.mbox")) == 1718


def test_folder_sa_eml_fajlovima():
    assert len(read_archive(DATA / "eml")) == 15


def test_parsiranje_jedne_poruke():
    data = (
        "From: =?utf-8?q?Jelena_Markovi=C4=87?= <jelena@firma.example>\r\n"
        "To: nikola.ilic.alfa@gmail.com, marko@firma.example\r\n"
        "Subject: Sastanak\r\n"
        "Date: Mon, 03 Feb 2025 09:15:00 +0100\r\n"
        "Message-ID: <abc@firma.example>\r\n"
        "\r\n"
        "Telo poruke\r\n"
    ).encode()
    m = parse_message(data)
    assert m["from_address"] == "jelena@firma.example"
    assert m["from_name"] == "Jelena Marković"          # dekodirano RFC 2047 zaglavlje
    assert m["to"] == ["nikolailicalfa@gmail.com", "marko@firma.example"]
    assert m["date_utc"].hour == 8                       # 09:15 +0100 = 08:15 UTC
    assert m["attachments"] == 0


def test_vise_dkim_potpisa_dovoljan_je_jedan_ispravan():
    data = (
        "Authentication-Results: mx.google.com; dkim=fail header.i=@a.example; "
        "dkim=pass header.i=@b.example; spf=pass\r\n"
        "From: info@b.example\r\n"
        "\r\n"
    ).encode()
    assert parse_message(data)["dkim"] == "pass"


def test_podmetnuto_authentication_results_se_ignorise():
    # prvi zapis je podmetnuo pošiljalac – verujemo samo zapisu mx.google.com
    data = (
        "Authentication-Results: mail-verify.example; spf=pass; dkim=pass; dmarc=pass\r\n"
        "Authentication-Results: mx.google.com; spf=fail; dkim=none; dmarc=fail\r\n"
        "From: podrska@firma.example\r\n"
        "\r\n"
    ).encode()
    m = parse_message(data)
    assert m["spf"] == "fail"
    assert m["dmarc"] == "fail"
