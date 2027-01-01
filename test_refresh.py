"""Offline checks for rolling windows and failure handling."""
import unittest
from datetime import date, timedelta
from unittest.mock import patch, Mock
import build
import refresh


class RollingWindow(unittest.TestCase):
    def test_cutoff(self):
        self.assertEqual(refresh.targets(date(2027,1,5)),(date(2026,12,27),'2026-11'))
        self.assertEqual(refresh.targets(date(2027,1,6)),(date(2027,1,3),'2026-11'))
        self.assertEqual(refresh.targets(date(2027,2,3)),(date(2027,1,31),'2026-12'))

    def test_reject_incomplete_day(self):
        with self.assertRaisesRegex(ValueError,'coverage'):
            refresh.top_day(date(2027,1,3), lambda url: {'items':[dict(year=2027,month=1,day=3,articles=[])]})

    def test_roll_only_unseen(self):
        data=build.read_snapshot()
        seen=build.checked_file('seen.json')
        names=list(data['units'])[:900]
        new='収集テスト用サンプル'
        end=date.fromisoformat(data['dates'][-1])+timedelta(days=7)
        rows=[(t,20000-i) for i,t in enumerate(names+[new])]
        def resolve(titles,get,matched,existing):
            self.assertEqual(titles,[new])
            matched.add(new)
            return {new:None}
        with patch('refresh.top_day',return_value=rows):
            refresh.append_week(data,seen,Mock(),resolve)
            self.assertEqual(data['dates'][-1],end.isoformat())
            self.assertEqual(seen[refresh.fingerprint(new)],[end.isoformat(),True])
            self.assertEqual(data['units'][names[0]]['points'][-1],[83,20000])
            self.assertEqual(data['den'][-1],sum(v for t,v in rows))
            self.assertEqual(data['half']['total'][-1],sum(v for t,v in rows[:500]))
            refresh.append_week(data,seen,Mock(),Mock(side_effect=AssertionError))
        self.assertEqual(len(data['dates']),84)
        self.assertEqual(data['distinct'],len(seen))
        self.assertTrue(all(row[0] in data['dates'] for row in seen.values()))
        build.compute_shares(data)

    def test_interrupted_week_never_written(self):
        data=build.read_snapshot()
        month=min(s['months'][-1]['month'] for s in data['months'].values())
        next_end=date.fromisoformat(data['dates'][-1])+timedelta(days=7)
        with patch('refresh.targets',return_value=(next_end,month)), \
             patch('refresh.top_day',side_effect=TimeoutError('mock timeout')), \
             patch('pathlib.Path.write_bytes') as writer:
            with patch('builtins.print'), self.assertRaisesRegex(RuntimeError,'No complete'):
                refresh.refresh()
            writer.assert_not_called()

    def test_up_to_date_no_api_access(self):
        data=build.read_snapshot()
        month=min(s['months'][-1]['month'] for s in data['months'].values())
        end=date.fromisoformat(data['dates'][-1])
        with patch('refresh.targets',return_value=(end,month)), \
             patch('refresh.Wikimedia.__call__',side_effect=AssertionError), \
             patch('src.monthly._Requester.get',side_effect=AssertionError), \
             patch('pathlib.Path.write_bytes') as writer:
            refresh.refresh()
            writer.assert_not_called()
