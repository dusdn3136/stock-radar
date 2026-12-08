"""Mallang Signal — 실행: ./실행하기.command (또는 streamlit run app.py)"""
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
import universe  # noqa: E402

KST = ZoneInfo("Asia/Seoul")
st.set_page_config(page_title="Mallang Signal", page_icon="📈", layout="centered", initial_sidebar_state="collapsed")
st.markdown(ui.CSS, unsafe_allow_html=True)
html = lambda s: st.markdown(s, unsafe_allow_html=True)  # noqa: E731

THEMES = json.loads((HERE / "themes.json").read_text(encoding="utf-8"))
NAMES = {"005930": "삼성전자", "000660": "SK하이닉스", "277810": "레인보우로보틱스", "454910": "두산로보틱스",
         "012450": "한화에어로스페이스", "079550": "LIG넥스원", "064350": "현대로템", "329180": "HD현대중공업",
         "042660": "한화오션", "010140": "삼성중공업", "034020": "두산에너빌리티", "373220": "LG에너지솔루션",
         "247540": "에코프로비엠", "086520": "에코프로", "207940": "삼성바이오로직스", "068270": "셀트리온",
         "028050": "삼성E&A", "042700": "한미반도체", "058470": "리노공업", "108490": "로보티즈",
         "058610": "에스피지", "388720": "유일로보틱스", "090360": "로보스타", "117730": "티로보틱스",
         "272210": "한화시스템", "009540": "HD한국조선해양", "010620": "HD현대미포", "052690": "한전기술",
         "051600": "한전KPS", "083650": "비에이치아이", "003670": "포스코퓨처엠", "006400": "삼성SDI",
         "066970": "엘앤에프", "196170": "알테오젠", "000100": "유한양행"}
WATCH_FILE = HERE / "watchlist.txt"


@st.cache_data(ttl=86400, show_spinner="전체 종목 목록 불러오는 중…")
def get_universe(version: int = 2) -> pd.DataFrame:   # version을 올리면 예전 캐시를 버림
    return universe.load()


UNI = get_universe(2)
for _col in ("code", "name", "market", "size"):
    if _col not in UNI.columns:
        UNI[_col] = ""
if len(UNI):
    NAMES = {**NAMES, **dict(zip(UNI.code, UNI.name))}
MARKET = dict(zip(UNI.code, UNI.market)) if len(UNI) else {}
SIZE = {c: z for c, z in zip(UNI.code, UNI["size"]) if z} if len(UNI) else {}
BY_NAME = {v.replace(" ", "").upper(): k for k, v in NAMES.items()}


@st.cache_data(ttl=86400, show_spinner=False)
def naver_lookup(q: str):
    return ds.naver_search(q)


def to_code(x: str) -> str | None:
    """'삼성E&A' 같은 종목명이나 '028050' 같은 코드 → 코드. 목록에 없으면 네이버 증권 검색으로 찾음."""
    raw = x.strip()
    x = raw.replace(" ", "").upper()
    if x.isdigit() and len(x) == 6:
        return x
    hit = BY_NAME.get(x)
    if hit:
        return hit
    found = naver_lookup(raw)
    if found:
        NAMES[found[0]] = found[1]
        return found[0]
    return next((c for n, c in BY_NAME.items() if x and x in n), None)


@st.cache_resource
def model_box() -> dict:
    return {"m": sg.load_model()}


MODEL = model_box()["m"]


def theme_of(code: str) -> str:
    return ", ".join(t for t, codes in THEMES.items() if code in codes)


@st.cache_data(ttl=3600, show_spinner=False)
def get_daily(code: str) -> pd.DataFrame:
    return ds.daily(code)


@st.cache_data(ttl=120, show_spinner=False)
def get_rank() -> pd.DataFrame:
    """거래량 상위 + 거래대금 상위 합쳐서, ETF·ETN 빼고."""
    df = pd.concat([ds.kis_volume_rank("0"), ds.kis_volume_rank("3")]).drop_duplicates("code")
    return df[~df.name.map(ds.is_etf)].reset_index(drop=True)


@st.cache_data(ttl=120, show_spinner=False)
def get_price(code: str) -> dict | None:
    try:
        return ds.kis_price(code)
    except Exception:
        return None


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


