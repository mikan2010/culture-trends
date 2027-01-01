"""Enrich new public article titles with small, structured Wikidata lookups.

Only data needed by the dashboard is returned. Descriptions are used in memory
for the existing taxonomy rules; Wikipedia categories and description text are
never returned or copied into the units schema.
"""
from __future__ import annotations

from collections import defaultdict
import re
import time
from typing import Callable
from urllib.parse import quote, urlencode

from . import taxonomy

ENDPOINT = "https://query.wikidata.org/sparql"
TITLE_BATCH = 80  # Keep GET URLs modest while amortizing the 6.5 second gap.
PROPERTY_BATCH = 180

# The property allowlist mirrors the structured facts used by the existing
# credits/features pipeline, plus publisher/label and release identifiers used
# by the snapshot's public props field.
PROPERTY_IDS = (
    "P136", "P921", "P840", "P135", "P1303", "P50", "P110", "P175",
    "P86", "P676", "P800", "P123", "P264", "P577", "P436",
)
TAG_PROPERTIES = {
    "book": ("P136", "P921", "P840", "P135", "P50", "P110"),
    "music": ("P136", "P921", "P175", "P86", "P676"),
    "author": ("P136", "P135"),
    "artist": ("P136", "P1303"),
    "band": ("P136", "P1303"),
}
PROPERTY_DIMENSIONS = {
    "P136": "ジャンル", "P921": "題材", "P840": "舞台", "P135": "作風・潮流",
    "P1303": "楽器・歌唱", "P50": "著者", "P110": "作画・挿絵",
    "P175": "歌手・演奏", "P86": "作曲", "P676": "作詞",
}
WORK_KINDS = {"book", "music"}
PERSON_KINDS = {"author", "artist", "band"}
ROLE_PROPERTIES = {"P50", "P110", "P175", "P86", "P676"}


def _chunks(items: list[str], size: int):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def _request_url(query: str) -> str:
    return ENDPOINT + "?" + urlencode({"query": query, "format": "json"})


def _bindings(get_json: Callable[[str], dict], query: str) -> list[dict]:
    # Calls are serial and separated by the same Wikimedia-friendly interval
    # used by the rest of the project's enrichment code.
    time.sleep(6.5)
    payload = get_json(_request_url(query))
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), dict):
        raise RuntimeError("Wikidata returned an invalid SPARQL response")
    rows = payload["results"].get("bindings")
    if not isinstance(rows, list):
        raise RuntimeError("Wikidata response has no SPARQL bindings")
    return rows


def _value(row: dict, key: str) -> str:
    value = row.get(key)
    return value.get("value", "") if isinstance(value, dict) else ""


def _qid(uri_or_id: str) -> str:
    value = uri_or_id.rsplit("/", 1)[-1]
    return value if re.fullmatch(r"Q[0-9]+", value) else ""


def _title_uri(title: str) -> str:
    return "https://ja.wikipedia.org/wiki/" + quote(
        title.replace(" ", "_"), safe="/:,;+!$&*()'=@~-."
    )


def _resolve_query(titles: list[str]) -> str:
    values = " ".join("<" + _title_uri(title) + ">" for title in titles)
    return """SELECT ?s ?item ?desc ?type ?job ?mb WHERE {
      VALUES ?s { """ + values + """ }
      ?s schema:about ?item .
      OPTIONAL { ?item wdt:P31 ?type . }
      OPTIONAL { ?item wdt:P106 ?job . }
      OPTIONAL { ?item wdt:P434 ?mb . }
      SERVICE wikibase:label {
        bd:serviceParam wikibase:language "ja,en" .
        ?item schema:description ?desc .
      }
    }"""


def _property_query(qids: list[str]) -> str:
    values = " ".join("wd:" + qid for qid in qids)
    predicates = " ".join("wdt:" + prop for prop in PROPERTY_IDS)
    return """SELECT ?item ?prop ?obj ?objLabel WHERE {
      VALUES ?item { """ + values + """ }
      VALUES ?prop { """ + predicates + """ }
      ?item ?prop ?obj .
      SERVICE wikibase:label { bd:serviceParam wikibase:language "ja,en" . }
    }"""


def _decoded_title(sitelink: str) -> str:
    from urllib.parse import unquote
    return unquote(sitelink.rsplit("/wiki/", 1)[-1]).replace("_", " ")


def _clean_label(value: str) -> str:
    if not value or len(value) > 160 or value.startswith("http"):
        return ""
    if re.fullmatch(r"Q[0-9]+", value):
        return ""
    return value


def _add_related(related: dict[str, dict[str, str]], left: str, right: str, role: str):
    if left == right:
        return
    related[left][right] = role
    related[right][left] = role


