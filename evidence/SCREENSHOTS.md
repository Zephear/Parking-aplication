# Skutočné snímky W3 — 04.12.2026

Edge cez Playwright, lokálny Waitress na loopback. Žiadne kreslenie, retuš ani vložené falošné výsledky. SQL stránky sú lokálny read-only SQL klient scripts/sql_evidence.py, ktorý vykonáva uvedený SELECT nad tou istou PostgreSQL DB. Nie je to Adminer ani verejný hosting. Časy konkrétnych behov sú v browser_run.json/browser_final.json. Snímka 08 zachováva skorší pending stav; 15/16 dokazujú následný success. Snímky W2 v pôvodnom screenshots/ nie sú dôkazom W3.

| PNG | Slovenský popis | SHA256 |
|---|---|---|
| screenshots/01_prihlasenie.png | Obrázok 0 – Prihlásenie bez zobrazených hesiel. | b98c92c5b552c2bd8e22ac9c93cc45a2e117420c4faa1ed8aa66636c97b85f9f |
| screenshots/02_sprava_snimace.png | Obrázok 1 – Správca a simulované snímače. | d8266c4ac26dd3b1d4919c4c76a3196b63041acf5b0d5e46fad97337a39d604b |
| screenshots/03_fyzicka_obsadenost.png | Obrázok 2 – Fyzická obsadenosť a čas merania. | 565d7a05ca2fd308293199e7011f7411d808a30aa72a1ad8bc367d69ed51cffa |
| screenshots/04_cenova_ponuka.png | Obrázok 3 – Cenový rozpis a päťminútové držanie. | c9fee47541e5f7158a7db3d66e41f3fa8ed41a36cff7188c90b0228eb4ba0e9e |
| screenshots/05_uspesna_rezervacia.png | Obrázok 4 – Potvrdená rezervácia č. 3 a pevná cena. | b67e19c28e0a9408208133ac50b7da0625a3ef6d2f69416460c05ac750561313 |
| screenshots/06_odmietnuta_platba.png | Obrázok 5 – Odmietnutá platba bez prideleného miesta. | c2d8b64f732ce03011d31a6217344e3fd7b33c4f13d8b9163f4618a13a6d3914 |
| screenshots/07_plna_kapacita.png | Obrázok 6 – Plná kapacita: potvrdenie a aktívne držanie. | b3ff0422fff416430fa7f094ae55ded2469d9913775fd064c5d706d6a7ff03ba |
| screenshots/08_storno_refundacia.png | Obrázok 7 – Storno rezervácie č. 1 a pending refundácia (skorší stav). | 00413f1cd37e06689078c6e573d7d3a3efd9e5b918881d486118df8731122789 |
| screenshots/09_potvrdeny_prejazd.png | Obrázok 8 – Potvrdený vjazd a výjazd rezervácie č. 4. | 4bdfbedc90736a55e9484078139ac1faf049cc459579e8845d0366c3b3e19bd0 |
| screenshots/10_admin_prejazdy_refundacie.png | Obrázok 9 – Administrácia oddelených udalostí prejazdu a refundácií. | d8266c4ac26dd3b1d4919c4c76a3196b63041acf5b0d5e46fad97337a39d604b |
| screenshots/11_postgresql_tabulky.png | Obrázok 10 – Živé tabuľky PostgreSQL 17.8. | e9a1a96042be48d5b817aed792ff4d4c0763f2cfecb8cb83d2f73494804e0688 |
| screenshots/12_postgresql_rezervacie_platby.png | Obrázok 11 – Priamy SELECT rezervácií a príslušných platieb (UTC). | 2398d8438d0d0a317147172b786aed17f6acc81e536f5e10a751b6c452d0fc98 |
| screenshots/13_postgresql_obmedzenia.png | Obrázok 12 – Živé PostgreSQL obmedzenia. | 2a246f072702a0288f7b0165065aa4ebe5793062baa110b6152ec397ee10f6a9 |
| screenshots/14_automatizovane_testy.png | Obrázok 13 – Neupravený výstup automatizovaných testov. | 2d42345dffab6836ffcb81a39f821a5b8d3000a851606e9967cb6a50fe4d1aee |
| screenshots/15_uspesna_refundacia.png | Obrázok 14 – Úspešná simulovaná refundácia č. 1. | 173114fdf602f7c8bff086af49ec216c8cdf7c9cf8427cea3120cd4e43480552 |
| screenshots/16_postgresql_refundacia.png | Obrázok 15 – Priamy SELECT samostatnej refundácie. | 8ec55c9180f0a05d90f3df39576dff8cbd4c8ca55d1f392cc79562f69e270dba |
