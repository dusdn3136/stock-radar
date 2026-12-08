"""일봉 기반 스윙 신호 엔진 (며칠 보유용) + 전체 종목 과거 데이터로 학습.

입력: date, open, high, low, close, volume (오래된 날짜 → 최근 순)
- 학습 전: 규칙 기반 (매수 조건 3개↑, 매도 2개↑)
- 학습 후: 각 조건이 과거에 실제로 '10일 뒤 수익률'을 얼마나 올렸는지/내렸는지로 가중치를 매기고,
  과거 성과가 가장 좋았던 점수 기준선을 넘을 때만 신호
신호는 참고용입니다. 손절 기준을 꼭 같이 쓰세요.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

NEAR_HIGH_PCT = 5.0
VOL_SPIKE = 1.5
BUY_MIN_RULES = 3
SELL_MIN_RULES = 2
HOLD = 10                      # 며칠 뒤 수익률로 평가할지
MODEL_FILE = Path(__file__).parent / "calibration.json"

BUY = {
    "b_vol_dry": "조정 때 거래량 감소",
    "b_ma20": "20일선 지지",
    "b_higher_low": "저점이 높아짐",
    "b_vol_bull": "거래량 터진 양봉",
    "b_rsi": "RSI 40대 반등",
    "b_gc": "골든크로스(20/60)",
    "b_near_high": "52주 신고가 5% 이내",
}
SELL = {
    "s_ma20_break": "20일선 종가 이탈",
    "s_top_bear": "고점권 대량 음봉",
    "s_rsi_hot": "RSI 과열 후 꺾임",
    "s_low_break": "최근 10일 저점 이탈",
    "s_dead": "5/20 데드크로스",
}


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50)


def flags(df: pd.DataFrame) -> pd.DataFrame:
    """모든 날짜에 대해 각 조건이 켜졌는지(True/False) 한 번에 계산."""
    d = df.copy().reset_index(drop=True)
    o, h, l, c, v = d["open"], d["high"], d["low"], d["close"], d["volume"]
    d["ma5"], d["ma20"], d["ma60"] = c.rolling(5).mean(), c.rolling(20).mean(), c.rolling(60).mean()
    d["vol20"] = v.rolling(20).mean().shift(1)
    d["rsi"] = rsi(c)
    d["high52"] = h.rolling(250, min_periods=60).max()
    d["high20"] = h.rolling(20).max()
    d["stop"] = l.rolling(10).min()
    ma20, ma60, vol20, r = d["ma20"], d["ma60"], d["vol20"], d["rsi"]

    d["b_vol_dry"] = (c.shift(1) <= c.shift(6)) & (v.shift(1).rolling(6).mean() < vol20 * 0.8)
    d["b_ma20"] = (l <= ma20 * 1.03).astype(float).rolling(3).max().eq(1) & (c > ma20) & (ma20 >= ma20.shift(5))
    d["b_higher_low"] = l.rolling(10).min() > l.shift(10).rolling(21).min()
    d["b_vol_bull"] = (c > o) & (c > c.shift(1)) & (v >= vol20 * VOL_SPIKE)
    rmin = r.rolling(4).min()
    d["b_rsi"] = (rmin < 45) & (r > rmin + 3) & r.between(38, 60)
    gc = (ma20 > ma60) & (ma20.shift(1) <= ma60.shift(1))
    d["b_gc"] = gc.astype(float).rolling(6).max().eq(1)
    d["b_near_high"] = c >= d["high52"] * (1 - NEAR_HIGH_PCT / 100)

    d["s_ma20_break"] = (c < ma20) & (c.shift(1) >= ma20.shift(1))
    d["s_top_bear"] = (c < o) & (v >= vol20 * 2) & (h >= d["high20"] * 0.97)
    d["s_rsi_hot"] = (r.shift(1) >= 70) & (r < 70)
    d["s_low_break"] = c < l.shift(1).rolling(10).min()
    d["s_dead"] = (d["ma5"] < ma20) & (d["ma5"].shift(1) >= ma20.shift(1))

    d["valid"] = (d.index >= 61) & ma60.notna() & vol20.notna() & (v > 0)
    for k in list(BUY) + list(SELL):
        d[k] = d[k].fillna(False) & d["valid"]
    d["ret5"] = (c.shift(-5) / c - 1) * 100
    d["ret10"] = (c.shift(-HOLD) / c - 1) * 100
    return d


# ---------------- 학습 모델 ----------------
def load_model() -> dict | None:
    try:
        return json.loads(MODEL_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def score(d: pd.DataFrame, model: dict | None) -> tuple[pd.Series, pd.Series]:
    if not model:
        return d[list(BUY)].sum(axis=1).astype(float), d[list(SELL)].sum(axis=1).astype(float)
    bs = sum(d[k] * model["buy"][k]["w"] for k in BUY if k in model["buy"])
    ss = sum(d[k] * model["sell"][k]["w"] for k in SELL if k in model["sell"])
    return bs, ss


def verdicts(d: pd.DataFrame, model: dict | None) -> tuple[pd.Series, pd.Series]:
    bs, ss = score(d, model)
    bt = model["buy_threshold"] if model else BUY_MIN_RULES
    st = model["sell_threshold"] if model else SELL_MIN_RULES
    return (bs >= bt) & d["valid"], (ss >= st) & d["valid"]


def calibrate(frames: list[pd.DataFrame], min_n: int = 300) -> dict:
    """여러 종목의 과거 데이터를 모아 조건별로 '10일 뒤 수익률'을 비교해 가중치와 기준선을 정함."""
    parts = []
    for df in frames:
        if len(df) < 120:
            continue
        f = flags(df)
        f = f[f["valid"] & f["ret10"].notna()]
        # 극단값(감자·병합 등 데이터 오류) 제외
        f = f[f["ret10"].between(-60, 150)]
        parts.append(f[list(BUY) + list(SELL) + ["ret10"]])
    allf = pd.concat(parts, ignore_index=True)
    base_avg, base_win = allf["ret10"].mean(), (allf["ret10"] > 0).mean() * 100

    def stat(mask):
        x = allf.loc[mask, "ret10"]
        return {"n": int(len(x)), "avg": round(float(x.mean()), 3) if len(x) else 0.0,
                "win": round(float((x > 0).mean() * 100), 1) if len(x) else 0.0}

    buy, sell = {}, {}
    for k in BUY:
        s = stat(allf[k])
        s["edge"] = round(s["avg"] - base_avg, 3)
        buy[k] = s
    for k in SELL:
        s = stat(allf[k])
        s["edge"] = round(s["avg"] - base_avg, 3)
        sell[k] = s
    # 가중치: 평균보다 수익이 좋았던(매수) / 나빴던(매도) 정도. 표본이 너무 적으면 0
    bmax = max([max(v["edge"], 0) for v in buy.values()] + [1e-9])
    smax = max([max(-v["edge"], 0) for v in sell.values()] + [1e-9])
    for v in buy.values():
        v["w"] = round(max(v["edge"], 0) / bmax, 3) if v["n"] >= min_n else 0.0
    for v in sell.values():
        v["w"] = round(max(-v["edge"], 0) / smax, 3) if v["n"] >= min_n else 0.0

    model = {"buy": buy, "sell": sell}
    bs, ss = score(allf, model)

    def best(sc, sign):
        grid = sorted(set(np.round(np.quantile(sc[sc > 0], np.linspace(0.5, 0.995, 40)), 3))) if (sc > 0).any() else [1.0]
        rows = []
        for t in grid:
            m = sc >= t
            if m.sum() < min_n or m.sum() > len(allf) * 0.05:   # 너무 자주 뜨는 신호는 제외 (상위 5% 날만)
                continue
            x = allf.loc[m, "ret10"]
            rows.append({"t": float(t), "n": int(m.sum()), "avg": float(x.mean()), "win": float((x > 0).mean() * 100)})
        if not rows:
            return float(grid[-1]), {}
        r = max(rows, key=lambda r: sign * r["avg"])
        return r["t"], {k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()}

    bt, bres = best(bs, +1)
    st, sres = best(ss, -1)
    model.update({
        "buy_threshold": bt, "sell_threshold": st, "buy_result": bres, "sell_result": sres,
        "base": {"avg": round(float(base_avg), 3), "win": round(float(base_win), 1), "n": int(len(allf))},
        "stocks": len(parts), "hold_days": HOLD, "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    return model


def save_model(model: dict) -> None:
    try:
        MODEL_FILE.write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


# ---------------- 화면용 ----------------
def analyze(df: pd.DataFrame, model: dict | None = None) -> dict:
    d = flags(df)
    buy_v, sell_v = verdicts(d, model)
    i = len(d) - 1
    r = d.iloc[i]
    buy = [BUY[k] for k in BUY if r[k]]
    sell = [SELL[k] for k in SELL if r[k]]
    gap = (r.high52 - r.close) / r.high52 * 100 if r.high52 else np.nan
    if sell_v.iloc[i]:
        verdict = "매도 신호"
    elif buy_v.iloc[i]:
        verdict = "바닥 매수 신호"
    elif sell:
        verdict = "주의"
    elif len(buy) >= 2:
        verdict = "관찰"
    else:
        verdict = "-"
    return {"date": r.date, "close": float(r.close), "rsi": float(r.rsi), "high52": float(r.high52),
            "gap_to_high_pct": round(float(gap), 1), "near_high": bool(r.b_near_high),
            "buy": buy, "sell": sell, "verdict": verdict, "stop": float(r.stop)}


def history(df: pd.DataFrame, model: dict | None = None) -> pd.DataFrame:
    d = flags(df)
    buy_v, sell_v = verdicts(d, model)
    d["buy_signal"] = [", ".join(BUY[k] for k in BUY if row[k]) if b else "" for (_, row), b in zip(d.iterrows(), buy_v)]
    d["sell_signal"] = [", ".join(SELL[k] for k in SELL if row[k]) if s else "" for (_, row), s in zip(d.iterrows(), sell_v)]
    return d


WHY = {
    "b_vol_dry": "빠질 때 거래량이 줄어 파는 힘이 약해짐",
    "b_ma20": "20일선 근처에서 더 안 빠지고 버팀",
    "b_higher_low": "저점이 점점 높아지는 중",
    "b_vol_bull": "오늘 거래량이 평소보다 크게 늘며 양봉",
    "b_rsi": "RSI가 40대에서 다시 반등",
    "b_gc": "20일선이 60일선을 뚫음(골든크로스)",
    "b_near_high": "52주 신고가가 코앞이라 위에 물량이 적음",
    "s_ma20_break": "종가가 20일선 아래로 이탈",
    "s_top_bear": "고점 근처에서 거래량 실린 음봉",
    "s_rsi_hot": "RSI가 과열(70)을 찍고 꺾임",
    "s_low_break": "최근 10일 저점을 깨고 하락",
    "s_dead": "5일선이 20일선 아래로 꺾임",
}


def reason(a: dict, model: dict | None) -> str:
    """신호 이유를 한두 문장으로."""
    keys_b = [k for k, v in BUY.items() if v in a["buy"]]
    keys_s = [k for k, v in SELL.items() if v in a["sell"]]
    if a["verdict"] == "바닥 매수 신호":
        keys, res, tail = keys_b, (model or {}).get("buy_result", {}), "바닥 매수 신호예요."
    elif a["verdict"] == "매도 신호":
        keys, res, tail = keys_s, (model or {}).get("sell_result", {}), "매도·손절을 고려할 때예요."
    else:
        return ""
    if model:   # 학습에서 효과가 컸던 조건부터
        side = model["buy"] if a["verdict"] == "바닥 매수 신호" else model["sell"]
        keys = sorted(keys, key=lambda k: -side.get(k, {}).get("w", 0))
    parts = [WHY[k] for k in keys[:3]]
    txt = (" · ".join(parts) + " → " if parts else "") + tail
    if res:
        txt += f" 과거 같은 신호 {res.get('n', 0):,}번 뒤 10일 평균 {res.get('avg', 0):+.1f}%, 오른 확률 {res.get('win', 0):.0f}%였어요."
    return txt
