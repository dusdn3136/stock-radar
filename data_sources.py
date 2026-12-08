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


def news(name: str, n: int = 3, days: int = 2) -> list[dict]:
    """구글 뉴스 RSS에서 최근 기사 제목. [{title, link, source, when}]"""
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    from urllib.parse import quote
    url = f"https://news.google.com/rss/search?q={quote(chr(34) + name + chr(34) + ' 주가')}&hl=ko&gl=KR&ceid=KR:ko"
    r = requests.get(url, headers=UA, timeout=8)
    root = ET.fromstring(r.content)
    out, now = [], datetime.now().astimezone()
    for it in root.iter("item"):
        try:
            when = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            continue
        if (now - when).days > days:
            continue
        title = it.findtext("title") or ""
        src = it.findtext("source") or ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        out.append({"title": title, "link": it.findtext("link") or "", "source": src,
                    "when": when.astimezone().strftime("%m/%d %H:%M")})
    out.sort(key=lambda x: x["when"], reverse=True)
    return out[:n]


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
