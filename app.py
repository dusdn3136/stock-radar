"""주식 레이더 — 실행: ./실행하기.command (또는 streamlit run app.py)"""
from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
try:  # Streamlit Cloud: Secrets → 환경변수
    for _k, _v in st.secrets.items():
        if isinstance(_v, str):
            os.environ.setdefault(_k, _v)
except Exception:
    pass

import data_sources as ds  # noqa: E402
import market_calendar as mc  # noqa: E402
import signals as sg  # noqa: E402
import ui  # noqa: E402

KST = ZoneInfo("Asia/Seoul")
st.set_page_config(page_title="주식 레이더", page_icon="📈", layout="centered", initial_sidebar_state="collapsed")
st.markdown(ui.CSS, unsafe_allow_html=True)
html = lambda s: st.markdown(s, unsafe_allow_html=True)  # noqa: E731

THEMES = json.loads((HERE / "themes.json").read_text(encoding="utf-8"))
NAMES = {"005930": "삼성전자", "000660": "SK하이닉스", "277810": "레인보우로보틱스", "454910": "두산로보틱스",
         "012450": "한화에어로스페이스", "079550": "LIG넥스원", "064350": "현대로템", "329180": "HD현대중공업",
         "042660": "한화오션", "010140": "삼성중공업", "034020": "두산에너빌리티", "373220": "LG에너지솔루션",
         "247540": "에코프로비엠", "086520": "에코프로", "207940": "삼성바이오로직스", "068270": "셀트리온",
         "028050": "삼성E&A"}
WATCH_FILE = HERE / "watchlist.txt"


def theme_of(code: str) -> str:
    return ", ".join(t for t, codes in THEMES.items() if code in codes)


@st.cache_data(ttl=3600, show_spinner=False)
def get_daily(code: str) -> pd.DataFrame:
    return ds.daily(code)


@st.cache_data(ttl=120, show_spinner=False)
def get_rank() -> pd.DataFrame:
    return ds.kis_volume_rank()


@st.cache_data(ttl=86400, show_spinner=False)
def get_sector(code: str) -> str:
    try:
        return ds.kis_sector(code)
    except Exception:
        return ""


@st.cache_data(ttl=60, show_spinner=False)
def get_quote(sym: str):
    try:
        return ds.yf_quote(sym)
    except Exception:
        return None


@st.cache_data(ttl=60, show_spinner=False)
def get_intraday(sym: str) -> list[float]:
    try:
        d = ds.yf_intraday(sym)
        return d["Close"].dropna().tolist() if len(d) else []
    except Exception:
        return []


html(ui.top(datetime.now(KST)))
tab_home, tab_scan, tab_lead, tab_cal, tab_look = st.tabs(["오늘 시장", "신호", "주도주", "달력", "되돌아보기"])

# ---------------- 오늘 시장 ----------------
with tab_home:
    @st.fragment(run_every=60)
    def live_panel():
        items = [("나스닥100 선물", "NQ=F", False), ("S&P500 선물", "ES=F", False),
                 ("코스피", "^KS11", False), ("원/달러", "KRW=X", True)]
        qs = {s: get_quote(s) for _, s, _ in items}
        html("<div class='r-grid'>" + "".join(
            ui.quote_card(n, qs[s], get_intraday(s), inv) for n, s, inv in items) + "</div>")
        night = None
        if ds.kis_ready():
            try:
                night = ds.kis_night_futures()
            except Exception:
                night = None
        nq = qs["NQ=F"]["chg_pct"] if qs["NQ=F"] else None
        msg, col = mc.futures_comment(nq, night["chg_pct"] if night else None)
        html(ui.call(msg, col, f"선물은 약 10분 지연 · 1분마다 갱신 · {datetime.now(KST):%H:%M} 기준"))

    live_panel()
    html("<div class='r-h'>다가오는 일정</div>")
    today = date.today().isoformat()
    up = [e for e in mc.EVENTS if e[0] >= today and e[5] >= 2][:5]
    html("".join(ui.event(d, t, c, title, imp, note) for d, t, c, title, kind, imp, note in up))

