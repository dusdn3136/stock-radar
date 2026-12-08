"""전체 상장 종목 목록 (한국투자증권 공개 종목 마스터 파일).

보통주만 남김: 6자리 코드, 끝자리 0(우선주 제외), ETF·ETN·스팩 제외.
파싱 방식은 한국투자증권 공식 샘플코드(kis_kospi_code_mst.py / kis_kosdaq_code_mst.py)와 같음.
"""
from __future__ import annotations

import io
import zipfile

import pandas as pd
import requests

URLS = {
    "KS": ("https://new.real.download.dws.co.kr/common/master/kospi_code.mst.zip", 228),
    "KQ": ("https://new.real.download.dws.co.kr/common/master/kosdaq_code.mst.zip", 222),
}
ETF_WORDS = ("KODEX", "TIGER", "KBSTAR", "RISE", "ACE ", "SOL ", "HANARO", "ARIRANG", "KOSEF", "PLUS ",
             "KIWOOM", "TIMEFOLIO", "WOORI", "1Q ", "BNK", "TREX", "FOCUS", "ETN", "레버리지", "인버스",
             "선물", "액티브", "TRUSTON", "마이다스", "에셋플러스", "히어로즈", "VITA", "UNICORN", "파워 ")


def is_etf(name: str) -> bool:
    u = name.upper()
    return any(w in u for w in ETF_WORDS)


SIZE = {"1": "대형", "2": "중형", "3": "소형"}


def _parse(raw: bytes, tail: int, market: str) -> list[dict]:
    """공식 샘플과 같은 방식: 뒤쪽 고정길이 부분의 첫 2자리 = 그룹코드(ST=주식), 다음 1자리 = 시가총액 규모(1 대형·2 중형·3 소형)."""
    rows = []
    for row in raw.decode("cp949", errors="ignore").splitlines(keepends=True):
        head, rest = row[0:len(row) - tail], row[-tail:]
        code, name = head[0:9].rstrip(), head[21:].strip()
        if len(code) != 6 or not code.isdigit() or not code.endswith("0"):
            continue
        gc = rest[0:2]
        if gc.isalpha() and gc.upper() != "ST":      # ETF(EF)·ETN(EN)·리츠 등 제외
            continue
        if not name or is_etf(name) or "스팩" in name:
            continue
        rows.append({"code": code, "name": name, "market": market, "size": SIZE.get(rest[2:3], "")})
    return rows


def load() -> pd.DataFrame:
    """code, name, market(KS/KQ). 실패하면 빈 DataFrame."""
    out = []
    for mkt, (url, tail) in URLS.items():
        try:
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            out += _parse(z.read(z.namelist()[0]), tail, mkt)
        except Exception:
            continue
    return pd.DataFrame(out, columns=["code", "name", "market", "size"]).drop_duplicates("code")
