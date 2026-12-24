# -*- coding: utf-8 -*-
"""대한검정회 4급 한자 복습 퀴즈 — 독립 웹페이지(GitHub Pages) 생성기.

`hanja_data.load_entries()`로 8급~5급(250자) + 준4급·4급(350자) = 600자를 합친 뒤
  - 4급 신출(200자 · 8회차) / 8급~4급 전체 누적(600자 · 24회차) 두 모드의 회차(unit)
  - 회차마다 한자 1자당 1문항(600문항) 4지선다 퀴즈
    · 한자 → 훈음 (h) / 훈음 → 한자 (m) / 대표 낱말 빈칸 (w) 세 유형을 200문항씩 균등 배치
    · 정답 번호(①②③④)는 전체 150문항씩·4급 모드 50문항씩·회차 안에서도 고르게 배치
  - 선지: 같은 음(동음) → 모양 비슷 → 같은 급수·같은 부수 → 같은 급수 → 전체 순으로 뽑고,
    같은 훈음(동훈·동음) 한자는 절대 넣지 않으며, 대표 낱말 빈칸은 다른 글자를 넣었을 때
    실제 낱말이 되는 선지(예: 市長 vs 市場)를 자동 제외한다.
`web_src.html` 템플릿에 데이터를 심어 `web_hanja_g4/index.html` 한 파일로 내보낸다.

실행:  python3 web_hanja_g4/build_web.py
"""
import json
import os
import random
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import hanja_data  # noqa: E402

sys.path.insert(0, os.path.join(hanja_data.ROOT, "hanja_review_book"))
import data as book_data  # noqa: E402  (SIMILAR_MAP: 모양이 비슷한 한자)

# 홈 하단 2단 링크 주소. KMONG_URL 은 승인 후 주소를 채우면 구매 버튼이 자동으로 표시된다(빈 값이면 숨김).
BLOG_URL = "https://blog.naver.com/narcoticsh"
BLOG_LABEL = "📖 PDF 학습 자료실"
VIDEO_URL = "https://www.youtube.com/@sulsul_hanja"
VIDEO_LABEL = "▶ 영상 보기"
KMONG_URL = "https://kmong.com/@술술풀리는한자"
KMONG_LABEL = "🛒 PDF 교재 구매"

STATE_KEY = "sulsul_hanja_g4_state_v1"

GRADE_ORDER = hanja_data.GRADE_ORDER
GRADE_SLUG = hanja_data.GRADE_SLUG
GRADE_COUNTS = hanja_data.GRADE_EXPECTED  # 8급30·7급20·6급20·준5급30·5급150·준4급150·4급200

UNIT_SIZE = 25          # 150자·200자 급수는 25자씩 회차로 나눈다 (30자 이하 급수는 급수 전체가 1회차)
TYPE_CYCLE = ("h", "m", "w")   # 한자→훈음 / 훈음→한자 / 대표 낱말 빈칸
SEED = "sulsul-hanja-g4-20261223"


# ------------------------------------------------------------------ 회차
def build_units(entries):
    by_grade = {g: [e for e in entries if e["g"] == g] for g in GRADE_ORDER}
    units = []
    for g in GRADE_ORDER:
        lst = by_grade[g]
        if len(lst) <= 30:
            chunks = [lst]
        else:
            chunks = [lst[i:i + UNIT_SIZE] for i in range(0, len(lst), UNIT_SIZE)]
        for k, chunk in enumerate(chunks, 1):
            units.append({
                "id": "%s-r%d" % (GRADE_SLUG[g], k),
                "g": g, "slug": GRADE_SLUG[g], "k": k, "rounds": len(chunks),
                "label": "%s %d회차" % (g, k),
                "sub": "%d~%d번 · %d자" % (chunk[0]["n"], chunk[-1]["n"], len(chunk)),
                "keys": [e["id"] for e in chunk],
            })
    return units


# ------------------------------------------------------------------ 퀴즈
def _shuffled(rng, seq):
    out = list(seq)
    rng.shuffle(out)
    return out


