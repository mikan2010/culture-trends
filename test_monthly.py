"""Mocked, offline tests for monthly refresh logic."""
from __future__ import annotations

import copy
import email.message
import json
import unittest
import urllib.error
import urllib.parse
import urllib.request
from unittest import mock

from src import monthly


class _Response:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self.body = body
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self) -> bytes:
        return self.body


def _ndl_row(month: str, value: int = 1) -> dict:
    return {
        "month": month,
        "total": value * 10,
        "groups": {label: value for label in monthly.NDL_GROUPS.values()},
    }


def _mb_row(month: str, value: int = 1) -> dict:
    groups = {label: value for label, _kind in monthly.MB_GROUPS}
    groups[monthly.MB_OTHER] = value
    return {"month": month, "total": value * len(groups), "groups": groups}


def _snapshot(end_month: str = "2026-11") -> dict:
    target = monthly._target_months(end_month)
    return {
        "other": {"keep": True},
        "months": {
            "ndl": {"months": [_ndl_row(month) for month in target], "retrieved_at": "old-ndl", "credit": "keep-ndl"},
            "musicbrainz": {
                "months": [_mb_row(month) for month in target],
                "retrieved_at": "old-mb",
                "credit": "keep-mb",
                "license": "keep-license",
            },
        },
    }


