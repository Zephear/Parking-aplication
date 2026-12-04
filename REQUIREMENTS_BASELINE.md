# Preserved W1/W2 requirements (verbatim extraction)

Source: Parkovaci_system_W1_W2 (3).pdf, 53 pages, 11.11.2026 V9. Requirements are not rewritten to match implementation. See FINAL_AUDIT.md for differences.

3.3 Systém
Must obsahuje 21 funkčných požiadaviek. Won’t obsahuje 9 položiek, teda viac než tretinu Must. Should 
a Could sa v tejto verzii nepoužívajú.
3.3.1 Must
ID Názov Požiadavka
S.01 Registrácia
Systém prijme meno, jedinečný e-mail, telefón, heslo s aspoň 8 znakmi a jednu 
EČV. Aktivácia nastane po potvrdení e-mailového odkazu. Neplatné alebo 
duplicitné údaje odmietne.
S.02 Prihlásenie Overí e-mail a heslo aktívneho účtu. Po 5 po sebe idúcich neúspešných pokusoch zablokuje prihlásenie na 15 minút; úspech počítadlo vynuluje.
S.03 Profil a vozidlá
Používateľ spravuje vlastné údaje, vozidlá a tokeny platobných metód. Vozidlo s 
aktívnou rezerváciou neodstráni. Pred začiatkom môže zmeniť vozidlo 
rezervácie, ak nové vozidlo nemá prekrývajúcu sa rezerváciu.
S.04 Interval rezervácie Prihlásený používateľ zadá vlastné vozidlo a interval 30 minút až 7 dní, najviac 30 dní vopred. Začiatok nesmie byť v minulosti; koniec musí byť neskorší.
S.05 Kontrola kapacity
Do 3 sekúnd overí kapacitu v celom intervale. Pri potvrdení kontrolu zopakuje a 
súbeh serializuje. Dočasná blokácia pri úhrade platí 5 minút. Ak potvrdená 
úhrada nemôže viesť k rezervácii, začne refundáciu a zobrazí jej stav.
S.06 Okamžitá rezervácia Používateľ zvolí začiatok teraz a koniec. Použije sa tá istá kontrola, ponuka a úhrada ako pri rezervácii vopred; po potvrdení sa miesto pridelí ihneď.
S.07 Pridelenie miesta
Pridelí použiteľné fyzicky voľné miesto najbližšie k vjazdu; pri zhode rozhodne 
označenie. Najskôr 60 minút pred začiatkom ho spustí prihlásenie alebo poloha 
do 500 m so súhlasom; inak nastane na začiatku. Prítomné vozidlo blokuje 
miesto až do potvrdeného odchodu.
PAGE 6
6
3.3.1 Must pokračovanie
ID Názov Požiadavka
S.08 Mapa miesta
Detail rezervácie zobrazí označenie, podlažie a polohu prideleného miesta. Pred 
pridelením zobrazí „Miesto ešte nie je pridelené“. Chýbajúca mapa nemení 
rezerváciu.
S.09 Cena ponuky
Úroveň sa určí z fyzickej obsadenosti pri vytvorení cenovej ponuky, aj pri 
budúcej rezervácii. Cena = hodinová sadzba × koeficient × trvanie v hodinách; 
zaokrúhli sa na centy. Pri neoverenej obsadenosti sa ponuka nevydá. Ponuka 
platí 5 minút; potvrdenie uchová sumu, sadzbu, koeficient aj verziu tarify.
S.10 Správa taríf
Správca vytvorí novú verziu sadzby a úrovní. Hranice pokryjú 0 až 100 % bez 
medzier a prekryvu, koeficienty sú kladné. Nová verzia ovplyvní len nové 
ponuky; staré verzie sa zachovajú.
S.11 Úhrada kartou
Kartu, Apple Pay alebo Google Pay spracúva externá brána. Rezervácia je 
potvrdená až po overenej úspešnej úhrade a kapacitnej kontrole. Opakovaný 
výsledok rovnakej transakcie nevytvorí druhú úhradu.
S.12 Parkovací kredit
Používateľ dobije kredit cez bránu alebo z neho uhradí rezerváciu. Nízky kredit 
platbu odmietne. Odpočítanie a potvrdenie sa vykonajú ako jedna transakcia; pri 
zlyhaní sa kredit vráti. Opakované potvrdenie dobitia zvýši kredit len raz.
S.13 Prehľad obsadenosti
Verejne zobrazí fyzicky voľné miesta, obsadenosť a čas aktualizácie do 10 sekúnd 
od zmeny. Fyzická obsadenosť sa nezamieňa s dostupnosťou budúceho 
intervalu. Neoverené miesto sa neoznačí za voľné.
S.14 Nastavenie a odoslanie
Používateľ nastaví hranicu 0 až 100 % (predvolene 80 %) a kanál push alebo e-
mail. Automatické vyhodnotenie sleduje aktuálnu fyzickú obsadenosť alebo 
budúce rezervované využitie. Správa uvádza typ ukazovateľa; rovnaká udalosť sa 
doručí najviac raz za 60 minút.
PAGE 7
7
3.3.1 Must pokračovanie
ID Názov Požiadavka
S.15 Storno a refundácia
Používateľ zruší vlastnú potvrdenú rezerváciu pred začiatkom. Najneskôr 60 
minút pred začiatkom dostane 100 %, neskôr 50 %. Uvoľní sa kapacitná blokácia, 
nie fyzický stav snímača. Refundácia má samostatný stav; neúspech nie je 
vykázaný ako vrátené peniaze.
S.16 Snímače a poruchy
Nové meranie sa zaznamená do 5 sekúnd. Staršie meranie neprepíše novšie. Po 
60 sekundách bez komunikácie sa miesto označí ako neoverené, vyradí z nového 
pridelenia a upozorní správca. Platné nové meranie obnoví jeho použiteľnosť.
S.17 Overený nepríchod
Po 15 minútach od začiatku rezervácia prepadne len vtedy, ak nie je potvrdený 
vjazd a funkčný snímač potvrdzuje voľné pridelené miesto. Uvoľní sa blokácia, 
odošle správa a cena sa nevracia. Pri poruche alebo rozpore rozhodne správca; 
miesto sa automaticky neoznačí za voľné.
S.18 Vlastná história
Zobrazí vlastné minulé aj budúce rezervácie, interval, miesto, stav, vstup, výstup 
a platby vrátane refundácií. Skutočné trvanie sa odvodí z potvrdených 
prejazdov.
S.19 Filtre histórie
Používateľ filtruje vlastnú históriu podľa obdobia a sumy od-do a triedi ju podľa 
dátumu alebo sumy v oboch smeroch. Neplatné hranice odmietne a cudzí 
záznam nesprístupní.
S.20 Vjazd a oneskorenie
Po EČV overí zaplatenú rezerváciu, interval a použiteľné miesto. Pri oprávnení 
prijme potvrdenie otvorenia do 3 sekúnd; až potvrdený prejazd nastaví vstup. 
Bez rezervácie vyzve na UC.05, neúčtuje automaticky bez súhlasu. Ak 
predchádzajúce vozidlo preťahuje čas, skúsi iné miesto; inak ponúkne čakanie 
alebo zrušenie s plnou refundáciou. Nevytvorí fiktívne voľné miesto.
S.21 Výjazd a prekročenie
Výjazd priradí k prebiehajúcej rezervácii a povolí otvorenie do 3 sekúnd; po 
prejazde uloží výstup. Prekročené minúty účtuje samostatne sadzbou a 
koeficientom platným pri výjazde, zaokrúhlené na centy. Neúspešná úhrada 
vytvorí evidovaný nedoplatok. Fyzické uvoľnenie potvrdí snímač; neúspešná 
úhrada nezablokuje bezpečný výjazd.


