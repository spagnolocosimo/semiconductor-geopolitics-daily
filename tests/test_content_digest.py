import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from content_digest import valid_link, classify, render, webpage, search_official

CFG={'semiconductor_terms':['semiconductor'], 'policy_terms':['export'], 'max_per_section':8}
class Response:
    def raise_for_status(self): pass
    def json(self): return {'results':[{'title':'Semiconductor export rule','abstract':'export licensing','publication_date':'2026-11-19','html_url':'https://www.federalregister.gov/documents/abc','agencies':[{'name':'BIS'}]}]}
class Session:
    def get(self,*a,**k): return Response()
class ContentTests(unittest.TestCase):
    def test_domains(self):
        self.assertTrue(valid_link('https://www.federalregister.gov/a',['federalregister.gov']))
        self.assertFalse(valid_link('https://www.federalregister.gov.bad.org/a',['federalregister.gov']))
    def test_age_buckets(self):
        base={'title':'Semiconductor export rule','summary':'export restriction','publisher':'Federal Register','kind':'Rule','effective':None}
        rows=[dict(base,url='https://x/a',date='2026-12-09'),dict(base,url='https://x/b',date='2026-12-04'),dict(base,url='https://x/c',date='2026-11-19')]
        buckets=classify(rows,dt.date(2026,12,9),CFG)
        self.assertEqual([len(x) for x in buckets.values()],[1,1,1])
        self.assertIn('Strategic',render(buckets,dt.datetime(2026,12,9,12,tzinfo=dt.timezone.utc),[]))
        self.assertIn('Semiconductor export rule',webpage(buckets,dt.datetime(2026,12,9,12,tzinfo=dt.timezone.utc),[]))
    def test_retrieval_fixture(self):
        rows, errors=search_official(Session(),dt.date(2026,12,9),['semiconductor'],30)
        self.assertEqual(len(rows),1)
        self.assertEqual(errors,[])
if __name__=='__main__': unittest.main()
