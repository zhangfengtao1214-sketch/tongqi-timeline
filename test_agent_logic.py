# -*- coding: utf-8 -*-
"""Local tests for Tongqi Timeline agent logic (no uagents needed).

Run: python3 test_agent_logic.py
"""
import agent as A

CASES = [
    # (query, expected_year_or_None, must_contain)
    ("公元前1754年，中国和世界各在发生什么？", -1754, ["汉谟拉比", "二里头", "对照"]),
    ("前1754", -1754, ["汉谟拉比"]),
    ("221 BC", -221, ["Qin", "China"]),
    ("公元前221年", -221, ["秦始皇"]),
    ("-221", -221, ["Qin"]),
    ("618年", 618, ["唐", "伊斯兰"]),
    ("618 AD", 618, ["Tang"]),
    ("公元618年", 618, ["唐立国"]),
    ("孔子", -551, ["孔子", "轴心"]),
    ("Confucius", -551, ["Confucius", "Axial"]),
    ("金字塔", -2560, ["胡夫", "良渚"]),
    ("汉谟拉比", -1754, ["法典"]),
    ("秦统一", -221, ["秦统一"]),
    ("30万年前", -297974, ["智人"]),
    ("1840年", 1840, ["鸦片战争", "清"]),
    ("1000年", 1000, ["宋", "最近的节点"]),       # non-node year -> period fallback
    ("公元前800年", -800, ["西周", "新亚述"]),     # non-node BC year
    ("hello there", None, ["Tongqi Timeline", "Examples"]),
    ("随便聊聊天气", None, ["同期年表", "示例问法"]),
    ("明天见", None, ["示例问法"]),               # single-char keyword guard
]

def main():
    passed = failed = 0
    for query, exp_year, needles in CASES:
        year = A.parse_year(query)
        if year is None:
            year = A.match_keyword(query)
        answer = A.answer_query(query)
        ok = (year == exp_year) and all(n in answer for n in needles)
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        else:
            failed += 1
        print("[%s] %r -> year=%s (expected %s)" % (status, query, year, exp_year))
        if not ok:
            print("  missing:", [n for n in needles if n not in answer])
            print("  answer head:", answer[:200].replace("\n", " / "))

    # structural checks
    assert len(A.EVENTS) >= 35, len(A.EVENTS)
    assert len(A.CN_PERIODS) == 21 and len(A.WD_PERIODS) == 21
    years = [e["y"] for e in A.EVENTS]
    assert years == sorted(years), "events must be chronological"
    for e in A.EVENTS:
        for k in ("t", "cn", "cnD", "wd", "wdD", "x", "t_en", "cn_en", "wd_en", "x_en"):
            assert e.get(k), (e["y"], k)
    # every year in range lands in a period on both sides
    for y in range(-300000, 2027, 997):
        assert A.find_period(A.CN_PERIODS, y)
        assert A.find_period(A.WD_PERIODS, y)
        assert 0.0 <= A.log_position(y) <= 1.0
    # link carries UTM + year
    link = A.timeline_link(-1754)
    assert "year=-1754" in link and "utm_source=asi1" in link and "utm_medium=agent" in link
    # LLM comment is optional and must not break answers when absent
    assert A.llm_comment(-1754, "zh") is None  # no ASI1_API_KEY locally
    print("\nstructural checks: PASS (events=%d)" % len(A.EVENTS))
    print("result: %d passed, %d failed" % (passed, failed))
    raise SystemExit(1 if failed else 0)

if __name__ == "__main__":
    main()
