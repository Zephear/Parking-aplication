# Skutočný stavový model W3 pre obhajobu

```mermaid
stateDiagram-v2
  [*] --> Ponuka: overenie vlastníka/intervalu/kapacity/signálov
  Ponuka --> Vyprsana: quote TTL 300 s alebo hold expirácia
  Ponuka --> Zamietnuta: odmietnutie simulácie / nízky kredit
  Ponuka --> PotvrdenaBezMiesta: úspešná brána/kredit + atómový commit
  PotvrdenaBezMiesta --> PotvrdenaSMiestom: najskôr T-60 min pri prihlásení/polohe; inak od T
  PotvrdenaSMiestom --> PotvrdenaSMiestom: bezpečná alternatíva pred vjazdom
  PotvrdenaBezMiesta --> Zrusena: bežné storno pred T alebo plný unavailable refund pri príchode
  PotvrdenaSMiestom --> Zrusena: rovnaké pravidlá
  PotvrdenaSMiestom --> Prebieha: recognition → permission → opened → passage
  PotvrdenaSMiestom --> Prepadnuta: od T+15 min, bez entry, overený voľný signál
  Prebieha --> Ukoncena: potvrdený výjazd; doplatok/debt samostatne
```

BezMiesta/SMiestom sú podstavy DB `potvrdena`, rozlíšené miesto_id NULL/not NULL. Zamietnuta = zamietnuta, Zrusena = zrusena, Prebieha = prebieha, Ukoncena = ukoncena, Prepadnuta = prepadnuta. Ponuka/expirácia nie sú potvrdená rezervácia; sú quote + samostatný capacity_hold.

Neoverený/obsadený/nepridelený stav pri no-show nevyvolá prepadnutie; periodická úloha založí jednu výzvu správcovi. Pri blokovanom mieste sa skúsi iné fyzicky overené voľné miesto bez konfliktu; inak vjazd zamietnutý, vodič čaká alebo žiada plnú refundáciu. Plánovaný koniec nikdy nepredstiera výjazd ani voľný senzor.

Platba je nemenná uspesna/odmietnuta, metóda simulacia/kredit. Refund je samostatný pending → success/declined. Kredit sa vracia až pri success a iba kreditnej pôvodnej platbe; brána zostáva simulovanou externou refundáciou. Jedna refundácia na platbu, bez automatického opakovaného čiastkového refundovania.

Snímač má samostatný fyzický occupied/free a timestamp; po 60 s neoverené. Prevádzkové aktivne je nezávislé. Životný cyklus rezervácie ani scheduler nezmenia fyzický stav. Explicitne zapnutý simulátor iba opakuje správcom vybraný signál, bez odvodenia z rezervácií.

Porucha snímača vytvorí jeden sensor_fault outbox správcu na epizódu posledného signálu, opakovaný tick správu neduplikuje. Obnovený čerstvý signál obnoví použiteľnosť; prípadná nová porucha po ďalšom signále je nová epizóda.
