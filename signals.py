"""일봉 기반 스윙 신호 엔진 (며칠 보유용).

입력: date, open, high, low, close, volume 컬럼을 가진 DataFrame (오래된 날짜 → 최근 순)
신호는 참고용입니다. 맞을 때도 틀릴 때도 있으니 손절 기준을 꼭 같이 쓰세요.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# 조건 기준값 (원하면 여기서 조절)
NEAR_HIGH_PCT = 5.0        # 52주 신고가 대비 몇 % 안쪽이면 '신고가 근접'
VOL_SPIKE = 1.5            # 20일 평균 대비 거래량 몇 배면 '거래량 터짐'
BUY_MIN_SCORE = 3          # 바닥 매수 신호로 보는 최소 점수
SELL_MIN_SCORE = 2         # 매도 신호로 보는 최소 점수


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy().reset_index(drop=True)
    c, v = df["close"], df["volume"]
    df["ma5"] = c.rolling(5).mean()
    df["ma20"] = c.rolling(20).mean()
    df["ma60"] = c.rolling(60).mean()
    df["vol20"] = v.rolling(20).mean().shift(1)          # 오늘 제외 20일 평균
    df["rsi"] = rsi(c)
    df["high52"] = df["high"].rolling(250, min_periods=60).max()
    df["low10"] = df["low"].rolling(10).min()
    df["high20"] = df["high"].rolling(20).max()
    return df


def _buy_checks(df: pd.DataFrame, i: int) -> list[str]:
    """i번째 날 기준 바닥(눌림목) 매수 조건 중 맞은 것들."""
    r = df.iloc[i]
    hits = []
    if i < 61 or pd.isna(r.ma60) or pd.isna(r.vol20):
        return hits
    w = df.iloc[i - 6:i]  # 직전 6일 (조정 구간)
    # 1) 빠질 때 거래량이 줄었다: 직전 조정 구간 평균 거래량 < 20일 평균의 80%
    if (w["close"].iloc[-1] <= w["close"].iloc[0]) and w["volume"].mean() < r.vol20 * 0.8:
        hits.append("조정 때 거래량 감소")
    # 2) 20일선 지지: 최근 3일 저가가 20일선 3% 이내까지 왔다가 종가는 20일선 위
    near = (df["low"].iloc[i - 2:i + 1] <= df["ma20"].iloc[i - 2:i + 1] * 1.03).any()
    if near and r.close > r.ma20 and r.ma20 >= df["ma20"].iloc[i - 5]:
        hits.append("20일선 지지")
    # 3) 높은 저점: 최근 10일 저점 > 그 전 20일 저점
    recent_low = df["low"].iloc[i - 9:i + 1].min()
    prior_low = df["low"].iloc[i - 30:i - 9].min()
    if recent_low > prior_low:
        hits.append("저점이 높아짐")
    # 4) 거래량 터진 양봉
    if r.close > r.open and r.close > df["close"].iloc[i - 1] and r.volume >= r.vol20 * VOL_SPIKE:
        hits.append(f"거래량 {r.volume / r.vol20:.1f}배 양봉")
    # 5) RSI가 40 근처에서 다시 고개 듦
    rs3 = df["rsi"].iloc[i - 3:i + 1]
    if rs3.min() < 45 and r.rsi > rs3.min() + 3 and 38 <= r.rsi <= 60:
        hits.append(f"RSI 반등({r.rsi:.0f})")
    # 6) 골든크로스(20일선이 60일선 상향 돌파) 최근 5일 내
    cross = (df["ma20"].iloc[i - 5:i + 1] > df["ma60"].iloc[i - 5:i + 1]) & \
            (df["ma20"].shift(1).iloc[i - 5:i + 1] <= df["ma60"].shift(1).iloc[i - 5:i + 1])
    if cross.any():
        hits.append("골든크로스(20/60)")
    return hits


def _sell_checks(df: pd.DataFrame, i: int) -> list[str]:
    r = df.iloc[i]
    p = df.iloc[i - 1] if i > 0 else r
    hits = []
    if i < 61 or pd.isna(r.vol20):
        return hits
    # 1) 종가가 20일선 아래로 이탈
    if r.close < r.ma20 and p.close >= p.ma20:
        hits.append("20일선 종가 이탈")
    # 2) 고점 근처에서 거래량 터진 음봉 (세력 이탈 의심)
    if r.close < r.open and r.volume >= r.vol20 * 2 and r.high >= r.high20 * 0.97:
        hits.append("고점권 대량 음봉")
    # 3) RSI 과열(70↑) 후 꺾임
    if p.rsi >= 70 and r.rsi < 70:
        hits.append("RSI 과열 후 꺾임")
    # 4) 최근 10일 저점 이탈 (손절 라인)
    if r.close < df["low"].iloc[i - 10:i].min():
        hits.append("최근 10일 저점 이탈(손절)")
    # 5) 5일선이 20일선 아래로 (데드크로스)
    if r.ma5 < r.ma20 and p.ma5 >= p.ma20:
        hits.append("5/20 데드크로스")
    return hits


def analyze(df: pd.DataFrame) -> dict:
    """최근 날짜 기준 신호 요약."""
    d = add_indicators(df)
    i = len(d) - 1
    r = d.iloc[i]
    buy = _buy_checks(d, i)
    sell = _sell_checks(d, i)
    gap = (r.high52 - r.close) / r.high52 * 100 if r.high52 else np.nan
    if len(sell) >= SELL_MIN_SCORE:
        verdict = "매도 신호"
    elif len(buy) >= BUY_MIN_SCORE:
        verdict = "바닥 매수 신호"
    elif len(sell) == 1:
        verdict = "주의"
    elif len(buy) == 2:
        verdict = "관찰"
    else:
        verdict = "-"
    return {
        "date": r.date, "close": r.close, "rsi": round(r.rsi, 1),
        "high52": r.high52, "gap_to_high_pct": round(gap, 1),
        "near_high": bool(gap <= NEAR_HIGH_PCT),
        "buy": buy, "sell": sell, "verdict": verdict,
        "stop": float(d["low"].iloc[i - 9:i + 1].min()),
    }


def history(df: pd.DataFrame) -> pd.DataFrame:
    """과거 전 구간에 신호를 찍어서 '그때 신호가 나왔었나' 되돌아보기용."""
    d = add_indicators(df)
    buys, sells = [], []
    for i in range(len(d)):
        b, s = _buy_checks(d, i), _sell_checks(d, i)
        buys.append(", ".join(b) if len(b) >= BUY_MIN_SCORE else "")
        sells.append(", ".join(s) if len(s) >= SELL_MIN_SCORE else "")
    d["buy_signal"], d["sell_signal"] = buys, sells
    # 신호 다음 5·10일 수익률 (검증용)
    d["ret5"] = (d["close"].shift(-5) / d["close"] - 1) * 100
    d["ret10"] = (d["close"].shift(-10) / d["close"] - 1) * 100
    return d