def build_questions(entries, units):
    by_id = {e["id"]: e for e in entries}
    order_idx = {e["id"]: i for i, e in enumerate(entries)}
    unit_of = {}
    for u in units:
        for k in u["keys"]:
            unit_of[k] = u["id"]

    # 데이터 전체 낱말(600자 × 2개, 중복 제거) — 대표 낱말 빈칸의 복수 정답 검사용
    all_words = {}
    for e in entries:
        for h, r in e["w"]:
            all_words.setdefault(h, r)

    eum_groups = defaultdict(list)
    grade_groups = defaultdict(list)
    grade_bu_groups = defaultdict(list)
    for e in entries:
        eum_groups[e["eum"]].append(e)
        grade_groups[e["g"]].append(e)
        grade_bu_groups[(e["g"], e["bu"])].append(e)

    similar_map = book_data.SIMILAR_MAP

    def make_question(e, k, rng):
        """한자 1자에 대한 4지선다 문항 하나(선지 순서·정답 번호 제외)."""
        blank = None
        if k == "w":
            # 대표 낱말 2개 중 하나를 골라 목표 한자 자리를 빈칸(□)으로 바꾼다.
            w_hanja, w_reading = _shuffled(rng, e["w"])[0]
            pos = w_hanja.index(e["c"])
            assert w_hanja.count(e["c"]) == 1, (e["c"], w_hanja)
            blank = {
                "h": w_hanja[:pos] + "□" + w_hanja[pos + 1:],
                "r": w_reading,
                "f": w_hanja,
            }
            assert len(blank["h"]) == len(w_hanja)

        def valid(d):
            if d["id"] == e["id"]:
                return False
            if d["hf"] == e["hf"]:          # 같은 훈음 = 또 하나의 정답 → 절대 제외
                return False
            if k == "h" and d["hun"] == e["hun"]:   # 같은 훈(동훈)도 제외
                return False
            if k == "m" and d["hun"] == e["hun"]:   # 훈음→한자도 같은 훈(동훈)은 제외
                return False
            if k == "w":
                if d["c"] in blank["f"]:    # 낱말 안의 다른 글자(예: 場을 빼고 場을 또 넣기) 제외
                    return False
                wrong_word = blank["h"].replace("□", d["c"], 1)
                if wrong_word in all_words:  # 다른 글자로도 실제 낱말이 되면 복수 정답 → 제외
                    return False
            return True

        # 그럴듯한 선지 우선순위: 같은 음 → (한자 고르기) 모양 비슷 → 같은 급수·같은 부수
        #                          → 같은 급수 → 다른 급수(누적 풀)
        tiers = []
        tiers.append(_shuffled(rng, eum_groups[e["eum"]]))
        if k in ("m", "w"):
            sim_chars = similar_map.get(e["c"], set())
            sim = [x for x in entries if x["c"] in sim_chars]
            tiers.append(_shuffled(rng, sim))
        tiers.append(_shuffled(rng, grade_bu_groups[(e["g"], e["bu"])]))
        tiers.append(_shuffled(rng, grade_groups[e["g"]]))
        tiers.append(_shuffled(rng, entries))

        picked = []
        picked_ids = set()
        for tier in tiers:
            for d in tier:
                if len(picked) >= 3:
                    break
                if d["id"] in picked_ids or not valid(d):
                    continue
                picked.append(d)
                picked_ids.add(d["id"])
            if len(picked) >= 3:
                break
        assert len(picked) == 3, (e["id"], k)

        if k == "h":   # 한자 → 훈음: 선지는 훈음 문자열
            correct_text = e["hf"]
            distractor_texts = [d["hf"] for d in picked]
        else:          # 훈음 → 한자 / 대표 낱말 빈칸: 선지는 한자 글자
            correct_text = e["c"]
            distractor_texts = [d["c"] for d in picked]

        opts = distractor_texts + [correct_text]
        assert len(set(opts)) == 4, (e["id"], opts)

        q = {"k": k, "c": e["id"], "o": opts, "correct_text": correct_text}
        if blank is not None:
            q["wd"] = blank["h"]
            q["wr"] = blank["r"]
            q["wf"] = blank["f"]
        return q

    questions = []
    for idx, e in enumerate(entries):
        k = TYPE_CYCLE[idx % 3]
        rng = random.Random("%s|%s" % (SEED, e["id"]))
        q = make_question(e, k, rng)
        q["u"] = unit_of[e["id"]]
        q["i"] = idx  # 누적 순서
        questions.append(q)

    # ---- 정답 번호(①②③④) 고르게 배치 ---------------------------------
    # 전체(600)·4급 모드(200)·유형별(200) 모두 정확히 4등분되도록, 회차 안에서도
    # 번호별 개수가 1 이하로만 차이 나게 결정적으로 배치한다.
    gcount = [0, 0, 0, 0]
    ucount = defaultdict(lambda: [0, 0, 0, 0])
    tcount = defaultdict(lambda: [0, 0, 0, 0])

    def assign(pos_override=None):
        for q in questions:
            if pos_override and q["c"] in pos_override:
                p = pos_override[q["c"]]
            else:
                u, t = q["u"], q["k"]
                p = sorted(range(4), key=lambda x: (gcount[x], ucount[u][x], tcount[t][x]))[0]
            q["a"] = p
            gcount[p] += 1
            ucount[q["u"]][p] += 1
            tcount[q["k"]][p] += 1

    assign()

    # 유형별 분포까지 정확히 맞추기 위해, 유형 안에서 번호를 맞바꿔도 되는 경우(같은 유형·
    # 서로 다른 회차)를 찾아 국소 교환한다. (회차별 균형은 유지)
    def improve():
        changed = True
        while changed:
            changed = False
            for t in ("h", "m", "w"):
                tt = [q for q in questions if q["k"] == t]
                tc = [0, 0, 0, 0]
                for q in tt:
                    tc[q["a"]] += 1
                if max(tc) - min(tc) <= 0:
                    continue
                hi = tc.index(max(tc))
                lo = tc.index(min(tc))
                # 회차 균형을 깨지 않는 교환 상대를 찾는다
                done_swap = False
                for q1 in tt:
                    if q1["a"] != hi:
                        continue
                    for q2 in tt:
                        if q2["a"] != lo or q2["u"] == q1["u"]:
                            continue
                        u1, u2 = ucount[q1["u"]], ucount[q2["u"]]
                        if u1[lo] + 1 - u1[hi] > 1 or u2[hi] + 1 - u2[lo] > 1:
                            continue
                        q1["a"], q2["a"] = q2["a"], q1["a"]
                        u1[hi] -= 1; u1[lo] += 1
                        u2[lo] -= 1; u2[hi] += 1
                        gcount[hi] -= 1; gcount[lo] += 1  # 전체는 그대로
                        changed = done_swap = True
                        break
                    if done_swap:
                        break
                if done_swap:
                    break
    improve()

    # ---- 문항을 회차별로 묶는다 (정답 번호 순서에 맞춰 선지 재배열) ----
    q_by_unit = defaultdict(list)
    for q in questions:
        q_by_unit[q["u"]].append(q)
    unit_q = {}
    for u in units:
        out = []
        for q in q_by_unit[u["id"]]:
            opts = [o for o in q["o"] if o != q["correct_text"]]
            assert len(opts) == 3
            final = opts[: q["a"]] + [q["correct_text"]] + opts[q["a"]:]
            assert len(final) == 4 and final[q["a"]] == q["correct_text"]
            item = {"k": q["k"], "c": q["c"], "o": final, "a": q["a"]}
            if "wd" in q:
                item["wd"], item["wr"], item["wf"] = q["wd"], q["wr"], q["wf"]
            out.append(item)
        unit_q[u["id"]] = out

    return questions, unit_q


