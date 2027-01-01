"""Fetch and atomically refresh monthly NDL and MusicBrainz totals.

This module uses only the Python standard library. The supplied User-Agent is
used for MusicBrainz. NDL requests use the application name only.
"""
from __future__ import annotations

import calendar
import datetime as dt
import email.utils
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

NDL_BASE = "https://ndlsearch.ndl.go.jp/api/sru"
MUSICBRAINZ_BASE = "https://musicbrainz.org/ws/2/release/"
MONTH_COUNT = 14
MIN_REQUEST_INTERVAL = 6.5
MAX_ATTEMPTS = 4
NDL_GROUPS = {
    "0": "\u7dcf\u8a18",
    "1": "\u54f2\u5b66",
    "2": "\u6b74\u53f2",
    "3": "\u793e\u4f1a\u79d1\u5b66",
    "4": "\u81ea\u7136\u79d1\u5b66",
    "5": "\u6280\u8853",
    "6": "\u7523\u696d",
    "7": "\u82b8\u8853",
    "8": "\u8a00\u8a9e",
    "9": "\u6587\u5b66",
}
MB_GROUPS = [
    ("\u30a2\u30eb\u30d0\u30e0", "Album"),
    ("\u30b7\u30f3\u30b0\u30eb", "Single"),
    ("EP", "EP"),
]
MB_OTHER = "\u305d\u306e\u4ed6\u30fb\u672a\u5206\u985e"
_MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


class MonthlyRefreshError(RuntimeError):
    """An API response or cached row is incomplete or invalid."""


def _month_number(value: str) -> int:
    match = _MONTH_RE.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("month must use YYYY-MM")
    year, month = int(match.group(1)), int(match.group(2))
    if year < 1:
        raise ValueError("year must be positive")
    return year * 12 + month - 1


def _month_from_number(value: int) -> str:
    year, month_zero = divmod(value, 12)
    return f"{year:04d}-{month_zero + 1:02d}"


def _target_months(end_month: str) -> list[str]:
    end = _month_number(end_month)
    if end < MONTH_COUNT - 1:
        raise ValueError("end_month is too early for a 14-month window")
    return [_month_from_number(end - offset) for offset in range(MONTH_COUNT - 1, -1, -1)]


def _ndl_url(month: str) -> str:
    _month_number(month)
    query = (
        f'dpid="iss-ndl-opac-national" AND mediatype="books" '
        f'AND from="{month}" AND until="{month}"'
    )
    return NDL_BASE + "?" + urllib.parse.urlencode({
        "operation": "searchRetrieve",
        "version": "1.2",
        "query": query,
        "maximumRecords": "1",
    })


def _mb_query(month: str, primary_type: str | None = None) -> str:
    year, month_number = map(int, month.split("-"))
    last = calendar.monthrange(year, month_number)[1]
    start = f"{year:04d}-{month_number:02d}-01"
    end = f"{year:04d}-{month_number:02d}-{last:02d}"
    clauses = ["country:JP", f"date:[{start} TO {end}]"]
    if primary_type:
        clauses.append(f'primarytype:"{primary_type}"')
    return " AND ".join(clauses)


def _mb_url(month: str, primary_type: str | None = None) -> str:
    return MUSICBRAINZ_BASE + "?" + urllib.parse.urlencode({
        "query": _mb_query(month, primary_type),
        "fmt": "json",
        "limit": "1",
    })


