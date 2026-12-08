"""데이터 받아오기.

- 한국투자증권(KIS) Open API: 국내 일봉, 거래량 순위, 업종명, 야간선물(설정 시)
- 야후 파이낸스(yfinance, 무료): 나스닥 선물(약 10분 지연), 코스피, 환율, KIS 키 없을 때 일봉 대체
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

BASE = "https://openapi.koreainvestment.com:9443"
HERE = Path(__file__).parent
TOKEN_FILE = HERE / ".kis_token.json"


def _env(k: str, default: str = "") -> str:
    return os.getenv(k, default).strip()


def kis_ready() -> bool:
    return bool(_env("KIS_APP_KEY") and _env("KIS_APP_SECRET"))


# ---------------- KIS ----------------
_MEM: dict = {}


def _token() -> str:
    # 토큰은 하루 1회 발급 원칙 → 메모리·파일에 저장해 24시간 재사용
    if _MEM.get("exp", 0) > time.time() + 600:
        return _MEM["access_token"]
    if TOKEN_FILE.exists():
        t = json.loads(TOKEN_FILE.read_text())
        if t.get("exp", 0) > time.time() + 600:
            _MEM.update(t)
            return t["access_token"]
    r = requests.post(f"{BASE}/oauth2/tokenP", json={
        "grant_type": "client_credentials",
        "appkey": _env("KIS_APP_KEY"), "appsecret": _env("KIS_APP_SECRET"),
    }, timeout=10)
    r.raise_for_status()
    j = r.json()
    t = {"access_token": j["access_token"], "exp": time.time() + int(j.get("expires_in", 86400))}
    _MEM.update(t)
    try:
        TOKEN_FILE.write_text(json.dumps(t))
    except OSError:
        pass
    return j["access_token"]


def _get(path: str, tr_id: str, params: dict) -> dict:
    h = {"authorization": f"Bearer {_token()}", "appkey": _env("KIS_APP_KEY"),
         "appsecret": _env("KIS_APP_SECRET"), "tr_id": tr_id, "custtype": "P",
         "content-type": "application/json; charset=utf-8"}
    for _ in range(3):
        r = requests.get(BASE + path, headers=h, params=params, timeout=10)
        j = r.json()
        if j.get("rt_cd") == "0":
            return j
        if "초당" in j.get("msg1", ""):   # 초당 호출 제한 → 잠깐 쉬고 재시도
            time.sleep(0.6)
            continue
        raise RuntimeError(f"KIS {tr_id}: {j.get('msg1')}")
    raise RuntimeError(f"KIS {tr_id}: 호출 제한")


def kis_daily(code: str, days: int = 400) -> pd.DataFrame:
    """국내주식 일봉 (한 번에 100개 → 여러 번 이어 받기)."""
    end = datetime.now()
    rows = []
    while len(rows) < days:
        start = end - timedelta(days=140)
        j = _get("/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice", "FHKST03010100", {
            "FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code,
            "FID_INPUT_DATE_1": start.strftime("%Y%m%d"), "FID_INPUT_DATE_2": end.strftime("%Y%m%d"),
            "FID_PERIOD_DIV_CODE": "D", "FID_ORG_ADJ_PRC": "0"})
        part = [x for x in j.get("output2", []) if x.get("stck_bsop_date")]
        if not part:
            break
        rows += part
        end = datetime.strptime(part[-1]["stck_bsop_date"], "%Y%m%d") - timedelta(days=1)
        time.sleep(0.07)
    df = pd.DataFrame([{
        "date": pd.to_datetime(x["stck_bsop_date"]), "open": float(x["stck_oprc"]),
        "high": float(x["stck_hgpr"]), "low": float(x["stck_lwpr"]),
        "close": float(x["stck_clpr"]), "volume": float(x["acml_vol"])} for x in rows])
    return df.drop_duplicates("date").sort_values("date").reset_index(drop=True)


ETF_WORDS = ("KODEX", "TIGER", "KBSTAR", "RISE", "ACE", "SOL ", "HANARO", "ARIRANG", "KOSEF", "PLUS ",
             "KIWOOM", "TIMEFOLIO", "WOORI", "1Q ", "BNK", "TREX", "FOCUS", "ETN", "레버리지", "인버스", "선물")


def is_etf(name: str) -> bool:
    return any(w in name.upper() for w in ETF_WORDS)


def kis_volume_rank(blng: str = "0") -> pd.DataFrame:
    """거래량 상위 30종목 (코스피+코스닥). blng: 0=거래량순, 3=거래대금순"""
    j = _get("/uapi/domestic-stock/v1/quotations/volume-rank", "FHPST01710000", {
        "FID_COND_MRKT_DIV_CODE": "J", "FID_COND_SCR_DIV_CODE": "20171",
        "FID_INPUT_ISCD": "0000", "FID_DIV_CLS_CODE": "0", "FID_BLNG_CLS_CODE": blng,
        "FID_TRGT_CLS_CODE": "111111111", "FID_TRGT_EXLS_CLS_CODE": "0000000000",
        "FID_INPUT_PRICE_1": "", "FID_INPUT_PRICE_2": "", "FID_VOL_CNT": "", "FID_INPUT_DATE_1": ""})
    return pd.DataFrame([{
        "code": x["mksc_shrn_iscd"], "name": x["hts_kor_isnm"],
        "price": float(x["stck_prpr"]), "chg_pct": float(x["prdy_ctrt"]),
        "volume": float(x["acml_vol"]), "amount_eok": float(x["acml_tr_pbmn"]) / 1e8,
    } for x in j.get("output", [])])


def kis_price(code: str) -> dict:
    """현재가·등락률·업종·거래대금."""
    o = _get("/uapi/domestic-stock/v1/quotations/inquire-price", "FHKST01010100",
             {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code}).get("output", {})
    return {"code": code, "price": float(o.get("stck_prpr", 0) or 0), "chg_pct": float(o.get("prdy_ctrt", 0) or 0),
            "sector": o.get("bstp_kor_isnm", ""), "amount_eok": float(o.get("acml_tr_pbmn", 0) or 0) / 1e8,
            "cap_eok": float(o.get("hts_avls", 0) or 0)}


def kis_sector(code: str) -> str:
    """업종명 (예: 건설업, 전기전자)."""
    j = _get("/uapi/domestic-stock/v1/quotations/inquire-price", "FHKST01010100",
             {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code})
    return j.get("output", {}).get("bstp_kor_isnm", "")


def front_month_code(now: datetime | None = None) -> str:
    """코스피200 선물 최근월물 코드. 예: 2026년 12월물 → A01612 (분기 3·6·9·12월, 만기 둘째 목요일)."""
    now = now or datetime.now()
    y, m = now.year, now.month
    while True:
        if m % 3 == 0:
            first = datetime(y, m, 1)
            exp = first + timedelta(days=(3 - first.weekday()) % 7 + 7)   # 둘째 목요일
            if now.date() < exp.date() or (now.date() == exp.date() and now.hour < 16):
                return f"A01{y % 10}{m:02d}"
        m += 1
        if m > 12:
            y, m = y + 1, 1


def kis_night_futures() -> dict | None:
    """코스피200 야간선물 현재가 (시장구분 CM). 종목코드는 최근월물 자동, .env의 KIS_NIGHT_FUT_CODE로 덮어쓰기 가능."""
    code = _env("KIS_NIGHT_FUT_CODE") or front_month_code()
    j = _get("/uapi/domestic-futureoption/v1/quotations/inquire-price", "FHMIF10000000",
             {"FID_COND_MRKT_DIV_CODE": _env("KIS_NIGHT_MRKT_CODE", "CM"), "FID_INPUT_ISCD": code})
    o = j.get("output1", {}) or {}
    price = float(o.get("futs_prpr", 0) or 0)
    if not price:
        return None
    base = float(o.get("futs_sdpr", 0) or 0)   # 야간 기준가 = 오늘 주간장 종가
    chg = (price / base - 1) * 100 if base else float(o.get("futs_prdy_ctrt", 0) or 0)
    return {"price": price, "chg_pct": chg, "code": code}


# ---------------- 회사 소개 · 뉴스 ----------------
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


def company_summary(code: str) -> str:
    """네이버 증권 '기업개요' 첫 문장들. 실패하면 빈 문자열."""
    import re
    from html import unescape
    r = requests.get(f"https://finance.naver.com/item/main.naver?code={code}", headers=UA, timeout=8)
    r.encoding = r.apparent_encoding or "euc-kr"
    m = re.search(r'id="summary_info".*?</div>', r.text, re.S)
    if not m:
        return ""
    ps = [unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<p>(.*?)</p>", m.group(0), re.S)]
    txt = " ".join(p for p in ps if p)
    return txt[:220] + ("…" if len(txt) > 220 else "")


def naver_search(q: str) -> tuple[str, str] | None:
    """네이버 증권 종목 검색(자동완성)으로 이름 → (코드, 정식 종목명). 국내 주식만."""
    from urllib.parse import quote
    try:
        r = requests.get(f"https://ac.stock.naver.com/ac?q={quote(q)}&target=stock", headers=UA, timeout=6)
        for it in r.json().get("items", []):
            code, name = str(it.get("code", "")), it.get("name", "")
            nat = str(it.get("nationCode", "KOR") or "KOR")
            if len(code) == 6 and code.isdigit() and nat in ("KOR", "KR"):
                return code, name
    except Exception:
        pass
    try:  # 예전 자동완성 주소 (형식: items[0] = [[이름],[코드],...])
        r = requests.get("https://ac.finance.naver.com/ac", headers=UA, timeout=6, params={
            "q": q, "q_enc": "utf-8", "st": "111", "frm": "stock", "r_format": "json", "r_enc": "utf-8",
            "r_unicode": "0", "t_koreng": "1", "r_lt": "111"})
        for it in (r.json().get("items") or [[]])[0]:
            name, code = it[0][0], it[1][0]
            if len(code) == 6 and code.isdigit():
                return code, name
    except Exception:
        pass
    return None


# 주가만 읊는 자동 시황 기사는 '이유'가 없으니 제외
NOISE = ("마감분석", "장마감", "마감 시황", "마감시황", "시황", "주가 동향", "주가동향", "오늘의 주가", "등락률",
         "상승 마감", "하락 마감", "상승마감", "하락마감", "급등하며", "급락하며", "거래량 상위", "상한가 종목",
         "[AI", "AI 리포트", "로봇기자", "주가는", "52주 신고가 종목", "종목 정리", "주요 종목", "증시 요약",
         "ETF", "오전 시황", "오후 시황", "장중시황", "개장시황", "투자자별")
WHY_WORDS = ("수주", "계약", "공급", "실적", "흑자", "영업이익", "매출", "기대", "수혜", "승인", "허가", "인수", "합병",
             "MOU", "협약", "목표가", "목표주가", "상향", "증설", "출시", "정책", "자사주", "배당", "밸류업", "턴어라운드",
             "때문", "덕분", "힘입어", "소식", "발표", "전망", "급증", "독점", "특허", "임상", "협력", "선정")


def _rss(q: str) -> list:
    import xml.etree.ElementTree as ET
    from urllib.parse import quote
    r = requests.get(f"https://news.google.com/rss/search?q={quote(q)}&hl=ko&gl=KR&ceid=KR:ko", headers=UA, timeout=8)
    return list(ET.fromstring(r.content).iter("item"))


def news(name: str, n: int = 3, days: int = 3, on: datetime | None = None) -> list[dict]:
    """'왜 오르는지'가 담긴 최근 기사 위주로. [{title, link, source, when}]
    - 주가만 나열하는 마감분석·시황 기사는 빼고
    - 수주·실적·기대·수혜 같은 '이유' 단어가 있는 제목을 앞으로"""
    from email.utils import parsedate_to_datetime
    items = []
    win = ""
    if on is not None:   # 과거 특정 날짜 앞뒤 기사 (신호 뜬 날의 재료 찾기)
        win = f" after:{(on - timedelta(days=4)):%Y-%m-%d} before:{(on + timedelta(days=2)):%Y-%m-%d}"
    for q in (f'"{name}" (수주 OR 실적 OR 계약 OR 기대 OR 수혜 OR 승인 OR 목표가 OR 호재 OR 악재 OR 하향){win}',
              f'"{name}" 특징주{win}', f'"{name}"{win}'):
        try:
            items += _rss(q)
        except Exception:
            continue
    out, seen, now = [], set(), datetime.now().astimezone()
    for it in items:
        try:
            when = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            continue
        if on is None and (now - when).days > days:
            continue
        title, src = it.findtext("title") or "", it.findtext("source") or ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        key = title.replace(" ", "")[:30]
        if key in seen or name.replace(" ", "") not in title.replace(" ", ""):
            continue
        seen.add(key)
        if any(w in title for w in NOISE):
            continue
        score = sum(w in title for w in WHY_WORDS) * 2 + (1 if "특징주" in title else 0)
        if score == 0:
            continue
        out.append({"title": title, "link": it.findtext("link") or "", "source": src,
                    "when": when.astimezone().strftime("%m/%d %H:%M"), "_s": score, "_t": when})
    out.sort(key=lambda x: (-x["_s"], -x["_t"].timestamp()))
    return [{k: v for k, v in x.items() if not k.startswith("_")} for x in out[:n]]


def research(code: str, n: int = 3, days: int = 45) -> list[dict]:
    """네이버 증권 '종목분석 리포트' 최근 제목 (증권사가 보는 기대감). [{title, broker, date, link}]"""
    import re
    from html import unescape
    url = f"https://finance.naver.com/research/company_list.naver?searchType=itemCode&itemCode={code}"
    r = requests.get(url, headers=UA, timeout=8)
    r.encoding = r.apparent_encoding or "euc-kr"
    out = []
    for tr in re.findall(r"<tr>(.*?)</tr>", r.text, re.S):
        a = re.search(r'href="(company_read\.naver\?[^"]+)"[^>]*>(.*?)</a>', tr, re.S)
        if not a:
            continue
        tds = [unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        date_s = next((t for t in tds if re.fullmatch(r"\d{2}\.\d{2}\.\d{2}", t)), "")
        try:
            d = datetime.strptime(date_s, "%y.%m.%d")
            if (datetime.now() - d).days > days:
                continue
        except ValueError:
            continue
        broker = tds[2] if len(tds) > 2 else ""
        out.append({"title": unescape(re.sub(r"<[^>]+>", "", a.group(2))).strip(), "broker": broker,
                    "date": d.strftime("%m/%d"), "link": "https://finance.naver.com/research/" + unescape(a.group(1))})
        if len(out) >= n:
            break
    return out


# 기사·리포트 제목에서 호재/악재 키워드 찾기
GOOD = {"수주": "수주", "계약": "계약", "공급": "공급 계약", "흑자": "흑자 전환", "최대 실적": "최대 실적", "실적 개선": "실적 개선",
        "어닝 서프라이즈": "어닝 서프라이즈", "호실적": "호실적", "목표가 상향": "목표가 상향", "목표주가 상향": "목표가 상향",
        "상향": "전망 상향", "승인": "승인", "허가": "허가", "인수": "인수·합병", "합병": "인수·합병", "MOU": "MOU",
        "협약": "협약", "수혜": "수혜 기대", "기대": "기대감", "정책": "정책 수혜", "자사주": "자사주", "배당": "배당",
        "신고가": "신고가", "외국인 순매수": "외국인 매수", "기관 순매수": "기관 매수", "증설": "증설", "출시": "신제품 출시",
        "턴어라운드": "턴어라운드", "반등": "반등 기대", "밸류업": "밸류업"}
BAD = {"하향": "전망 하향", "적자": "적자", "부진": "실적 부진", "소송": "소송", "유상증자": "유상증자", "리콜": "리콜",
       "매도": "매도세", "급락": "급락", "우려": "우려", "철회": "철회", "제재": "제재", "감익": "감익"}


def catalyst_tags(titles: list[str]) -> tuple[list[str], list[str]]:
    text = " ".join(titles)
    good = list(dict.fromkeys(v for k, v in GOOD.items() if k in text))
    if "목표가 상향" in good and "전망 상향" in good:
        good.remove("전망 상향")
    if len(good) > 1 and "기대감" in good:
        good.remove("기대감")
    bad = list(dict.fromkeys(v for k, v in BAD.items() if k in text))
    return good[:5], bad[:3]


def ai_catalyst(name: str, news_titles: list[str], report_titles: list[str]) -> str:
    """Secrets에 ANTHROPIC_API_KEY가 있으면 Claude가 '왜 오르나/기대감'을 두 문장으로 요약. 없으면 빈 문자열."""
    key = _env("ANTHROPIC_API_KEY")
    if not key or not (news_titles or report_titles):
        return ""
    prompt = (f"한국 주식 '{name}'의 최근 기사 제목과 증권사 리포트 제목이야.\n"
              f"[기사]\n" + "\n".join(f"- {t}" for t in news_titles) +
              f"\n[리포트]\n" + "\n".join(f"- {t}" for t in report_titles) +
              "\n\n이 제목들에 근거해서만, 이 종목이 지금 어떤 호재·기대감 때문에 주목받는지 한국어 두 문장으로 요약해줘. "
              "제목에 없는 내용은 지어내지 말고, 악재가 보이면 한 구절로 같이 적어. 투자 권유 문구는 쓰지 마.")
    r = requests.post("https://api.anthropic.com/v1/messages", timeout=20, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": _env("ANTHROPIC_MODEL", "claude-haiku-5-5"), "max_tokens": 300,
              "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text").strip()


# ---------------- 야후 (무료) ----------------
def yf_quote(symbol: str) -> dict | None:
    import yfinance as yf
    h = yf.Ticker(symbol).history(period="5d", interval="1d")
    if len(h) < 2:
        return None
    last, prev = float(h["Close"].iloc[-1]), float(h["Close"].iloc[-2])
    return {"price": last, "chg_pct": (last / prev - 1) * 100, "time": h.index[-1]}


def yf_intraday(symbol: str) -> pd.DataFrame:
    import yfinance as yf
    h = yf.Ticker(symbol).history(period="1d", interval="5m")
    return h.reset_index()[["Datetime", "Close"]] if len(h) else pd.DataFrame()


def yf_since_kr_close(symbol: str) -> float | None:
    """한국장 마감(15:30) 이후 몇 % 움직였는지. 내일 코스피에 실제로 영향을 주는 건 이 부분."""
    import yfinance as yf
    from zoneinfo import ZoneInfo
    h = yf.Ticker(symbol).history(period="5d", interval="5m")
    if h.empty:
        return None
    idx = h.index.tz_convert(ZoneInfo("Asia/Seoul"))
    now = idx[-1]
    cut = now.replace(hour=15, minute=30, second=0, microsecond=0)
    if now < cut:                      # 아직 오늘 장 마감 전이면 전날 15:30 기준
        cut -= timedelta(days=1)
        while cut.weekday() >= 5:
            cut -= timedelta(days=1)
    before = h["Close"][idx <= cut]
    if before.empty:
        return None
    return (float(h["Close"].iloc[-1]) / float(before.iloc[-1]) - 1) * 100


def yf_daily(code: str, market: str = "KS") -> pd.DataFrame:
    """KIS 키 없을 때 대체: 005930 → 005930.KS (코스닥은 .KQ)."""
    import yfinance as yf
    h = yf.Ticker(f"{code}.{market}").history(period="2y", interval="1d", auto_adjust=False)
    if h.empty and market == "KS":
        return yf_daily(code, "KQ")
    h = h.reset_index()
    return pd.DataFrame({"date": h["Date"].dt.tz_localize(None), "open": h["Open"], "high": h["High"],
                         "low": h["Low"], "close": h["Close"], "volume": h["Volume"]})


def yf_bulk(items: list[tuple[str, str]], period: str = "2y") -> dict[str, pd.DataFrame]:
    """여러 종목 일봉을 한 번에. items=[(code, 'KS'|'KQ')] → {code: DataFrame}"""
    import yfinance as yf
    syms = {f"{c}.{m}": c for c, m in items}
    raw = yf.download(list(syms), period=period, interval="1d", group_by="ticker",
                      auto_adjust=False, threads=True, progress=False)
    out = {}
    for sym, code in syms.items():
        try:
            h = raw[sym].dropna(subset=["Close"]) if len(syms) > 1 else raw.dropna(subset=["Close"])
        except KeyError:
            continue
        if len(h) < 120:
            continue
        h = h.reset_index()
        out[code] = pd.DataFrame({"date": pd.to_datetime(h["Date"]).dt.tz_localize(None), "open": h["Open"],
                                  "high": h["High"], "low": h["Low"], "close": h["Close"], "volume": h["Volume"]})
    return out


def daily(code: str) -> pd.DataFrame:
    return kis_daily(code) if kis_ready() else yf_daily(code)
