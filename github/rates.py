"""Build the public exchange-rate file from the Bank of Russia XML data."""
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen
import json
import time
import xml.etree.ElementTree as ET

BASE = 'https://www.cbr.ru/scripts/'
CODES = ('USD', 'EUR', 'GBP', 'KZT', 'GEL', 'CNY', 'TRY')
TODAY = datetime.now(timezone(timedelta(hours=3))).date()
START = date(2025, 1, 1)


def read(path):
    for attempt in range(3):
        try:
            with urlopen(BASE + path, timeout=15) as response:
                if not response.geturl().startswith(BASE):
                    raise ValueError('Unexpected data source')
                data = ET.fromstring(response.read(3000000))
                if data.tag != 'ValCurs':
                    raise ValueError('Invalid CBR format')
                return data
        except (OSError, ValueError, ET.ParseError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def date_of(row):
    return datetime.strptime(row.attrib['Date'], '%d.%m.%Y').date()


def rate(row):
    n = int(row.findtext('Nominal'))
    v = Decimal(row.findtext('Value').replace(',', '.'))
    if n < 1 or not v.is_finite() or v <= 0:
        raise ValueError('Invalid currency')
    return [n, format(v, 'f')]


def daily(dt):
    raw = read('XML_daily.asp?date_req=' + dt.strftime('%d/%m/%Y'))
    day = date_of(raw)
    items = {x.findtext('CharCode'): x for x in raw.findall('Valute')}
    if day > dt or not all(code in items for code in CODES):
        raise ValueError('Invalid daily report')
    return day, items


def build():
    current, items = daily(TODAY)
    first, initial = daily(START)
    table = {first.isoformat(): {c: rate(initial[c]) for c in CODES}}
    for code in CODES:
        ident = items[code].attrib['ID']
        time.sleep(1)
        records = read('XML_dynamic.asp?date_req1=' + START.strftime('%d/%m/%Y')
                       + '&date_req2=' + TODAY.strftime('%d/%m/%Y') + '&VAL_NM_RQ=' + ident)
        if records.get('ID') != ident or not records.findall('Record'):
            raise ValueError('Missing history for ' + code)
        for row in records.findall('Record'):
            day = date_of(row)
            if START <= day <= current:
                table.setdefault(day.isoformat(), {})[code] = rate(row)
    if any(len(rates) != len(CODES) for rates in table.values()):
        raise ValueError('Incomplete history')
    if table.get(current.isoformat()) != {c: rate(items[c]) for c in CODES}:
        raise ValueError('Daily rate mismatch')
    return {'from': START.isoformat(), 'through': TODAY.isoformat(), 'table': table}


if __name__ == '__main__':
    data = build()
    Path(__file__).with_name('rates.json').write_text(
        json.dumps(data, sort_keys=True, separators=(',', ':')), encoding='utf-8')
    print('Verified CBR rates through', data['through'], len(data['table']), 'dates')
