"""Mock-only tests for the incremental Wikidata enrichment helper."""
from __future__ import annotations

import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import call, patch

from src.enrich import enrich


def binding(value: str, kind: str = "uri") -> dict:
    return {"type": kind, "value": value}


def item_row(title: str, qid: str, *, types=(), jobs=(), desc="") -> list[dict]:
    rows = []
    type_values = list(types) or [""]
    job_values = list(jobs) or [""]
    for type_id in type_values:
        for job_id in job_values:
            row = {
                "s": binding("https://ja.wikipedia.org/wiki/" + title.replace(" ", "_")),
                "item": binding("http://www.wikidata.org/entity/" + qid),
            }
            if type_id:
                row["type"] = binding("http://www.wikidata.org/entity/" + type_id)
            if job_id:
                row["job"] = binding("http://www.wikidata.org/entity/" + job_id)
            if desc:
                row["desc"] = binding(desc, "literal")
            rows.append(row)
    return rows


def property_row(source: str, prop: str, obj: str, label: str = "", *, obj_kind="uri") -> dict:
    row = {
        "item": binding("http://www.wikidata.org/entity/" + source),
        "prop": binding("http://www.wikidata.org/prop/direct/" + prop),
        "obj": binding(obj, obj_kind),
    }
    if label:
        row["objLabel"] = binding(label, "literal")
    return row


class EnrichTests(unittest.TestCase):
    def test_shapes_units_and_marks_out_of_scope_qids(self):
        item_rows = (
            item_row("New Book", "Q100", types=("Q571",))
            + item_row("New Author", "Q200", types=("Q5",), desc="novelist")
            + item_row("New Film", "Q300", types=("Q11424",))
        )
        prop_rows = [
            property_row("Q100", "P136", "http://www.wikidata.org/entity/Q900", "Mystery"),
            property_row("Q100", "P50", "http://www.wikidata.org/entity/Q200", "New Author"),
        ]

        def get_json(url):
            parsed = urlparse(url)
            self.assertEqual(parsed.scheme, "https")
            self.assertEqual(parsed.netloc, "query.wikidata.org")
            params = parse_qs(parsed.query)
            self.assertEqual(params.get("format"), ["json"])
            query = params["query"][0]
            return {"results": {"bindings": item_rows if "schema:about" in query else prop_rows}}

        matched = set()
        with patch("src.enrich.time.sleep") as sleep:
            result = enrich(["New Book", "New Author", "New Film", "メインページ"], get_json, matched=matched)

        self.assertEqual(set(result), {"New Book", "New Author", "New Film", "メインページ"})
        self.assertIsNone(result["New Film"])
        self.assertIsNone(result["メインページ"])
        book = result["New Book"]
        self.assertEqual(set(book), {"k", "sub", "q", "mb", "props", "tags", "related", "points"})
        self.assertEqual((book["k"], book["sub"], book["q"], book["points"]), ("book", "小説・その他の本", "Q100", []))
        self.assertEqual(book["props"]["P136"], ["Mystery"])
        self.assertEqual(book["tags"]["ジャンル"]["Mystery"], "Wikidata P136")
        self.assertEqual(book["related"], [["New Author", "著者"]])
        self.assertEqual(result["New Author"]["related"], [["New Book", "著者"]])
        self.assertEqual(matched, {"New Book", "New Author", "New Film"})
        self.assertNotIn("novelist", str(result).casefold())
        self.assertNotIn("description", str(result).casefold())
        self.assertEqual(sleep.call_count, 2)

    def test_existing_units_receive_reciprocal_relation(self):
        item_rows = item_row("New Book", "Q100", types=("Q571",))
        prop_rows = [property_row("Q100", "P50", "http://www.wikidata.org/entity/Q200", "Old Author")]
        existing = {
            "Old Author": {
                "k": "author", "sub": "作家・詩人など", "q": "Q200", "mb": "",
                "props": {}, "tags": {}, "related": [], "points": [],
            }
        }

        def get_json(url):
            query = parse_qs(urlparse(url).query)["query"][0]
            return {"results": {"bindings": item_rows if "schema:about" in query else prop_rows}}

        with patch("src.enrich.time.sleep"):
            new_units = enrich(["New Book"], get_json, existing=existing)
        self.assertEqual(new_units["New Book"]["related"], [["Old Author", "著者"]])
        self.assertEqual(existing["Old Author"]["related"], [["New Book", "著者"]])

    def test_api_error_is_not_converted_to_unclassified(self):
        with patch("src.enrich.time.sleep"):
            with self.assertRaises(RuntimeError):
                enrich(["New Book"], lambda url: {"error": {"code": "bad-query"}})

    def test_sitelink_title_matching_preserves_case(self):
        rows = item_row("case-sensitive title", "Q100", types=("Q571",))

        def get_json(url):
            return {"results": {"bindings": rows}}

        with patch("src.enrich.time.sleep"):
            result = enrich(["Case-Sensitive Title"], get_json)
        self.assertIsNone(result["Case-Sensitive Title"])

    def test_batches_titles_and_sleeps_only_between_calls(self):
        titles = [f"Article {i}" for i in range(81)]
        calls = []

        def get_json(url):
            calls.append(url)
            return {"results": {"bindings": []}}

        with patch("src.enrich.time.sleep") as sleep:
            result = enrich(titles, get_json)
        self.assertEqual(len(result), 81)
        self.assertEqual(set(result.values()), {None})
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(sleep.call_args_list, [call(6.5), call(6.5)])

    def test_empty_or_namespace_only_input_makes_no_request(self):
        calls = []
        with patch("src.enrich.time.sleep"):
            result = enrich(["メインページ", "Category:Music"], lambda url: calls.append(url))
        self.assertEqual(result, {"メインページ": None, "Category:Music": None})
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
