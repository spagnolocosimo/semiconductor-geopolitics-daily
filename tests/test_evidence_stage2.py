import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from evidence_stage2 import official, build, markdown

class EvidenceTests(unittest.TestCase):
    def test_domains(self):
        self.assertTrue(official('https://www.federalregister.gov/documents/abc'))
        for bad in ['http://www.federalregister.gov/a', 'https://www.federalregister.gov.evil.org/a', 'https://evil.org/a']:
            self.assertFalse(official(bad))
    def test_normalization_and_deduplication(self):
        item = {'title': 'Chip export rule', 'url': 'https://www.federalregister.gov/a', 'published': '2026-12-09', 'summary': '<b>Scope</b>', 'effective': None}
        ledger = build({'as_of':'2026-12-09T08:00:00+01:00','items':[item,item,dict(item,url='https://evil.org/a')]})
        self.assertEqual(ledger['accepted_primary_links'], 1)
        self.assertEqual(ledger['records'][0]['summary'], 'Scope')
        self.assertEqual(ledger['records'][0]['independent_corroboration'], 'not_checked')
        self.assertIn('Not approved for publication', markdown(ledger))
    def test_invalid_payload_fails(self):
        with self.assertRaises(ValueError): build({'items': []})
        with self.assertRaises(ValueError): build({'as_of':'2026-12-09T08:00:00+01:00','items':'bad'})

if __name__ == '__main__': unittest.main()
