"""Testovi analize na sintetičkoj arhivi sa poznatim sadržajem (ground_truth.json)."""

import json
from pathlib import Path

import pandas as pd
import pytest

from mailtrace import indicators, network, stats
from mailtrace.data import load_archive, select_period
from mailtrace.integrity import hash_file, is_unchanged
from mailtrace.parser import normalize_address

DATA = Path(__file__).parent.parent / "data" / "synthetic"
MBOX = DATA / "gmail_takeout_sinteticki.mbox"
TRUTH = json.loads((DATA / "ground_truth.json").read_text(encoding="utf-8"))
EVENTS = TRUTH["dogadjaji"]


@pytest.fixture(scope="module")
def archive():
    df, owner, evidence_hash = load_archive(MBOX)
    selected = select_period(df, df["day"].min(), df["day"].max())
    return df, selected, owner, evidence_hash


def test_vlasnik_se_prepoznaje_iz_delivered_to(archive):
    _, _, owner, _ = archive
    assert normalize_address(owner) == normalize_address(TRUTH["vlasnik"])


def test_duplikati_se_ne_broje(archive):
    df, selected, _, _ = archive
    assert df["duplicate"].sum() == TRUTH["duplikata"]
    assert len(selected) == TRUTH["jedinstvenih_poruka"]


def test_oznaka_sent_znaci_poslato(tmp_path):
    # vlasnik je poslao poruku sa svoje druge adrese ("Send mail as") – Gmail je stavio oznaku Sent
    (tmp_path / "a.eml").write_bytes(
        b"From: vlasnik@firma.example\r\nTo: kolega@drugi.example\r\n"
        b"X-Gmail-Labels: Sent\r\nDate: Mon, 3 Mar 2025 10:00:00 +0100\r\n\r\n")
    df, _, _ = load_archive(tmp_path, owner="nikola.ilic.alfa@gmail.com")
    assert df["direction"].iloc[0] == "poslato"


def test_poruke_po_danima_u_mesecu():
    # 15. januar i 15. februar se sabiraju u dan 15; dani bez poruka imaju 0
    df = pd.DataFrame({
        "day_of_month": [15, 15, 15, 31],
        "direction": ["poslato", "poslato", "primljeno", "primljeno"],
    })
    table = stats.by_day_of_month(df)
    assert list(table.index) == list(range(1, 32))
    assert table.loc[15, "poslato"] == 2
    assert table.loc[15, "primljeno"] == 1
    assert table.loc[31, "primljeno"] == 1
    assert table.loc[1].sum() == 0


def test_dani_u_mesecu_obuhvataju_sve_poruke(archive):
    _, selected, _, _ = archive
    assert stats.by_day_of_month(selected).to_numpy().sum() == len(selected)


def test_poslato_i_primljeno_daju_ukupno(archive):
    _, selected, _, _ = archive
    s = stats.summary(selected)
    assert s["poslato"] + s["primljeno"] == s["poruka"]
    assert stats.by_hour(selected).to_numpy().sum() == s["poruka"]


def test_novi_kontakt_postoji_u_tabeli(archive):
    _, selected, owner, _ = archive
    table = stats.contacts(selected, normalize_address(owner))
    assert EVENTS["new_intensive_contact"]["address"] in table.index
    assert normalize_address(owner) not in table.index


def test_graf_sadrzi_vlasnika(archive):
    _, selected, owner, _ = archive
    graph = network.build_graph(selected)
    assert normalize_address(owner) in graph
    assert graph.number_of_edges() > 0


def test_indikatori_pronalaze_ubacene_dogadjaje(archive):
    _, selected, _, _ = archive
    findings = indicators.evaluate(selected)
    found = set(zip(findings["pravilo"], findings["message_id"]))

    phishing = EVENTS["phishing"]["message_id"]
    assert ("AUTENTIFIKACIJA", phishing) in found
    assert ("REPLY_TO", phishing) in found
    assert ("DATE_PRIJEM", EVENTS["backdated"]["message_id"]) in found

    # razlika u satu od 6 minuta je u okviru tolerancije – ne sme biti nalaz
    assert EVENTS["clock_skew_tolerated"]["message_id"] not in set(findings["message_id"])


def test_hes_arhive_se_ne_menja_tokom_analize(archive):
    _, _, _, evidence_hash = archive
    assert evidence_hash == hash_file(MBOX)
    assert is_unchanged(MBOX, evidence_hash)
