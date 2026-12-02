# MailTrace

Alat za forenzičku analizu i vizuelizaciju email saobraćaja Gmail naloga u odabranom vremenskom periodu.
Seminarski rad iz predmeta Digitalna forenzika.

Alat učitava arhivu preuzetu preko Google Takeout-a (MBOX) ili folder sa EML porukama i prikazuje:
- broj poslatih i primljenih poruka po danima i satima
- najčešće kontakte i graf komunikacije
- sumnjive poruke (datum, SPF/DKIM/DMARC, Reply-To)
- SHA-256 heš arhive, kao proveru da se ona nije promenila

## Pokretanje

Potreban je Python 3.11 ili noviji.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\streamlit run app.py
```

Aplikacija po defaultu otvara sintetičku arhivu iz `data/synthetic`.
Može se zadati i druga arhiva:

```
.venv\Scripts\streamlit run app.py -- "putanja\do\arhive.mbox"
```

## Testovi

```
.venv\Scripts\pytest
```

## Podaci

Folder `data/synthetic` sadrži sintetičku arhivu sa izmišljenim adresama i porukama.
U fajlu `ground_truth.json` su opisani događaji koji su namerno ubačeni u arhivu, a testovi proveravaju da li ih alat pronalazi.
