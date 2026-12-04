"""M4: immutable tariff versions and exact elapsed-time pricing."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

def coefficient(occupancy):
    n = Decimal(str(occupancy))
    if not n.is_finite() or not 0 <= n <= 100:
        raise ValueError('Neplatná obsadenosť.')
    return Decimal('0.9') if n < 30 else Decimal('1') if n < 70 else Decimal('1.25') if n < 90 else Decimal('1.5')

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

def create_version(cur, tariff_id, rate):
    rate = Decimal(str(rate))
    if not rate.is_finite() or rate <= 0 or rate > Decimal('99999999.99') or rate != rate.quantize(Decimal('.01')):
        raise ValueError('Sadzba musí byť kladná suma v centoch.')
    cur.execute('INSERT INTO tariff_version(tarifa_id,rate) VALUES(%s,%s) RETURNING id', (tariff_id,rate))
    return cur.fetchone()['id']