def scan_data(codes: tuple, progress=None) -> dict:
    """여러 종목 일봉을 야후에서 한 번에 (1시간 캐시). 시장(KS/KQ) 모르면 둘 다 시도."""
    key = hash(codes)
    box = scan_cache()
    hit = box.get(key)
    now_k = datetime.now(KST)
    in_session = now_k.weekday() < 5 and 900 <= now_k.hour * 100 + now_k.minute < 1530
    ttl = 600 if in_session else 3600          # 장중엔 10분, 장 마감 후엔 1시간 재사용
    if hit and (datetime.now() - hit[0]).total_seconds() < ttl:
        return hit[1]
    items = [(c, MARKET.get(c, "KS")) for c in codes]
    out, step = {}, 150
    for i in range(0, len(items), step):
        if progress:
            progress(min(1.0, (i + step) / max(len(items), 1)), f"일봉 받는 중 {min(i + step, len(items)):,}/{len(items):,}")
        try:
            out.update(ds.yf_bulk(items[i:i + step], period="2y"))
        except Exception:
            pass
    retry = [(c, "KQ" if m == "KS" else "KS") for c, m in items if c not in out and c not in MARKET]
    if retry:
        try:
            out.update(ds.yf_bulk(retry, period="2y"))
        except Exception:
            pass
    box[key] = (datetime.now(), out)
    return out


@st.cache_resource
def scan_cache() -> dict:
    return {}


@st.cache_data(ttl=21600, show_spinner=False)
def get_about(code: str) -> str:
    try:
        return ds.company_summary(code)
    except Exception:
        return ""


@st.cache_data(ttl=21600, show_spinner=False)
def get_research(code: str) -> list:
    try:
        return ds.research(code)
    except Exception:
        return []


@st.cache_data(ttl=21600, show_spinner=False)
def get_ai(name: str, news_t: tuple, rep_t: tuple) -> str:
    try:
        return ds.ai_catalyst(name, list(news_t), list(rep_t))
    except Exception:
        return ""


@st.cache_data(ttl=86400, show_spinner=False)
def get_news_on(name: str, day: str) -> list:
    try:
        return ds.news(name, n=2, on=datetime.fromisoformat(day))
    except Exception:
        return []


@st.cache_data(ttl=1800, show_spinner=False)
def get_news(name: str) -> list:
    try:
        return ds.news(name)
    except Exception:
        return []


@st.cache_data(ttl=60, show_spinner=False)
def get_since(sym: str):
    try:
        return ds.yf_since_kr_close(sym)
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
tab_home, tab_scan, tab_lead, tab_cal, tab_look = st.tabs(["오늘 시장", "신호", "주도주", "달력", "종목별 보기"])

# ---------------- 오늘 시장 ----------------
with tab_home:
    @st.fragment(run_every=60)
    def live_panel():
        night, night_err = None, ""
        if ds.kis_ready():
            try:
                night = ds.kis_night_futures()
            except Exception as e:
                night_err = str(e)
        items = [("나스닥100 선물", "NQ=F", False), ("S&P500 선물", "ES=F", False),
                 ("코스피", "^KS11", False), ("원/달러", "KRW=X", True)]
        qs = {s: get_quote(s) for _, s, _ in items}
        cards = [ui.quote_card(n, qs[s], get_intraday(s), inv) for n, s, inv in items]
        if night:   # 야간선물이 있으면 S&P 자리에
            cards[1] = ui.quote_card("코스피200 야간선물", night)
        html("<div class='r-grid'>" + "".join(cards) + "</div>")
        if ds.kis_ready() and not night:
            st.caption(f"야간선물 시세를 못 받았어요 ({night_err or '응답 없음'}). 야간장은 18:00~다음날 05:00예요.")
        now = datetime.now(KST)
        if now.weekday() < 5 and 900 <= now.hour * 100 + now.minute < 1530:   # 정규장 중: 나스닥 선물 따라감
            nq = qs["NQ=F"]["chg_pct"] if qs["NQ=F"] else None
            msg, col = mc.futures_comment(nq, None)
            msg = msg.replace("한국장 마감 후 나스닥 선물", "장중 나스닥 선물")
        else:                                                                 # 장 마감 후: 야간선물 + 마감 후 나스닥
            msg, col = mc.futures_comment(get_since("NQ=F"), night["chg_pct"] if night else None)
        html(ui.call(msg, col, f"야간선물은 실시간(한투) · 나스닥·S&P 선물은 약 10분 지연(야후) · {datetime.now(KST):%H:%M} 기준"))

    live_panel()
    html("<div class='r-h'>다가오는 일정</div>")
    today = date.today().isoformat()
    up = [e for e in mc.EVENTS if e[0] >= today and e[5] >= 2][:5]
    html("".join(ui.event(d, t, c, title, imp, note) for d, t, c, title, kind, imp, note in up))

