"""주식 레이더 — 실행: ./실행하기.command (또는 streamlit run app.py)"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
# 클라우드(Streamlit Cloud)에서는 Secrets에 넣은 키를 환경변수로 옮겨 씀
try:
    import os
    for _k, _v in st.secrets.items():
        if isinstance(_v, str):
            os.environ.setdefault(_k, _v)
except Exception:
    pass

import data_sources as ds  # noqa: E402
import market_calendar as mc  # noqa: E402
import signals as sg  # noqa: E402

st.set_page_config(page_title="주식 레이더", layout="wide", initial_sidebar_state="collapsed")
# 휴대폰 화면용: 여백 줄이고 탭을 가로 스크롤
st.markdown("""<style>
.block-container{padding:1rem .8rem 3rem}
.stTabs [data-baseweb=tab-list]{overflow-x:auto;flex-wrap:nowrap}
[data-testid=stMetricValue]{font-size:1.3rem}
</style>""", unsafe_allow_html=True)
THEMES = json.loads((HERE / "themes.json").read_text(encoding="utf-8"))
WATCH_FILE = HERE / "watchlist.txt"
COLOR = {"red": "#d62828", "green": "#1a7f37", "gray": "#57606a"}


def theme_of(code: str) -> str:
    return ", ".join(t for t, codes in THEMES.items() if code in codes)


def badge(text: str, color: str) -> None:
    st.markdown(f"<div style='padding:10px 14px;border-left:5px solid {COLOR[color]};"
                f"background:rgba(127,127,127,.08);border-radius:6px;font-size:16px'>{text}</div>",
                unsafe_allow_html=True)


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


st.title("주식 레이더")
if not ds.kis_ready():
    st.info("한국투자증권 API 키가 아직 없어요. 지금은 야후 무료 데이터로 돌아가요 "
            "(주도주·야간선물은 키를 넣으면 켜져요). 방법은 README.md 참고.")

tab_home, tab_scan, tab_lead, tab_cal, tab_look = st.tabs(
    ["오늘 시장", "신호 스캐너", "오늘의 주도주", "증시 달력", "종목 되돌아보기"])

# ---------------- 오늘 시장 ----------------
with tab_home:
    @st.fragment(run_every=60)
    def live_panel():
        cols = st.columns(2) + st.columns(2)
        quotes = {}
        for col, (label, sym) in zip(cols, [("나스닥100 선물", "NQ=F"), ("S&P500 선물", "ES=F"),
                                            ("코스피", "^KS11"), ("원/달러", "KRW=X")]):
            try:
                q = ds.yf_quote(sym)
            except Exception:
                q = None
            quotes[sym] = q
            col.metric(label, f"{q['price']:,.2f}" if q else "-", f"{q['chg_pct']:+.2f}%" if q else None,
                       delta_color="inverse" if sym == "KRW=X" else "normal")
        night = None
        if ds.kis_ready():
            try:
                night = ds.kis_night_futures()
            except Exception as e:
                st.caption(f"야간선물 조회 실패: {e}")
        if night:
            st.metric("코스피200 야간선물", f"{night['price']:,.2f}", f"{night['chg_pct']:+.2f}%")
        msg, col = mc.futures_comment(quotes["NQ=F"]["chg_pct"] if quotes.get("NQ=F") else None,
                                      night["chg_pct"] if night else None)
        badge(msg, col)
        st.caption(f"1분마다 자동 갱신 · 선물 시세는 야후 기준 약 10분 지연 · {datetime.now():%H:%M:%S}")
        intr = ds.yf_intraday("NQ=F")
        if not intr.empty:
            st.altair_chart(alt.Chart(intr).mark_line(color="#0b5d63").encode(
                x=alt.X("Datetime:T", title=None), y=alt.Y("Close:Q", scale=alt.Scale(zero=False), title="나스닥 선물")),
                use_container_width=True)

    live_panel()
    st.subheader("다가오는 일정")
    today = date.today().isoformat()
    up = [e for e in mc.EVENTS if e[0] >= today and e[5] >= 2][:6]
    for d, t, c, title, kind, imp, note in up:
        st.markdown(f"**{d[5:]} {t or ''}** · {'🇺🇸' if c == 'US' else '🇰🇷'} {title} {'★' * imp}  \n"
                    f"<span style='color:#57606a'>{note}</span>", unsafe_allow_html=True)

# ---------------- 신호 스캐너 ----------------
with tab_scan:
    st.markdown("장 마감 후(15:30 이후) 한 번 돌리는 걸 추천해요. **바닥 매수**는 조건 3개 이상, **매도**는 2개 이상일 때 떠요.")
    default = WATCH_FILE.read_text(encoding="utf-8") if WATCH_FILE.exists() else "028050\n005930\n000660"
    codes_txt = st.text_area("관심 종목 코드 (한 줄에 하나)", default, height=120)
    use_rank = st.checkbox("오늘 거래량 상위 30종목도 같이 보기 (한투 키 필요)", value=ds.kis_ready())
    only_high = st.checkbox(f"52주 신고가 {sg.NEAR_HIGH_PCT:.0f}% 안쪽만 보기", value=False)
    if st.button("스캔 시작", type="primary"):
        WATCH_FILE.write_text(codes_txt, encoding="utf-8")
        codes = [c.strip() for c in codes_txt.splitlines() if c.strip()]
        names = {}
        if use_rank and ds.kis_ready():
            try:
                rk = get_rank()
                names = dict(zip(rk.code, rk.name))
                codes += [c for c in rk.code if c not in codes]
            except Exception as e:
                st.warning(f"거래량 순위 실패: {e}")
        rows, bar = [], st.progress(0.0)
        for n, code in enumerate(codes):
            bar.progress((n + 1) / len(codes), text=f"{code} 분석 중")
            try:
                a = sg.analyze(get_daily(code))
            except Exception as e:
                rows.append({"코드": code, "판정": f"오류: {e}"})
                continue
            rows.append({"코드": code, "종목": names.get(code, ""), "테마": theme_of(code),
                         "판정": a["verdict"], "종가": f"{a['close']:,.0f}",
                         "신고가까지": f"{a['gap_to_high_pct']}%", "RSI": a["rsi"],
                         "매수 근거": " · ".join(a["buy"]), "매도 근거": " · ".join(a["sell"]),
                         "손절가(10일 저점)": f"{a['stop']:,.0f}", "_near": a["near_high"]})
        bar.empty()
        df = pd.DataFrame(rows)
        if only_high and "_near" in df:
            df = df[df["_near"] == True]  # noqa: E712
        order = {"바닥 매수 신호": 0, "매도 신호": 1, "관찰": 2, "주의": 3}
        df = df.sort_values("판정", key=lambda s: s.map(order).fillna(9))
        st.dataframe(df.drop(columns=["_near"], errors="ignore"), use_container_width=True, hide_index=True)
        st.caption("신호는 참고용이에요. 매수하면 손절가를 꼭 같이 정해두세요.")

# ---------------- 주도주 ----------------
with tab_lead:
    st.markdown("거래량 상위 종목 중 **+5% 이상** 오른 종목을 업종·테마별로 묶어요.")
    if not ds.kis_ready():
        st.warning("이 탭은 한국투자증권 API 키가 있어야 켜져요.")
    elif st.button("주도주 불러오기", type="primary"):
        try:
            rk = get_rank()
            lead = rk[rk.chg_pct >= 5].copy()
            lead["업종"] = [get_sector(c) for c in lead.code]
            lead["테마"] = [theme_of(c) or "-" for c in lead.code]
            lead["그룹"] = [t if t != "-" else s for t, s in zip(lead["테마"], lead["업종"])]
            if lead.empty:
                st.info("지금은 거래량 상위 중 5% 넘게 오른 종목이 없어요.")
            else:
                g = lead.groupby("그룹").agg(종목수=("code", "count"), 평균상승=("chg_pct", "mean")).reset_index()
                st.altair_chart(alt.Chart(g).mark_bar(color="#d62828").encode(
                    x=alt.X("평균상승:Q", title="평균 상승률(%)"), y=alt.Y("그룹:N", sort="-x", title=None),
                    tooltip=["그룹", "종목수", alt.Tooltip("평균상승", format=".1f")]), use_container_width=True)
                for grp, sub in lead.sort_values("chg_pct", ascending=False).groupby("그룹", sort=False):
                    st.markdown(f"**{grp}** ({len(sub)}종목)")
                    st.dataframe(sub[["name", "code", "price", "chg_pct", "amount_eok"]].rename(columns={
                        "name": "종목", "code": "코드", "price": "현재가", "chg_pct": "등락률(%)",
                        "amount_eok": "거래대금(억)"}), hide_index=True, use_container_width=True)
        except Exception as e:
            st.error(f"불러오기 실패: {e}")
    st.caption("테마(로봇, 방산 등)는 themes.json에서 직접 추가·수정할 수 있어요.")

# ---------------- 달력 ----------------
with tab_cal:
    st.markdown("시간은 **한국시간**이에요. 미국 지표는 보통 밤 22:30, FOMC는 새벽 04:00에 나와요.")
    cdf = pd.DataFrame(mc.EVENTS, columns=["날짜", "시간", "국가", "일정", "kind", "중요도", "메모"])
    cdf = cdf[cdf["날짜"] >= date.today().isoformat()]
    show = cdf.assign(국가=cdf["국가"].map({"US": "미국", "KR": "한국"}), 중요도=cdf["중요도"].map(lambda x: "★" * x))
    st.dataframe(show.drop(columns=["kind"]), hide_index=True, use_container_width=True)

    st.subheader("지표 나오면 해석해 보기")
    pick = st.selectbox("일정 선택", [f"{r['날짜']} {r['일정']}" for _, r in cdf[cdf.kind.isin(mc.INTERP)].iterrows()])
    if pick:
        kind = cdf[cdf.apply(lambda r: f"{r['날짜']} {r['일정']}" == pick, axis=1)].kind.iloc[0]
        st.caption(mc.INTERP[kind]["what"])
        c1, c2 = st.columns(2)
        fc = c1.number_input("예상치", value=0.0, step=0.1, format="%.2f")
        ac = c2.number_input("실제 발표치", value=0.0, step=0.1, format="%.2f")
        if fc or ac:
            head, body, col = mc.judge(kind, ac, fc)
            badge(f"<b>{head}</b><br>{body}", col)

# ---------------- 되돌아보기 ----------------
with tab_look:
    st.markdown("과거 차트에 **바닥 매수(▲)** · **매도(▼)** 신호가 언제 떴는지 찍어봐요. 예: 삼성E&A 028050")
    code = st.text_input("종목 코드", "028050")
    if code:
        try:
            h = sg.history(get_daily(code.strip())).tail(250)
            base = alt.Chart(h).encode(x=alt.X("date:T", title=None))
            price = base.mark_line(color="#14161a").encode(y=alt.Y("close:Q", scale=alt.Scale(zero=False), title="종가"))
            ma = base.mark_line(color="#0b5d63", strokeDash=[4, 3]).encode(y="ma20:Q")
            b = base.transform_filter("datum.buy_signal != ''").mark_point(shape="triangle-up", size=140,
                filled=True, color="#1a7f37").encode(y="low:Q", tooltip=["date:T", "buy_signal", alt.Tooltip("ret10", format=".1f", title="10일 뒤 %")])
            s = base.transform_filter("datum.sell_signal != ''").mark_point(shape="triangle-down", size=140,
                filled=True, color="#d62828").encode(y="high:Q", tooltip=["date:T", "sell_signal"])
            st.altair_chart((price + ma + b + s).properties(height=420), use_container_width=True)
            bs = h[h.buy_signal != ""]
            if len(bs):
                st.metric("바닥 신호 뒤 10일 평균 수익률", f"{bs.ret10.mean():+.1f}%",
                          f"{len(bs)}번 중 {(bs.ret10 > 0).sum()}번 상승")
            st.dataframe(h[(h.buy_signal != "") | (h.sell_signal != "")][
                ["date", "close", "buy_signal", "sell_signal", "ret5", "ret10"]].rename(columns={
                    "date": "날짜", "close": "종가", "buy_signal": "매수 근거", "sell_signal": "매도 근거",
                    "ret5": "5일 뒤 %", "ret10": "10일 뒤 %"}).round(1), hide_index=True, use_container_width=True)
        except Exception as e:
            st.error(f"데이터를 못 받았어요: {e}")
