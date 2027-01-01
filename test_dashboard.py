"""Offline checks for the published snapshot and generated HTML. Run with python -B -m unittest."""
import base64
import hashlib
import json
import re
from refresh import fingerprint
import unittest

import build
from src import metrics


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (build.ROOT/'docs/index.html').read_bytes()
        cls.html = cls.page.decode('utf-8')
        cls.d = json.loads(cls.html.split('const D=',1)[1].split(';\n',1)[0])

    def test_rebuild(self):
        self.assertEqual(self.page, build.render())

    def test_no_automatic_requests(self):
        self.assertIn("connect-src 'none'", self.html)
        self.assertNotRegex(self.html, r'(?i)<(?:iframe|object|audio|video|img)\b|<script\s+src|@import|url\((?!#)|\bfetch\(|sendBeacon\(')
        self.assertEqual(self.html.count('<script>'),1)
        body = self.html.split('<script>',1)[1].split('</script>',1)[0]
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-"+digest+"'", self.html)

    def test_provenance(self):
        self.assertEqual(set(self.d), set(build.read_snapshot()) - {'half'} | {'cut','bad','groups','sources','context'})
        self.assertEqual(set(self.d['history']), {'analog','mb_history'})
        for name in ['NDLサーチAPI','CC BY 4.0','出典：日本レコード協会',
                     'CC BY-NC-SA 3.0','Wikimedia Analytics API','CC0']:
            self.assertIn(name,self.html)
        for u in self.d['units'].values():
            self.assertEqual(set(u),set('k sub q mb props tags related points values freq'.split()))
            for labels in u['tags'].values():
                for evidence in labels.values():
                    self.assertNotIn('「',evidence)

    def test_population(self):
        d = self.d
        self.assertEqual(len(d['dates']),84)
        seen=build.checked_file('seen.json')
        self.assertEqual(len(seen),d['distinct'])
        self.assertEqual(sum(pair[1] for pair in seen.values()),d['mapped'])
        self.assertGreater(len(d['units']),0)
        for key,(day,linked) in seen.items():
            self.assertRegex(key,r'^[0-9a-f]{32}$')
            self.assertIn(day,d['dates'])
            self.assertIs(type(linked),bool)
        for title,u in d['units'].items():
            self.assertEqual(seen[fingerprint(title)][0],d['dates'][u['points'][-1][0]])
        self.assertTrue(all(900<=v<=1100 for v in d['rows']))
        self.assertTrue(all(0<e<=r for r,e in zip(d['rows'],d['eligible'])))
        self.assertEqual(sum(g['count'] for g in d['groups'].values()),len(d['units']))
        self.assertEqual(sorted(metrics.anomaly(d['floors'])[1]),d['bad'])

    def test_weeks_and_boundaries(self):
        d = self.d
        for key,g in d['groups'].items():
            daily = [0]*84
            for u in d['units'].values():
                if u['k']==key:
                    for day,views in u['points']:
                        daily[day]+=views
            def pct(days):
                return 100*sum(daily[i] for i in days)/sum(d['den'][i] for i in days)
            for w,r in enumerate(g['weeks']):
                self.assertAlmostEqual(pct(range(7*w,7*w+7)),r['after'],places=5)
            for mode in ('safe','events'):
                excluded = set(d['bad']) if mode=='safe' else set()
                used = []
                for e in g[mode]:
                    i=e['i']
                    before,after=metrics.paired(i,excluded)
                    self.assertTrue(all(abs(i-j)>=7 for j in used))
                    self.assertGreaterEqual(len(before),4)
                    self.assertFalse(excluded.intersection(before+after))
                    self.assertAlmostEqual(e['diff'],pct(after)-pct(before),places=5)
                    used.append(i)
        self.assertTrue(all(len(g['safe'])<=6 for g in d['groups'].values()))

    def test_interval(self):
        m=self.d['months']
        from src.monthly import _target_months
        for source in m.values():
            self.assertEqual([r['month'] for r in source['months']],_target_months(source['months'][-1]['month']))
            self.assertEqual(len(source['months']),14)
            self.assertTrue(all(row['total']>0 for row in source['months']))

    def test_missing_and_zero(self):
        h = self.d['history']
        analog = {r['year']:r['total'] for r in h['analog']['years']}
        self.assertEqual([y for y,v in analog.items() if v is None],[1943,1944,1945])
        self.assertEqual((analog[2009],analog[2025]),(102,3378))
        mb = {r['year']:r['total'] for r in h['mb_history']['years']}
        self.assertEqual(mb[1945],0)
        self.assertEqual(sum(x is not None for x in mb.values()),31)


if __name__ == '__main__':
    unittest.main()
