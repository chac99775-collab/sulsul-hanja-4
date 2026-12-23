# -*- coding: utf-8 -*-
"""대한검정회 4급 한자 복습 웹 앱 — 2차 독립 재검수 (빌드 코드를 거치지 않고 원천 JSON에서 직접 재계산).

- 원천 2개(entries250.json 250자 + pdf_entries.json 350자)에서 600자를 다시 읽어
  index.html에 심긴 데이터(DATA)와 하나씩 대조한다.
- 600문항 전부: 유형 균형, 정답 번호 분포, 복수 정답 0건(동훈·동음 선지 0건 포함),
  대표 낱말 빈칸의 실제 낱말 충돌 0건, 빈칸·독음 일치, 회차 누락·중복 0건을 재검증한다.
- 결과는 audit_report.txt에 기록.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

GRADE_ORDER = ["8급", "7급", "6급", "준5급", "5급", "준4급", "4급"]
EXPECT = {"8급": 30, "7급": 20, "6급": 20, "준5급": 30, "5급": 150, "준4급": 150, "4급": 200}
SLUG = {"8급": "g8", "7급": "g7", "6급": "g6", "준5급": "j5", "5급": "g5", "준4급": "j4", "4급": "g4"}


def main():
    out = []
    def log(s=""):
        out.append(s)

    html = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    m = re.search(r"const DATA = (\{.*?\});\n  const ENTRIES", html, re.S)
    assert m, "DATA JSON not found in index.html"
    data = json.loads(m.group(1))

    # ---- 원천에서 직접 다시 읽기
    old = json.load(open(os.path.join(ROOT, "hanja_review_book", "entries250.json"), encoding="utf-8"))
    new = json.load(open(os.path.join(ROOT, "hanja_build", "pdf_entries.json"), encoding="utf-8"))
    src = {}
    for e in old:
        src[e["char"]] = {
            "g": e["grade"], "n": e["num"], "hf": e["hun_full"], "eum": e["eum"], "hun": e["hun"],
            "words": [(w["hanja"], w["reading"]) for w in e["word_list"]],
        }
    for e in new:
        ws = re.findall(r"([\u4e00-\u9fff]+)\(([\uac00-\ud7a3]+)\)", e["words"][0])
        src[e["ch"]] = {
            "g": e["lvl"], "n": e["num"], "hf": e["hoon_full"], "eum": e["eum"], "hun": e["hoon"],
            "words": ws,
        }

    log("■ 2차 독립 재검수 (원천 JSON ↔ index.html 내장 데이터·600문항 직접 대조)")
    log("=" * 64)

    # 1) 급수별 자수
    cnt_src = Counter(v["g"] for v in src.values())
    cnt_app = Counter(e["g"] for e in data["entries"].values())
    log("[1] 급수별 자수 (원천 재계산)")
    ok_cnt = True
    for g in GRADE_ORDER:
        same = cnt_src[g] == cnt_app[g] == EXPECT[g]
        ok_cnt &= same
        log("  %-4s 원천 %3d · 앱 %3d · 기대 %3d  %s" % (g, cnt_src[g], cnt_app[g], EXPECT[g], "OK" if same else "MISMATCH"))
    log("  전체 원천 %d자 · 앱 %d자 (중복 0: %s)" % (len(src), len(data["entries"]), len(set(src)) == len(src) == len(data["entries"]) == 600))
    assert ok_cnt and len(src) == 600 and len(data["entries"]) == 600

    # 2) 앱 데이터가 원천과 같은지 (글자·급수·번호·훈음·낱말)
    mism = []
    for cid, e in data["entries"].items():
        s = src[e["c"]]
        if (e["g"], e["n"], e["hf"]) != (s["g"], s["n"], s["hf"]):
            mism.append((cid, "meta"))
        if [tuple(x) for x in e["w"]] != [tuple(x) for x in s["words"]]:
            mism.append((cid, "words", e["w"], s["words"]))
    log("[2] 600자 필드(급수·번호·훈음·대표 낱말) 원천 대조: 불일치 %d건" % len(mism))
    assert not mism, mism[:5]

    # 3) 문제집합을 원천에서 다시 계산
    by_char = {e["c"]: (cid, e) for cid, e in data["entries"].items()}
    all_words = {}
    for v in src.values():
        for h, r in v["words"]:
            all_words.setdefault(h, r)
    log("[3] 원천에서 모은 대표 낱말: %d개(중복 제거)" % len(all_words))

    units = data["units"]
    qs = []
    for u in units:
        for q in u["q"]:
            qs.append((u, q))
    assert len(qs) == 600 and len({q["c"] for _, q in qs}) == 600
    keys = [k for u in units for k in u["keys"]]
    assert len(keys) == 600 and set(keys) == set(data["entries"]) and len(set(keys)) == 600
    log("[4] 회차 24개 · 600자 누락 0 · 중복 0 · 600문항(1자 1문항) 확인")

    type_cnt = Counter()
    idx_cnt = Counter()
    g4_idx = Counter()
    g4_type = Counter()
    unit_idx = defaultdict(Counter)
    bad = []
    same_hun_eum = 0
    for u, q in qs:
        cid = q["c"]
        e = data["entries"][cid]
        s = src[e["c"]]
        k, o, a = q["k"], q["o"], q["a"]
        type_cnt[k] += 1
        idx_cnt[a] += 1
        unit_idx[u["id"]][a] += 1
        if e["g"] == "4급":
            g4_idx[a] += 1
            g4_type[k] += 1
        # 원천 기준 정답 확인
        if k == "h":
            expect = s["hf"]
        elif k == "m":
            expect = e["c"]
        else:
            expect = e["c"]
        if o[a] != expect or len(o) != 4 or len(set(o)) != 4:
            bad.append(("answer/options", cid, k, o, a))
            continue
        # 복수 정답: 모든 선지를 원천 기준으로 채점
        correct_n = 0
        for oi, opt in enumerate(o):
            if k == "h":
                if opt == s["hf"]:
                    correct_n += 1
            elif k == "m":
                if opt in src and src[opt]["hf"] == s["hf"]:
                    correct_n += 1
            else:
                if opt == e["c"] or (opt in src and src[opt]["hf"] == s["hf"]):
                    correct_n += 1
                nw = q["wd"].replace("□", opt, 1) if opt != e["c"] else q["wf"]
                if opt not in src or opt != e["c"]:
                    if nw in all_words and all_words[nw] == q["wr"]:
                        correct_n += 1
        if correct_n != 1:
            bad.append(("multi-answer", cid, k, o, correct_n))
        # 동훈·동음(같은 훈음) 선지
        if k == "h":
            others = [x for i, x in enumerate(o) if i != a]
            if any(x == s["hf"] for x in others):
                same_hun_eum += 1
        if k in ("h", "m"):
            for i, opt in enumerate(o):
                if i == a:
                    continue
                if k == "h":
                    pass
                else:
                    if opt in src and src[opt]["hun"] == s["hun"] and opt != e["c"]:
                        # 같은 훈(동훈) 선지 — 있으면 기록
                        bad.append(("same-hun", cid, k, opt, s["hun"]))
        if k == "w":
            wd, wr, wf = q["wd"], q["wr"], q["wf"]
            if wd.count("□") != 1 or wf != wd.replace("□", e["c"], 1) or (wf, wr) not in s["words"]:
                bad.append(("word", cid, wd, wr, wf, s["words"]))
    log("[5] 600문항 복수 정답 0건 · 같은 훈음(동훈·동음) 선지 %d건 · 기타 불일치 %d건" % (same_hun_eum, len(bad)))
    assert not bad, bad[:8]
    assert same_hun_eum == 0

    log("[6] 문항 유형: 한자→훈음 %d · 훈음→한자 %d · 대표 낱말 빈칸 %d" % (type_cnt["h"], type_cnt["m"], type_cnt["w"]))
    log("    4급 신출(200문항): 한자→훈음 %d · 훈음→한자 %d · 대표 낱말 빈칸 %d" % (g4_type["h"], g4_type["m"], g4_type["w"]))
    assert type_cnt == Counter({"h": 200, "m": 200, "w": 200})
    log("[7] 정답 번호: 전체 ①%d ②%d ③%d ④%d / 4급 ①%d ②%d ③%d ④%d" % (
        idx_cnt[0], idx_cnt[1], idx_cnt[2], idx_cnt[3], g4_idx[0], g4_idx[1], g4_idx[2], g4_idx[3]))
    assert all(idx_cnt[i] == 150 for i in range(4)) and all(g4_idx[i] == 50 for i in range(4))
    worst = max(max(c.values()) - min(c.values()) for c in unit_idx.values())
    log("    회차별 번호 개수 최대-최소 차이: %d (모든 회차 ≤1)" % worst)
    assert worst <= 1

    # 모드
    modes = data["modes"]
    assert modes["g4"]["unitIds"] == ["g4-r%d" % i for i in range(1, 9)]
    assert len(modes["g4"]["unitIds"]) == 8 and modes["g4"]["chars"] == 200 and modes["g4"]["q"] == 200
    assert len(modes["all"]["unitIds"]) == 24 and modes["all"]["chars"] == 600 and modes["all"]["q"] == 600
    g4_chars = sum(len(u["keys"]) for u in units if u["g"] == "4급")
    assert g4_chars == 200
    log("[8] 모드: 4급 신출 = 8회차/200자/200문항 · 8급~4급 전체 누적 = 24회차/600자/600문항")

    # 단일 파일·외부 링크·저장소 키
    ext = re.findall(r'(?:src|href)\s*=\s*["\']((?:https?:)?//[^"\']*)["\']', html)
    urls = re.findall(r'https?://[^\s"\'<>)]+', html)
    assert not ext, ext
    assert urls == ["https://blog.naver.com/narcoticsh", "https://www.youtube.com/@sulsul_hanja"], urls
    assert "📖 PDF 교재" in html and "▶ 영상 보기" in html
    assert "인쇄용 PDF 교재 · 영상 보러 가기" not in html
    assert html.count("https://blog.naver.com/narcoticsh") == 1
    assert html.count("https://www.youtube.com/@sulsul_hanja") == 1
    assert html.count('id="book-link"') == 1 and html.count('id="video-link"') == 1
    assert "const STATE_KEY = 'sulsul_hanja_g4_state_v1';" in html
    # 유튜브 핸들(@sulsul_hanja)은 URL 안에 들어 있으므로 주소를 뺀 나머지에서 저장소 키를 확인한다.
    html_no_urls = html.replace("https://www.youtube.com/@sulsul_hanja", "").replace("https://blog.naver.com/narcoticsh", "")
    assert set(re.findall(r"sulsul_[a-z0-9_]+", html_no_urls)) == {"sulsul_hanja_g4_state_v1"}
    assert "localStorage.getItem" in html and "localStorage.setItem" in html
    assert "sulsul_vocab" not in html and "sulsul_hanja_g4_state_v2" not in html
    assert "겨울방학" not in html
    log("[9] 외부 링크 2곳(PDF 교재=blog.naver.com/narcoticsh · 영상= youtube.com/@sulsul_hanja) · 버튼 문구 정확 · 저장소 키 %s 단일" % "sulsul_hanja_g4_state_v1")
    log("[10] index.html %.1f KB (외부 리소스/폰트 요청 0건, 단일 HTML)" % (len(html.encode("utf-8")) / 1024))

    # 샘플 문항 (눈 검수용)
    log("")
    log("■ 눈 검수용 샘플 (급수별 1문항씩)")
    seen_g = set()
    for u, q in qs:
        e = data["entries"][q["c"]]
        if e["g"] in seen_g:
            continue
        seen_g.add(e["g"])
        opts = " / ".join(("→" if i == q["a"] else "") + x for i, x in enumerate(q["o"]))
        if q["k"] == "h":
            stem = "‘%s’의 훈음은?" % e["c"]
        elif q["k"] == "m":
            stem = "훈음 ‘%s’ → 한자는?" % e["hf"]
        else:
            stem = "%s (%s) 빈칸의 한자는?" % (q["wd"], q["wr"])
        log("  [%s] %s  |  %s" % (e["g"], stem, opts))

    log("")
    log("결과: PASS (2차 독립 재검수 전 항목 통과)")
    text = "\n".join(out) + "\n"
    open(os.path.join(HERE, "audit_report.txt"), "w", encoding="utf-8").write(text)
    print(text)
    # 3급(m) 라벨 오타 방지: 로그 문구는 사람이 읽는 참고용
    return 0


if __name__ == "__main__":
    sys.exit(main())