# ---------------- 신호 ----------------
with tab_scan:
    html("<div class='r-h'>바닥 매수 · 매도 신호</div>")
    st.caption("장 마감(15:30) 후 한 번 돌리는 걸 추천해요. 매수는 조건 3개, 매도는 2개 이상이면 떠요.")
    default = WATCH_FILE.read_text(encoding="utf-8") if WATCH_FILE.exists() else "028050\n005930\n000660"
    with st.expander("관심 종목 편집", expanded=False):
        codes_txt = st.text_area("종목 코드 (한 줄에 하나)", default, height=110, label_visibility="collapsed")
        use_rank = st.toggle("거래량 상위 30종목도 같이 보기", value=ds.kis_ready(), disabled=not ds.kis_ready())
        only_high = st.toggle(f"신고가 {sg.NEAR_HIGH_PCT:.0f}% 안쪽만", value=False)
    if st.button("스캔 시작", type="primary"):
        try:
            WATCH_FILE.write_text(codes_txt, encoding="utf-8")
        except Exception:
            pass
        codes = [c.strip() for c in codes_txt.splitlines() if c.strip()]
        names = dict(NAMES)
        if use_rank and ds.kis_ready():
            try:
                rk = get_rank()
                names.update(zip(rk.code, rk.name))
                codes += [c for c in rk.code if c not in codes]
            except Exception as e:
                st.warning(f"거래량 순위를 못 받았어요: {e}")
        res, bar = [], st.progress(0.0)
        for n, code in enumerate(codes):
            bar.progress((n + 1) / len(codes), text=f"{names.get(code, code)} 분석 중")
            try:
                res.append((code, sg.analyze(get_daily(code))))
            except Exception:
                continue
        bar.empty()
        if only_high:
            res = [r for r in res if r[1]["near_high"]]
        order = {"바닥 매수 신호": 0, "매도 신호": 1, "관찰": 2, "주의": 3}
        res.sort(key=lambda r: (order.get(r[1]["verdict"], 9), r[1]["gap_to_high_pct"]))
        nb = sum(r[1]["verdict"] == "바닥 매수 신호" for r in res)
        ns = sum(r[1]["verdict"] == "매도 신호" for r in res)
        html(ui.kpi([("분석 종목", str(len(res))), ("바닥 매수", str(nb)), ("매도", str(ns))]))
        html("".join(ui.signal_card(c, names.get(c, ""), theme_of(c), a) for c, a in res)
             or ui.empty("조건에 맞는 종목이 없어요."))
        st.caption("신호는 참고용이에요. 매수하면 손절 기준을 꼭 같이 지켜주세요.")

# ---------------- 주도주 ----------------
with tab_lead:
    html("<div class='r-h'>오늘의 주도주</div>")
    st.caption("거래량 상위 중 +5% 넘게 오른 종목을 테마·업종별로 묶어요.")
    if not ds.kis_ready():
        html(ui.empty("한국투자증권 API 키를 넣으면 켜져요. (Secrets에 KIS_APP_KEY, KIS_APP_SECRET)"))
    elif st.button("주도주 불러오기", type="primary"):
        try:
            rk = get_rank()
            lead = rk[rk.chg_pct >= 5].copy()
            if lead.empty:
                html(ui.empty("지금은 거래량 상위 중 5% 넘게 오른 종목이 없어요."))
            else:
                lead["grp"] = [theme_of(c) or get_sector(c) or "기타" for c in lead.code]
                groups = sorted(lead.groupby("grp"), key=lambda g: -g[1].chg_pct.mean())
                html(ui.kpi([("주도주", f"{len(lead)}개"), ("섹터", f"{len(groups)}개"),
                             ("1등", f"+{lead.chg_pct.max():.1f}%")]))
                html("".join(ui.sector_block(g, sub.sort_values("chg_pct", ascending=False).to_dict("records"))
                             for g, sub in groups))
        except Exception as e:
            st.error(f"불러오기 실패: {e}")