# ---------------- 신호 ----------------
with tab_scan:
    html("<div class='r-h'>바닥 매수 · 매도 신호</div>")
    if MODEL:
        st.caption(f"전체 {MODEL['stocks']:,}종목 과거 데이터로 학습한 기준으로 신호를 내요 ({MODEL['trained_at']} 학습). "
                   "ETF·ETN은 빼고 개별 종목만 봐요.")
    else:
        st.caption("아직 학습 전이라 기본 규칙(매수 조건 3개, 매도 2개)으로 신호를 내요. 아래 '신호 학습'을 한 번 돌려주세요.")
    scope = st.segmented_control("스캔 범위", ["전체 종목", "거래량 상위", "관심 종목"], default="전체 종목",
                                 label_visibility="collapsed") or "전체 종목"
    size_opt = st.segmented_control("시가총액", ["대형주만", "대형+중형", "전체"], default="대형주만",
                                    label_visibility="collapsed") or "대형주만"
    st.caption("대형주 = 코스피·코스닥 각 시가총액 상위 100, 중형주 = 그다음 200 (거래소 분류)")
    default = WATCH_FILE.read_text(encoding="utf-8") if WATCH_FILE.exists() else "삼성E&A\n삼성전자\nSK하이닉스"
    with st.expander("관심 종목 편집 · 필터", expanded=False):
        codes_txt = st.text_area("종목명 또는 6자리 코드 (한 줄에 하나)", default, height=110)
        only_high = st.toggle(f"신고가 {sg.NEAR_HIGH_PCT:.0f}% 안쪽만", value=False)
        show_watch = st.toggle("'관찰'(조건 2개) 종목도 같이 보기", value=False)
    if scope == "전체 종목":
        st.caption(f"상장 개별 종목 {len(UNI):,}개를 다 봐요. 처음엔 2~4분 걸리고, 장중엔 10분·장 마감 후엔 1시간 동안 결과를 재사용해요.")
    if st.button("스캔 시작", type="primary"):
        names = dict(NAMES)
        if scope == "관심 종목":
            try:
                WATCH_FILE.write_text(codes_txt, encoding="utf-8")
            except Exception:
                pass
            lines = [c.strip() for c in codes_txt.splitlines() if c.strip()]
            codes = [c for c in map(to_code, lines) if c]
            miss = [x for x in lines if not to_code(x)]
            if miss:
                st.warning("이 이름은 못 찾았어요. 6자리 종목코드로 넣어주세요: " + ", ".join(miss))
        elif scope == "거래량 상위":
            try:
                rk = get_rank()
                names.update(zip(rk.code, rk.name))
                codes = list(rk.code)
            except Exception as e:
                st.warning(f"거래량 순위를 못 받았어요 (한투 키 필요): {e}")
                codes = []
        else:
            codes = list(UNI.code)
        etf = [c for c in codes if universe.is_etf(names.get(c, ""))]
        codes = [c for c in codes if c not in etf]
        if etf and scope == "관심 종목":
            st.info("ETF는 신호에서 빼요: " + ", ".join(names.get(c, c) for c in etf[:10]))
        if size_opt != "전체" and SIZE:
            ok = {"대형"} if size_opt == "대형주만" else {"대형", "중형"}
            before = len(codes)
            codes = [c for c in codes if SIZE.get(c) in ok or scope == "관심 종목" and c not in SIZE]
            if scope != "관심 종목" and before != len(codes):
                st.caption(f"{size_opt} 기준으로 {before:,}종목 → {len(codes):,}종목")
        elif size_opt != "전체":
            st.caption("시가총액 분류를 못 받아와서 전체로 봐요.")
        bar = st.progress(0.0, text="일봉 데이터 받는 중…")
        data = scan_data(tuple(codes), lambda f, t: bar.progress(f, text=t))
        res = []
        for code in codes:
            if code in data:
                try:
                    res.append((code, sg.analyze(data[code], MODEL)))
                except Exception:
                    pass
        bar.empty()
        failed = len(codes) - len(res)
        if only_high:
            res = [r for r in res if r[1]["near_high"]]
        order = {"바닥 매수 신호": 0, "매도 신호": 1, "관찰": 2, "주의": 3}
        res.sort(key=lambda r: (order.get(r[1]["verdict"], 9), r[1]["gap_to_high_pct"]))
        nb = sum(r[1]["verdict"] == "바닥 매수 신호" for r in res)
        ns = sum(r[1]["verdict"] == "매도 신호" for r in res)
        html(ui.kpi([("분석 종목", f"{len(res):,}"), ("바닥 매수", str(nb)), ("매도", str(ns))]))
        _n = datetime.now(KST)
        if _n.weekday() < 5 and 900 <= _n.hour * 100 + _n.minute < 1530:
            st.warning("지금은 장중이라 오늘 봉이 아직 완성되지 않았어요. 신호는 '잠정'이고 15:30 종가에 확정돼요. "
                       "(시세는 약 15~20분 지연)")
        if failed:
            st.caption(f"{failed:,}종목은 데이터가 부족해서 뺐어요 (신규 상장·거래정지 등).")
        # 전체 스캔은 신호 뜬 종목만 카드로, 관심종목은 전부
        want = ("바닥 매수 신호", "매도 신호") + (("관찰",) if show_watch else ())
        show = res if scope == "관심 종목" else [r for r in res if r[1]["verdict"] in want]
        show = show[:40]
        cards = []
        for i, (c, a) in enumerate(show):
            about, nw = (get_about(c), get_news(names.get(c, c))) if i < 15 else ("", [])
            cap = ""
            if ds.kis_ready() and i < 15:
                q = get_price(c)
                if q and q.get("cap_eok"):
                    cap = f"시총 {q['cap_eok'] / 10000:.1f}조" if q["cap_eok"] >= 10000 else f"시총 {q['cap_eok']:,.0f}억"
            elif SIZE.get(c):
                cap = SIZE[c] + "주"
            sec = get_sector(c) if ds.kis_ready() else ""
            th = theme_of(c)
            label = " · ".join(x for x in (sec, th) if x)   # 예: 건설업 · 플랜트·건설
            rp = get_research(c) if i < 15 else []
            good, bad = ds.catalyst_tags([x["title"] for x in nw] + [x["title"] for x in rp])
            ai = get_ai(names.get(c, c), tuple(x["title"] for x in nw), tuple(x["title"] for x in rp)) if i < 10 else ""
            why = sg.reason(a, MODEL)
            if why and nw:
                why += (f"\n재료: '{nw[0]['title']}' 소식이 오늘 움직임의 이유로 보여요."
                        if a["verdict"] == "바닥 매수 신호" else f"\n악재 확인: '{nw[0]['title']}'")
            elif why:
                why += "\n재료: 최근 3일 안에 이유가 담긴 기사는 없어요. 차트·수급 신호 위주예요."
            if a["verdict"] == "매도 신호":
                g0, b0 = ds.catalyst_tags([x["title"] for x in nw] + [x["title"] for x in (get_research(c) if i < 15 else [])])
                if g0 and not b0:
                    why += ("\n주의: 리포트·뉴스는 호재(" + ", ".join(g0[:3]) + ")인데 차트는 매도 신호예요. "
                            "회사가 나빠졌다는 뜻이 아니라 '단기로 너무 올라서 차익실현 물량이 나오는 구간'이라는 의미예요. "
                            "전부 팔기보다 일부 익절하고 손절선을 지키는 식으로 보세요.")
            cards.append(ui.signal_card(c, names.get(c, ""), label, a, about, nw, why, cap,
                                        rp, good, bad, ai))
        if not cards:
            html(ui.empty("오늘은 신호가 뜬 종목이 없어요."))
        for card in cards:          # 카드마다 따로 그려서 하나가 깨져도 나머지는 보이게
            html(card)
        if len(show) < len([r for r in res if r[1]["verdict"] in ("바닥 매수 신호", "매도 신호")]):
            st.caption("신호 종목이 많아서 상위 40개만 보여줘요.")
        st.caption("신호는 참고용이에요. 매수하면 손절 기준을 꼭 같이 지켜주세요.")

    html("<div class='r-h'>신호 학습</div>")
    st.caption("상장된 개별 종목 전체의 최근 2년 일봉을 돌려서, 각 조건이 떴을 때 사서 매도 조건이 처음 뜰 때 팔았다면 수익이 났는지를 "
               "확인해요. 결과대로 조건마다 가중치를 주고, 과거 성과가 가장 좋았던 기준선을 신호 기준으로 써요.")
    if MODEL:
        b, br, sr = MODEL["base"], MODEL.get("buy_result", {}), MODEL.get("sell_result", {})
        html(ui.kpi([("학습 종목", f"{MODEL['stocks']:,}"), ("매수 신호 승률", f"{br.get('win', 0):.0f}%"),
                     ("거래당 평균", f"{br.get('avg', 0):+.1f}%")]))
        if MODEL.get("metric") == "exit":
            st.caption(f"비교 기준: 아무 날이나 사서 매도 조건까지 들고 있었으면 평균 {b['avg']:+.2f}%, 수익 확률 {b['win']:.0f}%. "
                       f"매수 신호는 평균 {br.get('days', 0):.0f}일 보유했어요.")
        else:
            st.caption("예전 방식(10일 뒤 수익)으로 학습된 결과예요. '다시 학습하기'를 누르면 매도 신호까지 보유 기준으로 바뀌어요.")
        html(ui.edge_bars("어떤 조건일 때 올랐나 (매수 조건)", [(sg.BUY[k], v["edge"], v["win"], v["n"]) for k, v in MODEL["buy"].items()]))
        html(ui.edge_bars("어떤 조건일 때 떨어졌나 (매도 조건)", [(sg.SELL[k], v["edge"], v["win"], v["n"]) for k, v in MODEL["sell"].items()]))
    tscope = st.segmented_control("학습 범위", ["대형+중형", "전체 종목", "500종목 표본"], default="대형+중형",
                                  label_visibility="collapsed") or "대형+중형"
    if st.button("신호 학습 시작" if not MODEL else "다시 학습하기"):
        if not len(UNI):
            st.error("전체 종목 목록을 못 받아왔어요. 잠시 뒤 다시 해주세요.")
        else:
            items = list(zip(UNI.code, UNI.market))
            if tscope == "대형+중형" and SIZE:
                items = [(c, m) for c, m in items if SIZE.get(c) in ("대형", "중형")]
            elif tscope == "500종목 표본":
                items = UNI.sample(min(500, len(UNI)), random_state=1)[["code", "market"]].values.tolist()
            frames, bar, step = [], st.progress(0.0), 150
            for i in range(0, len(items), step):
                bar.progress(min(1.0, (i + step) / len(items)), text=f"과거 데이터 받는 중 {min(i + step, len(items)):,}/{len(items):,}종목")
                try:
                    frames += list(ds.yf_bulk(items[i:i + step]).values())
                except Exception:
                    continue
            bar.progress(1.0, text=f"{len(frames):,}종목 분석 중…")
            if len(frames) < 50:
                st.error("데이터를 충분히 못 받았어요. 잠시 뒤 다시 해주세요.")
            else:
                m = sg.calibrate(frames)
                sg.save_model(m)
                model_box()["m"] = m
                bar.empty()
                st.success(f"{m['stocks']:,}종목으로 학습 끝! 이제 신호가 학습 결과대로 떠요.")
                st.rerun()
    if MODEL:
        st.download_button("학습 결과 파일 받기 (calibration.json)", json.dumps(MODEL, ensure_ascii=False, indent=1),
                           "calibration.json", "application/json")
        st.caption("앱이 재시작되면 학습 결과가 지워질 수 있어요. 이 파일을 stock-radar 폴더에 넣고 git push 하면 계속 유지돼요.")

