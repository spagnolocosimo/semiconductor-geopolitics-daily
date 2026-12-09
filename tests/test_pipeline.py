import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from pipeline import trusted, fetch_federal_register, select, render, make_html

CONFIG = {'keywords':['semiconductor'], 'policy_terms':['export'], 'max_age_days':3, 'max_items':8}
class Response:
    def __init__(self, data): self.data = data
    def raise_for_status(self): pass
    def json(self): return self.data
class Session:
    def __init__(self, data): self.data = data
    def get(self, *args, **kwargs): return Response(self.data)
class TestMonitor(unittest.TestCase):
    def test_domain_allowlist(self):
        self.assertTrue(trusted('https://www.federalregister.gov/a', ['federalregister.gov']))
        self.assertFalse(trusted('https://federalregister.gov.evil.org/a', ['federalregister.gov']))
        self.assertFalse(trusted('http://federalregister.gov/a', ['federalregister.gov']))
    def test_freshness_relevance_and_dedupe(self):
        today = dt.date(2026, 12, 9)
        row = dict(title='Semiconductor export rule', summary='Export restrictions', url='https://www.federalregister.gov/a', published='2026-12-08', source='US Federal Register', kind='Rule', effective=None)
        self.assertEqual(len(select([row,row,dict(row,published='2025-01-01')],today,CONFIG)),1)
    def test_api_retrieval(self):
        row={'title':'Semiconductor export rule','abstract':'Export restriction','html_url':'https://www.federalregister.gov/a','publication_date':'2026-12-09','agencies':[{'name':'BIS'}]}
        self.assertEqual(len(fetch_federal_register(Session({'results':[row]}),dt.date(2026,12,9),3)),1)
    def test_invalid_api_fails_closed(self):
        with self.assertRaises(RuntimeError):
            fetch_federal_register(Session({'error':'Invalid query'}),dt.date(2026,12,9),3)
    def test_output_has_provenance_and_no_fabricated_impact(self):
        now = dt.datetime(2026,12,9,12,0,tzinfo=dt.timezone.utc)
        row=dict(title='Semiconductor export rule', summary='Agency abstract',url='https://www.federalregister.gov/a',published='2026-12-08',source='US Federal Register',kind='Rule',agency='BIS',effective=None)
        md=render([row],now,[])
        self.assertIn('Investment relevance:** Not assessed',md)
        self.assertIn('Automated primary-source',md)
        self.assertIn('Semiconductor export rule',make_html([row],now,[]))
        self.assertIn('latest.md',make_html([],now,[]))
if __name__=='__main__': unittest.main()
