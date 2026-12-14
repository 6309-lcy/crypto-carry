"""Binance Vision monthly archives. All timestamps are UTC."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from threading import local
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'data'
RESULTS = ROOT / 'results'
ASSETS = ('BTC', 'ETH')
MONTHS = pd.date_range('2021-01', '2026-01', freq='MS').strftime('%Y-%m')
SOURCES = {'spot': 'spot/monthly/klines', 'perp': 'futures/um/monthly/klines',
           'mark': 'futures/um/monthly/markPriceKlines', 'rate': 'futures/um/monthly/fundingRate'}
_worker = local()


def url(asset, field, month):
    pair = asset + 'USDT'
    folder = f'https://data.binance.vision/data/{SOURCES[field]}/{pair}'
    if field == 'rate':
        return f'{folder}/{pair}-fundingRate-{month}.zip'
    return f'{folder}/1h/{pair}-1h-{month}.zip'


def get(address):
    if not hasattr(_worker, 'session'):
        retry = Retry(total=4, status_forcelist=(429, 500, 502, 503, 504), backoff_factor=0.6)
        _worker.session = requests.Session()
        _worker.session.mount('https://', HTTPAdapter(max_retries=retry))
    response = _worker.session.get(address, timeout=30)
    response.raise_for_status()
    return response.content


def extract(content, digest):
    if sha256(content).hexdigest() != digest:
        raise ValueError('archive checksum mismatch')
    with ZipFile(BytesIO(content)) as archive:
        member, = archive.namelist()
        return archive.read(member)


def parse(content, field):
    raw = pd.read_csv(BytesIO(content), header=None, skiprows=int(not content[:1].isdigit()))
    stamp = raw[0].astype('int64')
    unit = 'us' if stamp.iloc[0] >= 10**15 else 'ms'
    index = pd.DatetimeIndex(pd.to_datetime(stamp, unit=unit, utc=True), name='time')
    if field == 'rate':
        scheduled = index.round('8h')
        if (raw[1] != 8).any() or (abs(index - scheduled) > pd.Timedelta('2min')).any():
            raise ValueError('unexpected funding schedule')
        index = scheduled
    values = raw[2 if field == 'rate' else 1].to_numpy(dtype=float)
    if index.has_duplicates or not index.is_monotonic_increasing or not np.isfinite(values).all():
        raise ValueError(f'invalid observations in {field}')
    if field != 'rate' and (values <= 0).any():
        raise ValueError('invalid opening price')
    return pd.Series(values, index=index, name=field)


def fetch(job):
    asset, field, month, expected = job
    address = url(asset, field, month)
    path = CACHE / f'{asset}-{field}-{month}.zip'
    try:
        digest = expected or get(address + '.CHECKSUM').decode().split()[0]
        content = path.read_bytes() if path.exists() else get(address)
        series = parse(extract(content, digest), field)
        if not path.exists():
            path.write_bytes(content)
        return asset, field, series, (address, digest, len(series))
    except Exception as error:
        raise RuntimeError(f'{address} ({path})') from error


def download():
    CACHE.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    manifest = RESULTS / 'archives.csv'
    pins = pd.read_csv(manifest, index_col='url').sha256.to_dict() if manifest.exists() else {}
    jobs = [(a, f, m, pins.get(url(a, f, m))) for a in ASSETS for f in SOURCES for m in MONTHS]
    chunks = {(a, f): [] for a in ASSETS for f in SOURCES}
    records = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for asset, field, series, record in pool.map(fetch, jobs):
            chunks[asset, field].append(series)
            records.append(record)
            if len(records) % 61 == 0:
                print(f'{len(records)}/{len(jobs)} archives verified', flush=True)
    pd.DataFrame(records, columns=['url', 'sha256', 'rows']).to_csv(manifest, index=False)
    return {a: {f: pd.concat(chunks[a, f], verify_integrity=True) for f in SOURCES} for a in ASSETS}


if __name__ == '__main__':
    for asset, fields in download().items():
        for name, values in fields.items():
            expected = pd.date_range('2021-01-01', '2026-01-01 01:00', tz='UTC',
                                     freq='8h' if name == 'rate' else 'h')
            gaps = expected.difference(values.index)
            print(asset, name, len(gaps), 'missing timestamps', gaps[:15].tolist())