# ---------------- 주도주 ----------------
with tab_lead:
    html("<div class='r-h'>오늘의 주도 섹터</div>")
    st.caption("같은 섹터에서 여러 종목이 함께 +5% 넘게 올라야 주도 섹터로 봐요. ETF·ETN은 빼요.")
    if not ds.kis_ready():
        html(ui.empty("한국투자증권 API 키를 넣으면 켜져요. (Secrets에 KIS_APP_KEY, KIS_APP_SECRET)"))
    else:
        min_n = st.segmented_control("최소 종목 수", [2, 3, 4], default=2,
                                     format_func=lambda n: f"{n}종목 이상", label_visibility="collapsed") or 2
        if st.button("주도 섹터 찾기", type="primary"):
            try:
                pool = {}
                rk = get_rank()
                for r in rk.to_dict("records"):
                    pool[r["code"]] = {**r, "grp": theme_of(r["code"]).split(", ")[0] or get_sector(r["code"]) or "기타"}
                # 테마 소속 종목은 순위에 없어도 직접 시세를 확인 (같이 올랐는지 보기 위해)
                totals = {}
                for t, codes in THEMES.items():
                    totals[t] = len(codes)
                    for c in codes:
                        if c in pool:
                            pool[c]["grp"] = t
                            continue
                        q = get_price(c)
                        if q:
                            pool[c] = {**q, "name": NAMES.get(c, c), "grp": t}
                up = [r for r in pool.values() if r["chg_pct"] >= 5]
                by = {}
                for r in up:
                    by.setdefault(r["grp"], []).append(r)
                lead = {g: v for g, v in by.items() if len(v) >= min_n}
                solo = [r for g, v in by.items() if len(v) < min_n for r in v]
                order = sorted(lead.items(), key=lambda kv: (-len(kv[1]), -sum(x["chg_pct"] for x in kv[1]) / len(kv[1])))
                html(ui.kpi([("주도 섹터", f"{len(lead)}개"),
                             ("주도주", f"{sum(len(v) for v in lead.values())}종목"),
                             ("+5% 종목", f"{len(up)}개")]))
                for g, v in order:
                    for r in v[:6]:
                        r["news"] = get_news(r["name"])
                if order:
                    html("".join(ui.sector_block(g, sorted(v, key=lambda x: -x["chg_pct"]), totals.get(g))
                                 for g, v in order))
                else:
                    html(ui.empty(f"오늘은 {min_n}종목 이상 같이 오른 섹터가 없어요."))
                if solo:
                    html("<details class='solo'><summary>단독 급등 종목 " + str(len(solo)) + "개 (주도주 아님)</summary>"
                         + ui.sector_block("단독 급등", sorted(solo, key=lambda x: -x["chg_pct"])) + "</details>")
            except Exception as e:
                st.error(f"불러오기 실패: {e}")
        st.caption("테마(로봇, 방산 등)와 소속 종목은 themes.json에서 추가·수정할 수 있어요.")