# ---------------- 달력 ----------------
with tab_cal:
    html("<div class='r-h'>증시 달력</div>")
    st.caption("한국시간 기준 · 미국 지표는 보통 밤 22:30, FOMC는 새벽 04:00")
    flt = st.segmented_control("보기", ["전체", "미국", "한국", "중요만"], default="전체", label_visibility="collapsed")
    evs = [e for e in mc.EVENTS if e[0] >= date.today().isoformat()]
    if flt == "미국":
        evs = [e for e in evs if e[2] == "US"]
    elif flt == "한국":
        evs = [e for e in evs if e[2] == "KR"]
    elif flt == "중요만":
        evs = [e for e in evs if e[5] >= 3]
    html("".join(ui.event(d, t, c, title, imp, note) for d, t, c, title, kind, imp, note in evs))

    html("<div class='r-h'>지표 나오면 해석해 보기</div>")
    opts = [e for e in mc.EVENTS if e[0] >= date.today().isoformat() and e[4] in mc.INTERP]
    pick = st.selectbox("일정", opts, format_func=lambda e: f"{e[0][5:]} {e[3]}", label_visibility="collapsed")
    if pick:
        st.caption(mc.INTERP[pick[4]]["what"])
        c1, c2 = st.columns(2)
        fc = c1.number_input("예상치", value=0.0, step=0.1, format="%.2f")
        ac = c2.number_input("실제 발표치", value=0.0, step=0.1, format="%.2f")
        if fc or ac:
            html(ui.verdict(*mc.judge(pick[4], ac, fc)))

# ---------------- 되돌아보기 ----------------
with tab_look:
    html("<div class='r-h'>과거에 신호가 떴었나?</div>")
    st.caption("빨간 ▲ 바닥 매수, 파란 ▼ 매도 신호. 점을 누르면 근거와 10일 뒤 수익률이 보여요.")
    code = st.text_input("종목 코드", "028050")
    if code:
        try:
            h = sg.history(get_daily(code.strip())).tail(250)
            base = alt.Chart(h).encode(x=alt.X("date:T", title=None, axis=alt.Axis(format="%m/%d", labelColor="#8b95a7", grid=False)))
            y = alt.Y("close:Q", scale=alt.Scale(zero=False), title=None, axis=alt.Axis(labelColor="#8b95a7", gridColor="#24314f"))
            price = base.mark_area(line={"color": "#eef2f8", "strokeWidth": 1.6}, color=alt.Gradient(
                gradient="linear", stops=[alt.GradientStop(color="#eef2f8", offset=1), alt.GradientStop(color="#0b1220", offset=0)],
                x1=1, x2=1, y1=1, y2=0), opacity=0.25).encode(y=y)
            ma = base.mark_line(color="#ffc24b", strokeDash=[4, 3], strokeWidth=1.2).encode(y="ma20:Q")
            b = base.transform_filter("datum.buy_signal != ''").mark_point(shape="triangle-up", size=150, filled=True,
                color=ui.UP, opacity=1).encode(y="low:Q", tooltip=[alt.Tooltip("date:T", title="날짜"),
                alt.Tooltip("buy_signal", title="근거"), alt.Tooltip("ret10", format="+.1f", title="10일 뒤 %")])
            s = base.transform_filter("datum.sell_signal != ''").mark_point(shape="triangle-down", size=150, filled=True,
                color=ui.DOWN, opacity=1).encode(y="high:Q", tooltip=[alt.Tooltip("date:T", title="날짜"),
                alt.Tooltip("sell_signal", title="근거")])
            st.altair_chart((price + ma + b + s).properties(height=320, background="transparent")
                            .configure_view(strokeWidth=0), use_container_width=True)
            bs = h[(h.buy_signal != "") & h.ret10.notna()]
            if len(bs):
                html(ui.kpi([("바닥 신호", f"{len(bs)}번"), ("10일 뒤 상승", f"{(bs.ret10 > 0).sum()}번"),
                             ("평균 수익", f"{bs.ret10.mean():+.1f}%")]))
            else:
                html(ui.empty("최근 1년 안에 바닥 매수 신호가 없었어요."))
        except Exception as e:
            st.error(f"데이터를 못 받았어요: {e}")
