"""M4: immutable tariff versions and exact elapsed-time pricing."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import json

DEFAULT_BANDS=[{'from':0,'to':30,'factor':0.9},{'from':30,'to':70,'factor':1},{'from':70,'to':90,'factor':1.25},{'from':90,'to':100,'factor':1.5}]

def validate_bands(bands):
    if not isinstance(bands,list) or not bands: raise ValueError('Zadajte neprázdne pásma 0–100 %.')
    result=[]; end=Decimal('0')
    for band in bands:
        try: lo,hi,f=(Decimal(str(band[k])) for k in ('from','to','factor'))
        except (KeyError,TypeError): raise ValueError('Pásmo vyžaduje from, to a factor.')
        if not all(x.is_finite() for x in (lo,hi,f)) or lo!=end or not lo<hi<=100 or not 0<f<=Decimal('99.99') or f!=f.quantize(Decimal('.01')):
            raise ValueError('Pásma musia pokrývať 0–100 bez medzier/prekrytí; koeficient musí byť kladný (max. 99,99).')
        result.append(dict(zip(('from','to','factor'),map(float,(lo,hi,f))))); end=hi
    if end!=100: raise ValueError('Pásma musia končiť na 100 %.')
    return result

def coefficient(occupancy,bands=None):
    n = Decimal(str(occupancy))
    if not n.is_finite() or not 0 <= n <= 100:
        raise ValueError('Neplatná obsadenosť.')
    for band in validate_bands(DEFAULT_BANDS if bands is None else bands):
        lo,hi=Decimal(str(band['from'])),Decimal(str(band['to']))
        if lo<=n<hi or n==hi==100: return Decimal(str(band['factor']))
    raise ValueError('Obsadenosť nepokrýva žiadne pásmo.')

def cena(sadzba, zaciatok, koniec, factor=Decimal('1')):
    seconds = Decimal(str((koniec-zaciatok).total_seconds()))
    if not 1800 <= seconds <= 7*86400:
        raise ValueError('Trvanie musí byť 30 minút až 7 dní.')
    return (Decimal(sadzba)*factor*seconds/3600).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)

def validate_interval(start, end, now=None):
    now = now or datetime.now(timezone.utc)
    if not now <= start <= now+timedelta(days=30):
        raise ValueError('Začiatok musí byť teraz až 30 dní vopred.')
    cena(Decimal('1'), start, end)

def create_version(cur, tariff_id, rate, bands=None):
    rate = Decimal(str(rate))
    if not rate.is_finite() or rate <= 0 or rate > Decimal('99999999.99') or rate != rate.quantize(Decimal('.01')):
        raise ValueError('Sadzba musí byť kladná suma v centoch.')
    bands=validate_bands(DEFAULT_BANDS if bands is None else bands)
    cur.execute('INSERT INTO tariff_version(tarifa_id,rate,bands) VALUES(%s,%s,%s) RETURNING id', (tariff_id,rate,json.dumps(bands)))
    return cur.fetchone()['id']