# ---------------- 달력 ----------------
with tab_cal:
    html("<div class='r-h'>증시 달력</div>")
    st.caption("한국시간 기준 · 미국 지표는 보통 밤 22:30, FOMC는 새벽 04:00")
    months = sorted({e[0][:7] for e in mc.EVENTS if e[0][:7] >= date.today().isoformat()[:7]})
    if "cal_i" not in st.session_state:
        st.session_state.cal_i = 0
    st.session_state.cal_i = max(0, min(st.session_state.cal_i, len(months) - 1))
    c1, c2, c3 = st.columns([1, 3, 1], vertical_alignment="center")
    if c1.button("◀", key="cal_prev", disabled=st.session_state.cal_i == 0):
        st.session_state.cal_i -= 1
        st.rerun()
    if c3.button("▶", key="cal_next", disabled=st.session_state.cal_i >= len(months) - 1):
        st.session_state.cal_i += 1
        st.rerun()
    ym = months[st.session_state.cal_i] if months else None
    if ym:
        c2.markdown(f"<div class='cal-title'>{int(ym[:4])}년 {int(ym[5:])}월</div>", unsafe_allow_html=True)
    flt = st.segmented_control("보기", ["전체", "미국·해외", "한국", "실적", "중요"], default="전체", label_visibility="collapsed")
    evs = list(mc.EVENTS)
    if flt == "미국·해외":
        evs = [e for e in evs if e[2] != "KR"]
    elif flt == "한국":
        evs = [e for e in evs if e[2] == "KR"]
    elif flt == "실적":
        evs = [e for e in evs if e[4] == "earnings"]
    elif flt == "중요":
        evs = [e for e in evs if e[5] >= 3]
    if ym:
        y, m = int(ym[:4]), int(ym[5:])
        html(ui.month_grid(y, m, evs))
        st.caption("노란색 = 중요 일정 · 초록 = 실적 발표 · 파랑 = 미국·해외 · 분홍 = 한국")
        month_evs = [e for e in evs if e[0].startswith(ym) and e[0] >= date.today().isoformat()]
        days_ = sorted({e[0] for e in month_evs})
        if days_:
            html("<div class='r-h' style='margin-top:6px'>날짜를 눌러서 자세히 보기</div>")
            pick_d = st.pills("날짜", days_, default=days_[0], key=f"day_{ym}",
                              format_func=lambda x: f"{int(x[5:7])}/{int(x[8:])}({ui.WEEK[date.fromisoformat(x).weekday()]})"
                                                    f"{' ★' if any(e[0] == x and e[5] >= 3 for e in month_evs) else ''}",
                              label_visibility="collapsed")
            for e in [e for e in month_evs if e[0] == (pick_d or days_[0])]:
                html(ui.event_detail(e, mc.guide_for(e)))
            with st.expander("이번 달 일정 전체 목록"):
                html("".join(ui.event(d, t, c, title, imp, note) for d, t, c, title, kind, imp, note in month_evs))
        else:
            html(ui.empty("이번 달 남은 일정이 없어요."))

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