# ------------------------------------------------------------------ 데이터 묶음
def build_data():
    entries, grade_counts = hanja_data.load_entries()
    units = build_units(entries)
    questions, unit_q = build_questions(entries, units)

    by_id = {e["id"]: e for e in entries}
    ent_out = {}
    for e in entries:
        d = {
            "c": e["c"], "g": e["g"], "n": e["n"], "hf": e["hf"],
            "w": e["w"], "bu": e["bu"], "bh": e["bh"], "st": e["st"],
        }
        if e["b"]:
            d["b"] = e["b"]
        if e["y"]:
            d["y"] = e["y"]
        if e["j"]:
            d["j"] = e["j"]
        ent_out[e["id"]] = d

    units_out = []
    for u in units:
        units_out.append({
            "id": u["id"], "g": u["g"], "slug": u["slug"], "k": u["k"], "rounds": u["rounds"],
            "label": u["label"], "sub": u["sub"], "keys": u["keys"], "q": unit_q[u["id"]],
        })

    g4_units = [u["id"] for u in units if u["g"] == "4급"]
    all_units = [u["id"] for u in units]

    grades_out = []
    for g in GRADE_ORDER:
        gu = [u for u in units if u["g"] == g]
        grades_out.append({
            "g": g, "slug": GRADE_SLUG[g], "n": grade_counts[g],
            "rounds": len(gu), "from": by_id[gu[0]["keys"][0]]["n"],
            "to": by_id[gu[-1]["keys"][-1]]["n"],
            "unit_ids": [u["id"] for u in gu],
        })

    data = {
        "grades": grades_out,
        "order": [e["id"] for e in entries],
        "entries": ent_out,
        "units": units_out,
        "modes": {
            "g4": {"key": "g4", "label": "4급 신출", "countLabel": "200자",
                   "chars": 200, "q": 200, "unitIds": g4_units, "rounds": 8,
                   "heroSub": "4급 신출 200자 · 8회차로 완주"},
            "all": {"key": "all", "label": "8급~4급 전체 누적", "countLabel": "600자",
                    "chars": 600, "q": 600, "unitIds": all_units, "rounds": 24,
                    "heroSub": "8급~4급 600자 · 24회차로 완주"},
        },
    }
    return data, questions


