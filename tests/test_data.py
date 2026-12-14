import io
import unittest
from zipfile import ZipFile

import pandas as pd


class Archives(unittest.TestCase):
    def test_both_time_units_and_optional_header(self):
        from carry.data import parse
        for row in ['open_time,open\n1735689600000,10', '1735689600000000,10']:
            price = parse(row.encode(), 'spot')
            self.assertEqual(price.loc[pd.Timestamp('2025-01-01', tz='UTC')], 10)

    def test_settlement_jitter(self):
        from carry.data import parse
        rate = parse(b'calc_time,funding_interval_hours,last_funding_rate\n1609459200002,8,-0.0001', 'rate')
        self.assertEqual(rate.loc[pd.Timestamp('2021-01-01', tz='UTC')], -0.0001)

    def test_reject_duplicate_settlements(self):
        from carry.data import parse
        with self.assertRaises(ValueError):
            parse(b'1609459200002,8,0.0001\n1609459200000,8,0.0002', 'rate')

    def test_corruption_prevents_extraction(self):
        from carry.data import extract
        archive = io.BytesIO()
        with ZipFile(archive, 'w') as z:
            z.writestr('prices.csv', '1609459200000,10')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            extract(archive.getvalue(), '0' * 64)