def enrich(
    titles: list[str],
    get_json: Callable[[str], dict],
    matched: set[str] | None = None,
    existing: dict[str, dict] | None = None,
) -> dict:
    """Return a public snapshot-shaped unit (or None) for every input title.

    ``matched`` is updated only after all requests succeed. It receives every
    title with a Wikidata QID, including entities outside the dashboard's
    selected classes. API/parse failures propagate instead of becoming None.
    """
    if not callable(get_json):
        raise TypeError("get_json must be callable")
    if matched is not None and not hasattr(matched, "update"):
        raise TypeError("matched must be a mutable set-like object")
    if existing is not None and not isinstance(existing, dict):
        raise TypeError("existing must map article titles to snapshot-shaped units")

    requested = list(dict.fromkeys(title for title in titles if isinstance(title, str)))
    result: dict[str, dict | None] = {title: None for title in requested}
    candidates = [title for title in requested if title and not taxonomy.namespace(title)]
    if not candidates:
        return result

    # Query resolution uses only QIDs, type/occupation IDs, and descriptions
    # in memory. None of the description values are retained in the result.
    normalized_input = {title.replace("_", " "): title for title in candidates}
    entities: dict[str, dict] = {}
    for batch in _chunks(candidates, TITLE_BATCH):
        for row in _bindings(get_json, _resolve_query(batch)):
            title = normalized_input.get(_decoded_title(_value(row, "s")))
            qid = _qid(_value(row, "item"))
            if title is None or not qid:
                continue
            entity = entities.setdefault(title, {
                "q": qid, "desc": "", "types": set(), "occupations": set(), "mb": "",
            })
            # A sitelink should resolve to one QID; a mismatch is suspicious
            # API data and should fail loudly rather than pick an arbitrary one.
            if entity["q"] != qid:
                raise RuntimeError("A Wikipedia title resolved to multiple Wikidata items")
            entity["desc"] = entity["desc"] or _value(row, "desc")
            typ = _qid(_value(row, "type"))
            occupation = _qid(_value(row, "job"))
            if typ:
                entity["types"].add(typ)
            if occupation:
                entity["occupations"].add(occupation)
            mb = _value(row, "mb")
            if mb and not entity["mb"]:
                entity["mb"] = mb

    classified: dict[str, dict] = {}
    for title, entity in entities.items():
        sub = taxonomy.classify(
            title,
            entity["desc"],
            ",".join(sorted(entity["types"])),
            ",".join(sorted(entity["occupations"])),
        )
        kind = taxonomy.SUBS.get(sub)
        if kind:
            classified[title] = {**entity, "sub": sub, "k": kind}

    properties: dict[str, dict[str, set[str]]] = {
        entity["q"]: defaultdict(set) for entity in classified.values()
    }
    relation_rows: list[tuple[str, str, str, str]] = []
    qids = sorted({entity["q"] for entity in classified.values()})
    for batch in _chunks(qids, PROPERTY_BATCH):
        for row in _bindings(get_json, _property_query(batch)):
            source_qid = _qid(_value(row, "item"))
            prop = _value(row, "prop").rsplit("/", 1)[-1]
            raw_obj = _value(row, "obj")
            object_qid = _qid(raw_obj)
            label = _clean_label(_value(row, "objLabel"))
            if prop == "P577":
                label = (raw_obj[:4] if raw_obj else "")
            elif prop == "P436" and raw_obj and not label:
                label = raw_obj
            if source_qid not in properties or prop not in PROPERTY_IDS:
                continue
            if label:
                properties[source_qid][prop].add(label)
            if object_qid:
                relation_rows.append((source_qid, prop, object_qid, label))

    by_qid: dict[str, str] = {}
    for title, entity in classified.items():
        by_qid.setdefault(entity["q"], title)

    related: dict[str, dict[str, str]] = defaultdict(dict)
    existing_by_qid: dict[str, str] = {}
    if existing:
        for existing_title, unit in existing.items():
            if isinstance(unit, dict) and re.fullmatch(r"Q[0-9]+", str(unit.get("q", ""))):
                existing_by_qid.setdefault(unit["q"], existing_title)
    for source_qid, prop, object_qid, _label in relation_rows:
        source_title = by_qid.get(source_qid)
        target_title = by_qid.get(object_qid) or existing_by_qid.get(object_qid)
        if not source_title or not target_title or source_title == target_title:
            continue
        source_kind = classified[source_title]["k"]
        target_unit = classified.get(target_title)
        if target_unit is not None:
            target_kind = target_unit["k"]
        elif existing and target_title in existing:
            target_kind = existing[target_title].get("k", "")
        else:
            continue
        if prop in ROLE_PROPERTIES:
            if ((source_kind in WORK_KINDS and target_kind in PERSON_KINDS)
                    or (source_kind in PERSON_KINDS and target_kind in WORK_KINDS)):
                role = PROPERTY_DIMENSIONS[prop]
                related[source_title][target_title] = role
                if target_title in classified:
                    related[target_title][source_title] = role
                elif existing is not None:
                    _merge_related(existing[target_title], source_title, role)
        elif prop == "P800" and source_kind in PERSON_KINDS and target_kind in WORK_KINDS:
            related[source_title][target_title] = "代表作"
            if target_title in classified:
                related[target_title][source_title] = "代表作の記載"
            elif existing is not None:
                _merge_related(existing[target_title], source_title, "代表作の記載")

    for title, entity in classified.items():
        raw_props = properties[entity["q"]]
        props = {
            prop: sorted(values)
            for prop, values in sorted(raw_props.items()) if values
        }
        tags: dict[str, dict[str, str]] = {}
        for prop in TAG_PROPERTIES[entity["k"]]:
            dim = PROPERTY_DIMENSIONS[prop]
            for label in props.get(prop, []):
                tags.setdefault(dim, {})[label] = "Wikidata " + prop
        result[title] = {
            "k": entity["k"],
            "sub": entity["sub"],
            "q": entity["q"],
            "mb": entity["mb"],
            "props": props,
            "tags": tags,
            "related": [[other, related[title][other]] for other in sorted(related[title])],
            "points": [],
        }

    if matched is not None:
        matched.update(entities)
    return result


def _merge_related(unit: dict, title: str, role: str) -> None:
    """Add one reciprocal relation while preserving any existing unit links."""
    links = unit.setdefault("related", [])
    if not any(isinstance(link, (list, tuple)) and len(link) >= 2 and link[0] == title for link in links):
        links.append([title, role])
        links.sort(key=lambda link: (str(link[0]), str(link[1])))
