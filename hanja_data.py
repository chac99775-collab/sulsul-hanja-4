# -*- coding: utf-8 -*-
"""대한검정회 4급 한자 복습 웹 앱 — 원천 데이터 로더/정규화.

두 원천을 하나의 600자 목록으로 합친다.
  1) 8급~5급 (250자)  : ../hanja_review_book/entries250.json  (누적 복습 문제집 PDF 원본)
  2) 준4급·4급 (350자) : ../hanja_build/pdf_entries.json       (롱폼 13~26탄 원본)

급수별 정확한 자수:
  8급 30 · 7급 20 · 6급 20 · 준5급 30 · 5급 150 · 준4급 150 · 4급 200 = 600자
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENTRIES250 = os.path.join(ROOT, "hanja_review_book", "entries250.json")
PDF_ENTRIES = os.path.join(ROOT, "hanja_build", "pdf_entries.json")

GRADE_ORDER = ["8급", "7급", "6급", "준5급", "5급", "준4급", "4급"]
GRADE_SLUG = {"8급": "g8", "7급": "g7", "6급": "g6", "준5급": "j5", "5급": "g5", "준4급": "j4", "4급": "g4"}
GRADE_EXPECTED = {"8급": 30, "7급": 20, "6급": 20, "준5급": 30, "5급": 150, "준4급": 150, "4급": 200}
TOTAL_EXPECTED = sum(GRADE_EXPECTED.values())  # 600

_REF_RE = re.compile(r"^([^\s(]+)\(([^()]+)\)$")
_BUSU_RE = re.compile(r"^부수 ([^\s(]+)\(([^()]+)\) · 총획 (\d+)획$")
_WORD_RE = re.compile(r"([\u4e00-\u9fff]+)\(([\uac00-\ud7a3]+)\)")


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_entries():
    """급수 순서(8급→4급), 번호 순서로 정규화한 600자 목록을 돌려준다."""
    sys.path.insert(0, os.path.join(ROOT, "hanja_review_book"))
    import data as book_data  # noqa: E402  (반의자·유의자 짝 제공)

    old = _load_json(ENTRIES250)   # 8급~5급 250자
    new = _load_json(PDF_ENTRIES)  # 준4급 150 + 4급 200

    by_grade = {g: [] for g in GRADE_ORDER}
    for e in old:
        by_grade[e["grade"]].append(e)
    for e in new:
        by_grade[e["lvl"]].append(e)
    for g in GRADE_ORDER:
        by_grade[g].sort(key=lambda e: e["num"])

    entries = []
    seen_chars = {}
    old_chars = {e["char"] for e in old}
    old_by_char = {e["char"]: e for e in old}

    for g in GRADE_ORDER:
        slug = GRADE_SLUG[g]
        for e in by_grade[g]:
            if "char" in e:  # 8급~5급 (entries250)
                char = e["char"]
                eum = e["eum"]
                hun = e["hun"]
                hun_full = e["hun_full"]
                words = [[w["hanja"], w["reading"]] for w in e["word_list"]]
                bu, buhun, strokes = e["bu"], e["buhun"], e["total_strokes"]
                ban = []
                for c in sorted(book_data.ANTONYM_MAP.get(char, ())):
                    ban.append("%s(%s)" % (c, old_by_char[c]["hun_full"]))
                yu = []
                for c in sorted(book_data.SYNONYM_MAP.get(char, ())):
                    yu.append("%s(%s)" % (c, old_by_char[c]["hun_full"]))
                jjak = []
            else:  # 준4급·4급 (pdf_entries)
                char = e["ch"]
                eum = e["eum"]
                hun = e["hoon"]
                hun_full = e["hoon_full"]
                words = [[h, r] for h, r in _WORD_RE.findall(e["words"][0])]
                m = _BUSU_RE.match(e["busu"])
                assert m, (g, e["num"], char, e["busu"])
                bu, buhun, strokes = m.group(1), m.group(2), int(m.group(3))
                ban = [e["ban"]] if e.get("ban") else []
                yu = [e["yu"]] if e.get("yu") else []
                jjak = [e["jjak"]] if e.get("jjak") else []

            assert char and char not in seen_chars, ("duplicate char", char, seen_chars.get(char), g, e["num"])
            seen_chars[char] = (g, e["num"])
            assert hun_full.startswith(hun + " "), (char, hun_full, hun)
            assert hun_full[len(hun) + 1:].startswith(eum), (char, hun_full, eum)
            assert len(words) == 2, (char, words)
            for h, r in words:
                assert char in h and len(r) == len(h), (char, h, r)
            assert strokes > 0 and bu, (char, bu, strokes)

            entries.append({
                "id": "%s-%d" % (slug, e["num"]),
                "g": g,
                "slug": slug,
                "n": e["num"],
                "c": char,
                "eum": eum,
                "hun": hun,
                "hf": hun_full,
                "w": words,
                "bu": bu,
                "bh": buhun,
                "st": strokes,
                "b": ban,
                "y": yu,
                "j": jjak,
            })

    # 급수별 자수와 전체 자수 확인
    counts = {}
    for g in GRADE_ORDER:
        counts[g] = sum(1 for x in entries if x["g"] == g)
        assert counts[g] == GRADE_EXPECTED[g], (g, counts[g], GRADE_EXPECTED[g])
    assert len(entries) == TOTAL_EXPECTED == 600, len(entries)
    assert len({x["c"] for x in entries}) == 600
    assert len({x["hf"] for x in entries}) == 600, "훈음(훈+음)은 600자 모두 달라야 한다"
    return entries, counts