def _retry_after(headers: Any) -> float | None:
    if headers is None:
        return None
    value = headers.get("Retry-After")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        try:
            when = email.utils.parsedate_to_datetime(value)
            if when.tzinfo is None:
                when = when.replace(tzinfo=dt.timezone.utc)
            return max(0.0, (when - dt.datetime.now(dt.timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


class _Requester:
    """Sequential HTTP client with per-request pacing and bounded retries."""

    def __init__(self, user_agent: str) -> None:
        if not isinstance(user_agent, str) or not user_agent.strip():
            raise ValueError("user_agent must be a non-empty string")
        self.user_agent = user_agent
        self.last_started: float | None = None

    def get(self, url: str, accept: str) -> bytes:
        last_error: Exception | None = None
        for attempt in range(MAX_ATTEMPTS):
            if self.last_started is not None:
                wait = MIN_REQUEST_INTERVAL - (time.monotonic() - self.last_started)
                if wait > 0:
                    time.sleep(wait)
            self.last_started = time.monotonic()
            request = urllib.request.Request(url, headers={
                "User-Agent": "CultureTrendsBot/1.0 Python/3.12" if url.startswith(NDL_BASE) else self.user_agent,
                "Accept": accept,
            })
            try:
                with urllib.request.urlopen(request, timeout=40) as response:
                    status = getattr(response, "status", 200)
                    if status != 200:
                        raise MonthlyRefreshError(f"HTTP {status} for {url}")
                    return response.read()
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in (429, 500, 502, 503, 504) or attempt + 1 == MAX_ATTEMPTS:
                    break
                wait = _retry_after(exc.headers)
                wait = max(wait or 0, (60 if exc.code == 429 else 20) * 2**attempt)
                print(f"HTTP {exc.code} at {urllib.parse.urlsplit(url).hostname}, waiting {wait:.1f}s",flush=True)
                time.sleep(wait)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt + 1 == MAX_ATTEMPTS:
                    break
                time.sleep(15 * 2**attempt)
        raise MonthlyRefreshError(f"request failed after {MAX_ATTEMPTS} attempts: {url}") from last_error


def _parse_ndl(data: bytes, month: str) -> dict[str, Any]:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise MonthlyRefreshError(f"invalid NDL XML for {month}") from exc

    diagnostics = root.find(".//{*}diagnostics")
    if diagnostics is not None:
        message = " ".join(text.strip() for text in diagnostics.itertext() if text.strip())
        raise MonthlyRefreshError(f"NDL SRU diagnostic for {month}: {message}")

    total_node = root.find(".//{*}numberOfRecords")
    if total_node is None or total_node.text is None:
        raise MonthlyRefreshError(f"NDL response has no numberOfRecords for {month}")
    try:
        total = int(total_node.text)
    except ValueError as exc:
        raise MonthlyRefreshError(f"NDL returned an invalid record count for {month}") from exc
    if total < 0:
        raise MonthlyRefreshError(f"NDL returned a negative record count for {month}")

    extra = root.find(".//{*}extraResponseData")
    raw = html.unescape("".join(extra.itertext())) if extra is not None else ""
    facet = re.search(r'<lst\b(?=[^>]*\bname=["\']NDC["\'])[^>]*>(.*?)</lst>', raw, re.S)
    if facet is None:
        raise MonthlyRefreshError(f"NDL response has no NDC facet for {month}")
    try:
        facet_root = ET.fromstring("<root>" + facet.group(1) + "</root>")
    except ET.ParseError as exc:
        raise MonthlyRefreshError(f"invalid NDC facet XML for {month}") from exc

    groups = {label: 0 for label in NDL_GROUPS.values()}
    for node in facet_root.findall("./int"):
        code = node.get("name")
        if code not in NDL_GROUPS:
            continue
        try:
            value = int(node.text or "")
        except ValueError as exc:
            raise MonthlyRefreshError(f"invalid NDC count for {month}, class {code}") from exc
        if value < 0:
            raise MonthlyRefreshError(f"negative NDC count for {month}, class {code}")
        groups[NDL_GROUPS[code]] = value
    return {"month": month, "total": total, "groups": groups}


def _parse_musicbrainz(data: bytes, month: str) -> int:
    try:
        payload = json.loads(data)
        count = payload["count"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise MonthlyRefreshError(f"invalid MusicBrainz count response for {month}") from exc
    if type(count) is not int or count < 0:
        raise MonthlyRefreshError(f"invalid MusicBrainz count for {month}")
    return count


def _fetch_ndl_month(month: str, requester: _Requester) -> dict[str, Any]:
    body = requester.get(_ndl_url(month), "application/xml,text/xml,*/*")
    return _parse_ndl(body, month)


def _fetch_musicbrainz_month(month: str, requester: _Requester) -> dict[str, Any]:
    total = _parse_musicbrainz(requester.get(_mb_url(month), "application/json"), month)
    groups: dict[str, int] = {}
    for label, primary_type in MB_GROUPS:
        groups[label] = _parse_musicbrainz(
            requester.get(_mb_url(month, primary_type), "application/json"), month
        )
    remainder = total - sum(groups.values())
    if remainder < 0:
        raise MonthlyRefreshError(f"MusicBrainz subtype counts exceed total for {month}")
    groups[MB_OTHER] = remainder
    return {"month": month, "total": total, "groups": groups}


def _valid_row(row: Any, month: str, expected_groups: set[str]) -> bool:
    if not isinstance(row, dict) or row.get("month") != month:
        return False
    total = row.get("total")
    groups = row.get("groups")
    if type(total) is not int or total < 0 or not isinstance(groups, dict):
        return False
    if set(groups) != expected_groups:
        return False
    return all(type(value) is int and value >= 0 for value in groups.values())


def _index_rows(container: Any, expected_groups: set[str], source: str) -> dict[str, dict[str, Any]]:
    if not isinstance(container, dict) or not isinstance(container.get("months"), list):
        raise MonthlyRefreshError(f"snapshot months.{source}.months must be a list")
    indexed: dict[str, dict[str, Any]] = {}
    for row in container["months"]:
        if not isinstance(row, dict):
            raise MonthlyRefreshError(f"snapshot months.{source} contains a non-object row")
        month = row.get("month")
        _month_number(month)
        if month in indexed:
            raise MonthlyRefreshError(f"snapshot months.{source} has duplicate month {month}")
        if _valid_row(row, month, expected_groups):
            indexed[month] = dict(row)
    return indexed


def refresh_months(snapshot: dict, end_month: str, user_agent: str) -> bool:
    """Keep the latest 14 complete months for NDL and MusicBrainz in ``snapshot``.

    Requests are sequential. A month is committed for both sources only after
    both monthly rows validate; if any request or response fails, the snapshot
    remains unchanged and an exception is raised.
    """
    targets = _target_months(end_month)
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot must be a dictionary")
    month_data = snapshot.get("months")
    if not isinstance(month_data, dict):
        raise MonthlyRefreshError("snapshot must contain a months dictionary")
    if "ndl" not in month_data or "musicbrainz" not in month_data:
        raise MonthlyRefreshError("snapshot months must contain ndl and musicbrainz")

    ndl_old = month_data["ndl"]
    mb_old = month_data["musicbrainz"]
    ndl_index = _index_rows(ndl_old, set(NDL_GROUPS.values()), "ndl")
    mb_index = _index_rows(mb_old, {label for label, _ in MB_GROUPS} | {MB_OTHER}, "musicbrainz")
    requester = _Requester(user_agent)

    ndl_rows: list[dict[str, Any]] = []
    mb_rows: list[dict[str, Any]] = []
    for month in targets:
        ndl_row = ndl_index.get(month)
        mb_row = mb_index.get(month)
        if ndl_row is None:
            ndl_row = _fetch_ndl_month(month, requester)
            if not _valid_row(ndl_row, month, set(NDL_GROUPS.values())):
                raise MonthlyRefreshError(f"incomplete NDL data for {month}")
        if mb_row is None:
            mb_row = _fetch_musicbrainz_month(month, requester)
            if not _valid_row(mb_row, month, {label for label, _ in MB_GROUPS} | {MB_OTHER}):
                raise MonthlyRefreshError(f"incomplete MusicBrainz data for {month}")
        ndl_rows.append(dict(ndl_row))
        mb_rows.append(dict(mb_row))

    changed = ndl_old["months"] != ndl_rows or mb_old["months"] != mb_rows
    if not changed:
        return False

    retrieved_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    ndl_new = dict(ndl_old)
    mb_new = dict(mb_old)
    ndl_new["months"] = ndl_rows
    mb_new["months"] = mb_rows
    ndl_new["retrieved_at"] = retrieved_at
    mb_new["retrieved_at"] = retrieved_at
    month_data["ndl"] = ndl_new
    month_data["musicbrainz"] = mb_new
    return True