# ------------------------------------------------------------------ 검증
def verify(data, questions):
    entries = data["entries"]
    order = data["order"]
    units = data["units"]
    report = {}

    # 1) 급수별 자수 / 전체 자수
    counts = {g["g"]: g["n"] for g in data["grades"]}
    assert counts == GRADE_COUNTS, counts
    assert sum(counts.values()) == 600 and len(entries) == 600 and len(order) == 600
    assert len(set(order)) == 600
    assert set(order) == set(entries)
    assert all(e["c"] for e in entries.values())
    assert len({e["c"] for e in entries.values()}) == 600, "한자 중복"
    assert len({e["hf"] for e in entries.values()}) == 600, "훈음 중복"
    report["grade_counts"] = counts
    report["total"] = sum(counts.values())

    # 2) 회차: 600자를 한 번씩, 빠짐·중복 없이
    seen = []
    for u in units:
        for k in u["keys"]:
            seen.append(k)
        assert len(u["q"]) == len(u["keys"]), (u["id"], len(u["q"]), len(u["keys"]))
    assert sorted(seen) == sorted(order) and len(seen) == 600, "회차 누락/중복"
    assert len(units) == 24
    assert [u["id"] for u in units if u["g"] == "4급"] == ["g4-r%d" % i for i in range(1, 9)]
    g4_units = [u for u in units if u["g"] == "4급"]
    assert sum(len(u["keys"]) for u in g4_units) == 200
    report["units"] = [(u["id"], len(u["keys"])) for u in units]

    # 3) 문항: 한자 1자당 1문항, 중복/누락 없음
    all_words = {}
    for e in entries.values():
        for h, r in e["w"]:
            all_words.setdefault(h, r)
    by_char = {e["c"]: (cid, e) for cid, e in entries.items()}
    qs = []
    for u in units:
        for q in u["q"]:
            qs.append((u["id"], q))
    assert len(qs) == 600
    assert len({q["c"] for _, q in qs}) == 600 and {q["c"] for _, q in qs} == set(entries)
    report["questions"] = len(qs)

    type_counts = {"h": 0, "m": 0, "w": 0}
    idx_counts = [0, 0, 0, 0]
    g4_idx_counts = [0, 0, 0, 0]
    unit_idx = {}
    type_idx = {"h": [0, 0, 0, 0], "m": [0, 0, 0, 0], "w": [0, 0, 0, 0]}
    g4_types = {"h": 0, "m": 0, "w": 0}
    problems = []

    for uid, q in qs:
        cid = q["c"]
        e = entries[cid]
        k = q["k"]
        opts = q["o"]
        a = q["a"]
        type_counts[k] += 1
        idx_counts[a] += 1
        type_idx[k][a] += 1
        unit_idx.setdefault(uid, [0, 0, 0, 0])[a] += 1
        if e["g"] == "4급":
            g4_idx_counts[a] += 1
            g4_types[k] += 1
        if not (len(opts) == 4 and len(set(opts)) == 4 and 0 <= a <= 3):
            problems.append(("options", uid, cid, opts, a))
            continue
        if opts[a] != (e["hf"] if k == "h" else e["c"]):
            problems.append(("answer", uid, cid, k, opts[a]))
            continue

        # 복수 정답 검증: 나머지 선지 중에서도 정답이 되는 것이 하나라도 있으면 탈락
        extra = 0
        for i, o in enumerate(opts):
            if i == a:
                continue
            if k == "h":
                # 선지(훈음 문자열)가 목표 한자와 같은 훈음이면 정답이 둘 → 탈락
                if o == e["hf"]:
                    extra += 1
            elif k == "m":
                if o in by_char and by_char[o][1]["hf"] == e["hf"]:
                    extra += 1
            else:  # w
                if o == e["c"]:
                    extra += 1
                    continue
                if o in by_char:
                    de = by_char[o][1]
                    if de["hf"] == e["hf"]:
                        extra += 1
                    nw = q["wd"].replace("□", o, 1)
                    if nw in all_words:
                        extra += 1
        if extra:
            problems.append(("multi-answer", uid, cid, k, opts))
        # 동훈·동음(같은 훈음) 선지 금지 — 목표와 같은 훈음 문자열이 다른 자리에 있으면 탈락
        if k == "h" and opts.count(e["hf"]) != 1:
            problems.append(("same-hun-eum", uid, cid, opts))
        # 대표 낱말 빈칸: 빈칸 위치·독음 확인
        if k == "w":
            if e["c"] not in q["wf"] or len(q["wd"]) != len(q["wf"]):
                problems.append(("word", uid, cid, q.get("wd"), q.get("wf")))
            elif q["wd"].replace("□", e["c"], 1) != q["wf"]:
                problems.append(("word-char", uid, cid, q["wf"]))

    assert not problems, problems[:10]

    # 4) 유형 균형: 전체 200/200/200, 4급 모드 66~67씩
    assert type_counts == {"h": 200, "m": 200, "w": 200}, type_counts
    assert max(g4_types.values()) - min(g4_types.values()) <= 1, g4_types

    # 5) 정답 번호 균형: 전체 각 150, 4급 모드 각 50, 유형별 각 50, 회차별 차이 ≤1
    assert idx_counts == [150, 150, 150, 150], idx_counts
    assert g4_idx_counts == [50, 50, 50, 50], g4_idx_counts
    assert all(v == [50, 50, 50, 50] for v in type_idx.values()), type_idx
    for uid, c in unit_idx.items():
        assert max(c) - min(c) <= 1, (uid, c)

    report["type_counts"] = type_counts
    report["g4_type_counts"] = g4_types
    report["answer_index_counts"] = idx_counts
    report["g4_answer_index_counts"] = g4_idx_counts
    report["type_answer_index_counts"] = type_idx
    report["unit_answer_index_counts"] = unit_idx
    report["mode_units"] = {k: len(v["unitIds"]) for k, v in data["modes"].items()}
    return report


