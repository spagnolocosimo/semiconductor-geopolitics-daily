import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from pipeline import trusted, select, render, make_html

CONFIG = {'keywords':['semiconductor'], 'policy_terms':['export'], 'max_age_days':3, 'max_items':8}

class TestMonitor(unittest.TestCase):
    def test_domain_allowlist(self):
        self.assertTrue(trusted('https://www.federalregister.gov/documents/abc', ['federalregister.gov']))
        self.assertFalse(trusted('https://federalregister.gov.evil.test/a', ['federalregister.gov']))
        self.assertFalse(trusted('http://federalregister.gov/a', ['federalregister.gov']))
        self.assertFalse(trusted('https://evil.test@federalregister.gov/a', ['federalregister.gov']))
    def test_freshness_relevance_and_dedupe(self):
        today = dt.date(2026, 12, 9)
        base = dict(title='Semiconductor export rule', summary='New export rule', url='https://www.federalregister.gov/a', published='2026-12-08', source='Federal Register', kind='Rule', effective=None)
        self.assertEqual(len(select([base, base, dict(base, published='2026-11-01')], today, CONFIG)), 1)
        self.assertEqual(select([dict(base, title='Weather', summary='Rain')], today, CONFIG), [])
    def test_output_has_provenance_and_no_fabricated_impact(self):
        now = dt.datetime(2026,12,9,12,0, tzinfo=dt.timezone.utc)
        row = dict(title='Semiconductor export rule', summary='Agency abstract', url='https://www.federalregister.gov/a', published='2026-12-08', source='US Federal Register', kind='Rule', agency='Agency', effective=None)
        md = render([row], now, [])
        self.assertIn('https://www.federalregister.gov/a', md)
        self.assertIn('Investment relevance:** Not assessed', md)
        self.assertIn('Automated primary-source', md)
        self.assertIn('Semiconductor export rule', make_html([row], now, []))

if __name__ == '__main__':
    unittest.main()