class MonthlyTests(unittest.TestCase):
    def test_month_window_and_query_definitions(self):
        self.assertEqual(monthly._target_months("2026-11")[0], "2025-10")
        self.assertEqual(monthly._target_months("2026-11")[-1], "2026-11")
        ndl_qs = urllib.parse.parse_qs(urllib.parse.urlsplit(monthly._ndl_url("2026-02")).query)
        self.assertIn('from="2026-02" AND until="2026-02"', ndl_qs["query"][0])
        self.assertEqual(ndl_qs["query"][0].split(" AND ")[0], 'dpid="iss-ndl-opac-national"')
        mb_qs = urllib.parse.parse_qs(urllib.parse.urlsplit(monthly._mb_url("2026-02", "Album")).query)
        self.assertEqual(
            mb_qs["query"][0],
            'country:JP AND date:[2026-02-01 TO 2026-02-28] AND primarytype:"Album"',
        )

    def test_ndl_parser_requires_complete_facet_response(self):
        xml = (
            b'<searchRetrieveResponse xmlns="urn:test">'
            b'<numberOfRecords>12</numberOfRecords>'
            b'<extraResponseData>&lt;lst name="NDC"&gt;'
            b'&lt;int name="0"&gt;3&lt;/int&gt;&lt;int name="9"&gt;4&lt;/int&gt;'
            b'&lt;/lst&gt;</extraResponseData></searchRetrieveResponse>'
        )
        row = monthly._parse_ndl(xml, "2026-02")
        self.assertEqual(row["month"], "2026-02")
        self.assertEqual(row["total"], 12)
        self.assertEqual(row["groups"][monthly.NDL_GROUPS["0"]], 3)
        self.assertEqual(row["groups"][monthly.NDL_GROUPS["9"]], 4)
        self.assertEqual(row["groups"][monthly.NDL_GROUPS["1"]], 0)
        with self.assertRaises(monthly.MonthlyRefreshError):
            monthly._parse_ndl(b'<r><numberOfRecords>12</numberOfRecords></r>', "2026-02")

    def test_cached_window_does_not_call_network_or_mutate(self):
        snapshot = _snapshot()
        before = copy.deepcopy(snapshot)
        with mock.patch("src.monthly._Requester.get", side_effect=AssertionError("unexpected API call")):
            self.assertFalse(monthly.refresh_months(snapshot, "2026-11", "Test/1.0"))
        self.assertEqual(snapshot, before)

    def test_sliding_window_commits_both_sources_together(self):
        snapshot = _snapshot()
        ndl_new = _ndl_row("2026-12", 2)
        mb_new = _mb_row("2026-12", 2)
        with mock.patch("src.monthly._fetch_ndl_month", return_value=ndl_new) as fetch_ndl, \
             mock.patch("src.monthly._fetch_musicbrainz_month", return_value=mb_new) as fetch_mb:
            changed = monthly.refresh_months(snapshot, "2026-12", "Test/1.0")
        self.assertTrue(changed)
        self.assertEqual(fetch_ndl.call_count, 1)
        self.assertEqual(fetch_mb.call_count, 1)
        for source in ("ndl", "musicbrainz"):
            rows = snapshot["months"][source]["months"]
            self.assertEqual(len(rows), 14)
            self.assertEqual(rows[0]["month"], "2025-11")
            self.assertEqual(rows[-1]["month"], "2026-12")
        self.assertEqual(snapshot["months"]["ndl"]["months"][-1], ndl_new)
        self.assertEqual(snapshot["months"]["musicbrainz"]["months"][-1], mb_new)
        self.assertEqual(snapshot["months"]["ndl"]["credit"], "keep-ndl")
        self.assertEqual(snapshot["months"]["musicbrainz"]["license"], "keep-license")

    def test_failure_does_not_partially_commit_month(self):
        snapshot = _snapshot()
        before = copy.deepcopy(snapshot)
        with mock.patch("src.monthly._fetch_ndl_month", return_value=_ndl_row("2026-12", 2)), \
             mock.patch("src.monthly._fetch_musicbrainz_month", side_effect=monthly.MonthlyRefreshError("offline")):
            with self.assertRaises(monthly.MonthlyRefreshError):
                monthly.refresh_months(snapshot, "2026-12", "Test/1.0")
        self.assertEqual(snapshot, before)

    def test_retry_is_serial_and_uses_supplied_user_agent_unchanged(self):
        headers = email.message.Message()
        headers["Retry-After"] = "0"
        error = urllib.error.HTTPError("https://example.invalid", 503, "busy", headers, None)
        with mock.patch("src.monthly.urllib.request.urlopen", side_effect=[error, _Response(b'{"count":7}')]) as open_mock, \
             mock.patch("src.monthly.time.sleep") as sleep_mock:
            requester = monthly._Requester("MyLocalWorkflow/1.2 (caller-selected contact value)")
            self.assertEqual(requester.get("https://example.invalid/count", "application/json"), b'{"count":7}')
        self.assertEqual(open_mock.call_count, 2)
        request = open_mock.call_args_list[1].args[0]
        self.assertIsInstance(request, urllib.request.Request)
        self.assertEqual(request.get_header("User-agent"), "MyLocalWorkflow/1.2 (caller-selected contact value)")
        self.assertGreaterEqual(sleep_mock.call_count, 2)

    def test_musicbrainz_bad_counts_are_rejected(self):
        self.assertEqual(monthly._parse_musicbrainz(b'{"count":0}', "2026-02"), 0)
        for body in (b'{}', b'{"count":null}', b'{"count":-1}', b'not json'):
            with self.subTest(body=body), self.assertRaises(monthly.MonthlyRefreshError):
                monthly._parse_musicbrainz(body, "2026-02")

    def test_independent_refresh_during_outage_and_recovery(self):
        snapshot = _snapshot()
        old_music = copy.deepcopy(snapshot["months"]["musicbrainz"])
        with mock.patch("src.monthly._fetch_ndl_month", return_value=_ndl_row("2026-12")) as ndl, \
             mock.patch("src.monthly._fetch_musicbrainz_month", side_effect=monthly.MonthlyRefreshError("busy")) as music:
            self.assertTrue(monthly.refresh_months(snapshot, "2026-12", "Test/1.0", source="ndl"))
            music.assert_not_called()
            with self.assertRaises(monthly.MonthlyRefreshError):
                monthly.refresh_months(snapshot, "2026-12", "Test/1.0", source="musicbrainz")
            self.assertEqual(snapshot["months"]["musicbrainz"], old_music)
            self.assertEqual(snapshot["months"]["ndl"]["months"][-1]["month"], "2026-12")
            music.side_effect = None
            music.return_value = _mb_row("2026-12")
            self.assertTrue(monthly.refresh_months(snapshot, "2026-12", "Test/1.0", source="musicbrainz"))
            self.assertEqual(snapshot["months"]["musicbrainz"]["months"][-1]["month"], "2026-12")
            self.assertEqual(ndl.call_count, 1)


if __name__ == "__main__":
    unittest.main()