4.2 Katalóg prípadov použitia
ID Názov Prínos
UC.01 Zaregistrovať sa Návštevník vytvorí a aktivuje účet.
UC.02 Prihlásiť sa Držiteľ účtu získa oprávnený prístup.
UC.03 Upraviť profil a vozidlá Vlastník spravuje kontakty, vozidlá a tokeny.
UC.04 Zobraziť obsadenosť Návštevník zistí fyzickú obsadenosť.
UC.05 Rezervovať miesto Vodič zaplatí a rezervuje interval.
UC.06 Prezrieť rezerváciu a miesto Vodič zistí stav a miesto svojej rezervácie.
UC.07 Uskutočniť platbu Vodič zaplatí rezerváciu alebo dobije kredit.
UC.08 Zrušiť rezerváciu Vodič uvoľní blokáciu a zistí refundáciu.
UC.09 Nastaviť upozornenia Vodič nastaví hranicu a kanál.
UC.10 Prezrieť históriu Vodič zobrazí a filtruje vlastné záznamy.
UC.11 Vstúpiť do garáže Vodič s oprávnením prejde rampou.
UC.12 Opustiť garáž Vodič vyjde a zistí prípadný doplatok.
UC.13 Spravovať cenové tarify Správca vydá novú verziu tarify.

## Doplnenie realizácie pre obhajobu (ID ostávajú zachované)

Pôvodné texty vyššie sa nemenia. S.07 teraz používa intervalovú kapacitu a neskoré fyzicky overené pridelenie; S.08 plán obsahuje podlažie/polohu/stav. S.10 verzie obsahujú editovateľné validované pásma. S.12 má simulované dobitie, nemenný denník, atómové čerpanie a refundáciu do pôvodného spôsobu. S.14/16/17 spracúva opakovateľný periodický tick a samostatne ovládaný explicitný simulátor signálu. S.20 podporuje bezpečnú alternatívu alebo čakanie/plnú refundáciu. Plnenie konkrétnych bodov a zvyšné rozdiely sú v FINAL_AUDIT.md; uvedenie obmedzenia neznamená splnenie požiadavky.