# ---------------- 종목별 보기 ----------------
with tab_look:
    html("<div class='r-h'>종목별 보기</div>")
    st.caption("빨간 ▲ 바닥 매수, 파란 ▼ 매도 신호. 점을 누르면 그날 종가와 근거가 보이고, 아래에 신호마다 이유와 그때 뉴스가 나와요.")
    q = st.text_input("종목명 또는 6자리 코드", "삼성E&A")
    rng = st.segmented_control("기간", ["1주", "2주", "1개월", "3개월", "6개월", "1년"], default="3개월",
                               label_visibility="collapsed") or "3개월"
    itv = st.segmented_control("봉", ["일봉", "주봉", "월봉"], default="일봉", label_visibility="collapsed") or "일봉"
    code = to_code(q) if q else None
    if q and not code:
        st.warning("이 이름은 못 찾았어요. 6자리 종목코드로 넣어주세요. (네이버 증권에서 종목 검색하면 이름 옆에 나와요)")
    if code:
        try:
            full = sg.history(get_daily(code), MODEL)
            days = {"1주": 7, "2주": 14, "1개월": 31, "3개월": 92, "6개월": 183, "1년": 366}[rng]
            if itv == "월봉" and days < 183:
                days = 366
                st.caption("월봉은 기간이 짧으면 봉이 몇 개 안 나와서 1년으로 보여줘요.")
            elif itv == "주봉" and days < 92:
                days = 183
                st.caption("주봉은 기간이 짧으면 봉이 몇 개 안 나와서 6개월로 보여줘요.")
            start = full["date"].max() - pd.Timedelta(days=days)
            h = full[full["date"] >= start].reset_index(drop=True)
            # 봉 만들기 (주봉·월봉은 일봉을 묶음). 신호는 일봉 기준 날짜에 그대로 표시
            if itv == "일봉":
                bars = h[["date", "open", "high", "low", "close"]].copy()
            else:
                rule = "W-FRI" if itv == "주봉" else "ME"
                bars = (h.set_index("date")[["open", "high", "low", "close"]]
                        .resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
                        .dropna().reset_index())
            bars["up"] = bars["close"] >= bars["open"]
            if itv == "일봉":   # 주말·휴일 빈칸 없이 거래일만 붙여서
                for _df in (bars, h):
                    _df["d"] = _df["date"].dt.strftime("%m/%d")
                xax = alt.X("d:O", sort=None, title=None,
                            axis=alt.Axis(labelColor="#8b95a7", grid=False, labelAngle=0, labelOverlap=True))
            else:
                xax = alt.X("date:T", title=None, axis=alt.Axis(format="%y/%m", labelColor="#8b95a7", grid=False))
            yax = alt.Y("low:Q", scale=alt.Scale(zero=False), title=None, axis=alt.Axis(labelColor="#8b95a7", gridColor="#24314f"))
            colr = alt.condition("datum.up", alt.value(ui.UP), alt.value(ui.DOWN))
            cb = alt.Chart(bars).encode(x=xax)
            wick = cb.mark_rule().encode(y=yax, y2="high:Q", color=colr)
            body = cb.mark_bar(size=max(2, min(14, int(600 / max(len(bars), 1)) - 2))).encode(
                y="open:Q", y2="close:Q", color=colr,
                tooltip=[alt.Tooltip("date:T", title="날짜"), alt.Tooltip("open", format=",.0f", title="시가"),
                         alt.Tooltip("high", format=",.0f", title="고가"), alt.Tooltip("low", format=",.0f", title="저가"),
                         alt.Tooltip("close", format=",.0f", title="종가")])
            layers = [wick, body]
            if itv == "일봉":
                layers.append(alt.Chart(h).mark_line(color="#ffc24b", strokeDash=[4, 3], strokeWidth=1.2)
                              .encode(x=xax, y="ma20:Q"))
            sig_b = h[h.buy_signal != ""].copy()
            sig_s = h[h.sell_signal != ""].copy()
            if len(sig_b):
                layers.append(alt.Chart(sig_b).mark_point(shape="triangle-up", size=170, filled=True, color="#ffd1d3",
                              stroke=ui.UP, strokeWidth=2, opacity=1).encode(
                    x=xax, y=alt.Y("low:Q"), tooltip=[alt.Tooltip("date:T", title="날짜"),
                    alt.Tooltip("close", format=",.0f", title="그날 종가(원)"), alt.Tooltip("buy_signal", title="매수 근거")]))
            if len(sig_s):
                layers.append(alt.Chart(sig_s).mark_point(shape="triangle-down", size=170, filled=True, color="#cfe0ff",
                              stroke=ui.DOWN, strokeWidth=2, opacity=1).encode(
                    x=xax, y=alt.Y("high:Q"), tooltip=[alt.Tooltip("date:T", title="날짜"),
                    alt.Tooltip("close", format=",.0f", title="그날 종가(원)"), alt.Tooltip("sell_signal", title="매도 근거")]))
            st.altair_chart(alt.layer(*layers).properties(height=320, background="transparent")
                            .configure_view(strokeWidth=0), use_container_width=True)

            # 매수 신호에 사서 → 다음 매도 신호(없으면 오늘)에 팔았다면 (전체 데이터 기준으로 계산, 표시 기간 안의 매수만)
            ff = full.reset_index(drop=True)
            trades = []
            i = 0
            while i < len(ff):
                if ff.buy_signal.iloc[i]:
                    j = next((k for k in range(i + 1, len(ff)) if ff.sell_signal.iloc[k]), None)
                    jj = j if j is not None else len(ff) - 1
                    if ff.date.iloc[i] >= start:
                        trades.append({"buy_i": i, "sell_i": j, "ret": (ff.close.iloc[jj] / ff.close.iloc[i] - 1) * 100,
                                       "days": jj - i, "open": j is None})
                    i = jj + 1
                else:
                    i += 1
            if trades:
                avg = sum(t["ret"] for t in trades) / len(trades)
                win = sum(t["ret"] > 0 for t in trades)
                html(ui.kpi([("매수→매도 거래", f"{len(trades)}번"), ("평균 수익", f"{avg:+.1f}%"),
                             ("수익 난 거래", f"{win}/{len(trades)}")]))
                st.caption("▲ 매수 신호 날 종가에 사서 → 다음 ▼ 매도 신호 날 종가에 판 경우예요. "
                           "아직 매도 신호가 안 떴으면 오늘 종가로 계산해요.")
            else:
                html(ui.empty(f"최근 {rng} 동안 바닥 매수 신호가 없었어요. 기간을 늘려보세요."))
            # 신호마다: 날짜·그날 종가·자세한 이유·결과·그때 뉴스 (최근 8개)
            sig = ff[(ff.date >= start) & ((ff.buy_signal != "") | (ff.sell_signal != ""))]
            if len(sig):
                html("<div class='r-h'>신호별 이유</div>")
                nm = NAMES.get(code, code)
                for idx, r in list(sig.iterrows())[::-1][:8]:
                    is_buy = bool(r.buy_signal)
                    upto, held, still = None, None, False
                    if is_buy:
                        j = next((k for k in range(idx + 1, len(ff)) if ff.sell_signal.iloc[k]), None)
                        jj = j if j is not None else len(ff) - 1
                        upto, held, still = (ff.close.iloc[jj] / r.close - 1) * 100, jj - idx, j is None
                    day = r.date.strftime("%Y-%m-%d")
                    nws = get_news_on(nm, day)
                    good, bad = ds.catalyst_tags([x["title"] for x in nws])
                    html(ui.past_signal("buy" if is_buy else "sell", day, r.close, r.detail,
                                        upto, held, still, nws, good if not is_buy else []))
        except Exception as e:
            st.error(f"데이터를 못 받았어요: {e}")