# ------------------------------------------------------------------ 메인
def main():
    data, questions = build_data()
    report = verify(data, questions)

    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    data_json = data_json.replace("</", "<\\/")

    src_path = os.path.join(HERE, "web_src.html")
    with open(src_path, "r", encoding="utf-8") as f:
        html = f.read()
    assert "__DATA_JSON__" in html
    assert html.count("__BLOG_URL__") == 1, html.count("__BLOG_URL__")
    assert html.count("__VIDEO_URL__") == 1, html.count("__VIDEO_URL__")
    assert html.count("__KMONG_URL__") == 1, html.count("__KMONG_URL__")
    html = (html.replace("__DATA_JSON__", data_json)
                .replace("__BLOG_URL__", BLOG_URL)
                .replace("__VIDEO_URL__", VIDEO_URL)
                .replace("__KMONG_URL__", KMONG_URL))

    assert "__DATA_JSON__" not in html and "__BLOG_URL__" not in html and "__VIDEO_URL__" not in html and "__KMONG_URL__" not in html
    # 외부 링크/리소스는 홈 하단 2단 링크(블로그·유튜브·크몽)만 허용한다.
    ext = re.findall(r'(?:src|href)\s*=\s*["\']((?:https?:)?//[^"\']*)["\']', html)
    bad = [u for u in ext if u not in (BLOG_URL, VIDEO_URL, KMONG_URL)]
    assert not bad, bad
    urls = re.findall(r'https?://[^\s"\'<>)]+', html)
    assert urls == [BLOG_URL, VIDEO_URL, KMONG_URL], urls
    assert html.count(KMONG_URL) == 1, html.count(KMONG_URL)
    assert html.count(BLOG_URL) == 1, html.count(BLOG_URL)
    assert html.count(VIDEO_URL) == 1, html.count(VIDEO_URL)
    assert BLOG_LABEL in html and VIDEO_LABEL in html and KMONG_LABEL in html
    assert ("href=\"' + BLOG_URL + '\" target=\"_blank\" rel=\"noopener noreferrer\">" + BLOG_LABEL) in html, "블로그 버튼 문구/속성 불일치"
    assert ("href=\"' + VIDEO_URL + '\" target=\"_blank\" rel=\"noopener noreferrer\">" + VIDEO_LABEL) in html, "영상 버튼 문구/속성 불일치"
    assert ("id=\"kmong-link\"" in html) and ('rel=\"noopener noreferrer\">' + KMONG_LABEL) in html, "크몽 버튼 문구/속성 불일치"
    assert ("const BLOG_URL = '" + BLOG_URL + "';") in html, "BLOG_URL 상수 불일치"
    assert ("const VIDEO_URL = '" + VIDEO_URL + "';") in html, "VIDEO_URL 상수 불일치"
    assert ("const KMONG_URL = '" + KMONG_URL + "';") in html, "KMONG_URL 상수 불일치"

    out_path = os.path.join(HERE, "index.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    # 검수 요약 파일
    lines = []
    lines.append("대한검정회 4급 한자 복습 웹 앱 — 빌드·데이터 무결성 검증")
    lines.append("=" * 62)
    lines.append("[급수별 자수]")
    for g in GRADE_ORDER:
        lines.append("  %-4s %3d자" % (g, report["grade_counts"][g]))
    lines.append("  전체 %d자 (8급~4급 누적, 중복 0)" % report["total"])
    lines.append("")
    lines.append("[모드]")
    for k, v in data["modes"].items():
        lines.append("  %s: %s — %d자 / %d회차 / %d문항" % (k, v["label"], v["chars"], v["rounds"], v["q"]))
    lines.append("")
    lines.append("[회차 구성]")
    for u in data["units"]:
        lines.append("  %-6s %-10s %-16s %2d자  문항 %2d" % (u["id"], u["label"], u["sub"], len(u["keys"]), len(u["q"])))
    lines.append("")
    lines.append("[문항 유형] 한자→훈음 %d · 훈음→한자 %d · 대표 낱말 빈칸 %d (전체 600)" % (
        report["type_counts"]["h"], report["type_counts"]["m"], report["type_counts"]["w"]))
    lines.append("  4급 모드(200문항): 한자→훈음 %d · 훈음→한자 %d · 대표 낱말 빈칸 %d" % (
        report["g4_type_counts"]["h"], report["g4_type_counts"]["m"], report["g4_type_counts"]["w"]))
    lines.append("")
    lines.append("[정답 번호 분포]")
    lines.append("  전체 600문항: ①%d ②%d ③%d ④%d" % tuple(report["answer_index_counts"]))
    lines.append("  4급 신출 200문항: ①%d ②%d ③%d ④%d" % tuple(report["g4_answer_index_counts"]))
    for t, name in (("h", "한자→훈음"), ("m", "훈음→한자"), ("w", "대표 낱말 빈칸")):
        lines.append("  %s 200문항: ①%d ②%d ③%d ④%d" % ((name,) + tuple(report["type_answer_index_counts"][t])))
    worst = max(max(c) - min(c) for c in report["unit_answer_index_counts"].values())
    lines.append("  회차별(20~30문항) 번호 개수 최대 차이: %d" % worst)
    lines.append("")
    lines.append("[무결성] 중복/누락 0 · 복수 정답 0 · 같은 훈음(동훈·동음) 선지 0 · 대표 낱말 빈칸 복수 정답 0")
    lines.append("")
    lines.append("[홈 하단 2단 링크 · 표준 레이아웃]")
    lines.append("  윗줄   %s  → %s" % (BLOG_LABEL, BLOG_URL))
    lines.append("  아랫줄 %s  → %s" % (VIDEO_LABEL, VIDEO_URL))
    lines.append("  아랫줄 %s  → %s" % (KMONG_LABEL, KMONG_URL or "(빈 값 · 승인 후 입력 시 자동 표시, 지금은 숨김)"))
    lines.append("  target=\"_blank\" rel=\"noopener noreferrer\" · 외부 리소스 요청 0건")
    lines.append("[출력] %s (%.1f KB)" % (out_path, os.path.getsize(out_path) / 1024))
    with open(os.path.join(HERE, "build_report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
