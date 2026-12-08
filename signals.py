"""일봉 기반 스윙 신호 엔진 (며칠 보유용) + 전체 종목 과거 데이터로 학습.

입력: date, open, high, low, close, volume (오래된 날짜 → 최근 순)
- 학습 전: 규칙 기반 (매수 조건 3개↑, 매도 2개↑)
- 학습 후: 각 조건이 떴을 때 사서 '매도 조건이 처음 뜰 때 팔았다면' 수익이 어땠는지로 가중치를 매기고,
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
MAX_HOLD = 60                  # 매도 조건이 안 뜨면 최대 며칠까지 들고 있다고 볼지
MODEL_FILE = Path(__file__).parent / "calibration.json"

BUY = {
    "b_vol_dry": "조정 때 거래량 감소",
    "b_ma20": "20일선 지지",
    "b_higher_low": "저점이 높아짐",
    "b_vol_bull": "거래량 터진 양봉",
    "b_rsi": "RSI 40대 반등",
    "b_gc": "골든크로스(20/60)",
    "b_near_high": "52주 신고가 5% 이내",
    "b_oversold": "급락·과매도 구간",
    "b_capit": "투매(대량 거래·긴 아래꼬리)",
    "b_reversal": "전날 고가 돌파 반등",
    "b_base_break": "횡보 박스 상단(전고점) 돌파",
    "b_retest": "돌파 후 눌림 → 재돌파",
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
    # --- 급락 후 반등(V자 바닥) 잡기 ---
    rng_ = (h - l).replace(0, np.nan)
    lower_wick = (np.minimum(o, c) - l) / rng_
    d["b_oversold"] = (r.rolling(5).min() < 32) | ((c / ma20).rolling(5).min() < 0.90)
    capit_day = (v >= vol20 * 2) & ((lower_wick >= 0.4) | (c / c.shift(1) - 1 <= -0.05))
    d["b_capit"] = capit_day.astype(float).rolling(5).max().eq(1)
    d["b_reversal"] = (c > h.shift(1)) & (c > o) & (c >= c.shift(1) * 1.015)
    d["capit_low"] = l.rolling(5).min()

    # --- 고점 찍고 몇 달 횡보 → 전고점 돌파 → 짧은 조정 → 재돌파 (연우 님 선호 패턴) ---
    old_top = h.shift(30).rolling(90, min_periods=40).max()     # 1~4개월 전에 찍은 고점 (오래된 저항선)
    recent = h.shift(1).rolling(29, min_periods=20).max()        # 최근 한 달 고점
    d["box_top"] = np.fmax(old_top, recent)
    d["box_bot"] = l.shift(1).rolling(60, min_periods=40).min()
    stayed_under = recent <= old_top * 1.03                      # 최근 한 달은 그 고점 밑에서 횡보
    depth = 1 - d["box_bot"] / d["box_top"]
    breakout = ((c > d["box_top"]) & (c.shift(1) <= d["box_top"].shift(1)) & stayed_under
                & depth.between(0.08, 0.45) & (v >= vol20 * 1.3))
    # 전고점이 며칠 전이었는지 (설명용)
    am = h.shift(30).rolling(90, min_periods=40).apply(np.argmax, raw=True)
    d["top_age"] = (h.shift(30).rolling(90, min_periods=40).count() - 1 - am) + 30
    d["b_base_break"] = breakout
    lvl = pd.Series(np.where(breakout, d["box_top"], np.nan), index=d.index).ffill(limit=30)
    since = pd.Series(np.where(breakout, 0.0, np.nan), index=d.index)
    since = since.ffill(limit=30).notna().astype(int).groupby(breakout.cumsum()).cumsum() - 1   # 돌파 후 며칠째
    d["break_lvl"] = lvl
    post_high = h.where(lvl.notna()).groupby(breakout.cumsum()).cummax()   # 돌파 후 찍은 최고가
    pulled = c.shift(1) <= post_high.shift(1) * 0.95                        # 어제까지 그 고점보다 5% 이상 눌려 있었음
    r0 = (lvl.notna() & (since >= 4) & pulled & (l.rolling(5).min() <= lvl * 1.05)
          & (c >= lvl * 0.97) & (c > h.shift(1)) & (c > o) & (c > lvl))
    d["b_retest"] = r0 & ~r0.shift(1, fill_value=False)                      # 재돌파 첫날만
    # 단기 과열: 이미 많이 오른 자리면 매수 신호 보류
    d["overheat"] = (c / ma20 > 1.15) | (r > 72) | (c / c.shift(20) > 1.30)

    d["s_ma20_break"] = (c < ma20) & (c.shift(1) >= ma20.shift(1))
    d["s_top_bear"] = (c < o) & (v >= vol20 * 2) & (h >= d["high20"] * 0.97)
    d["s_rsi_hot"] = (r.shift(1) >= 70) & (r < 70)
    d["s_low_break"] = c < l.shift(1).rolling(10).min()
    d["s_dead"] = (d["ma5"] < ma20) & (d["ma5"].shift(1) >= ma20.shift(1))

    d["valid"] = (d.index >= 61) & ma60.notna() & vol20.notna() & (v > 0)
    for k in list(BUY) + list(SELL):
        d[k] = d[k].fillna(False) & d["valid"]
    d["ret5"] = (c.shift(-5) / c - 1) * 100
    # 오늘 사서 → 다음에 매도 조건(하나라도)이 처음 뜨는 날 종가에 판다면 (최대 60거래일)
    n = len(d)
    ar = np.arange(n, dtype=float)
    sell_any = d[list(SELL)].any(axis=1).to_numpy()
    nxt = pd.Series(np.where(sell_any, ar, np.nan)).shift(-1).bfill().to_numpy()
    exit_i = np.fmin(nxt, ar + MAX_HOLD)
    exit_i = np.where(np.isnan(nxt) & (ar + MAX_HOLD > n - 1), np.nan, np.where(np.isnan(nxt), ar + MAX_HOLD, exit_i))
    exit_i = np.where(exit_i > n - 1, np.nan, exit_i)
    cv = c.to_numpy()
    ok = ~np.isnan(exit_i)
    ret = np.full(n, np.nan)
    ret[ok] = (cv[exit_i[ok].astype(int)] / cv[ok] - 1) * 100
    d["ret_exit"] = ret
    d["hold_days"] = np.where(ok, exit_i - ar, np.nan)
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


def rebound(d: pd.DataFrame) -> pd.Series:
    """급락 후 반등 신호: 과매도 구간 + 최근 투매 + 오늘 전날 고가를 뚫는 반등."""
    return d["b_oversold"] & d["b_capit"] & d["b_reversal"] & d["valid"]


def pattern_buy(d: pd.DataFrame) -> pd.Series:
    """패턴 매수: 급락 후 반등 / 박스 돌파 / 돌파 후 재돌파 (점수와 별개로 바로 신호)."""
    return (rebound(d) | d["b_base_break"] | d["b_retest"]) & d["valid"]


def verdicts(d: pd.DataFrame, model: dict | None) -> tuple[pd.Series, pd.Series]:
    bs, ss = score(d, model)
    bt = model["buy_threshold"] if model else BUY_MIN_RULES
    st = model["sell_threshold"] if model else SELL_MIN_RULES
    sell = (ss >= st) & d["valid"]
    # 단기 과열(20일선보다 15%↑, RSI 72↑, 20일간 30%↑)이면 매수 신호를 내지 않음 → 고점 추격 방지
    buy = ((((bs >= bt) & d["valid"]) | pattern_buy(d)) & ~d["overheat"].fillna(False)) & ~sell
    return buy, sell


def calibrate(frames: list[pd.DataFrame], min_n: int = 300) -> dict:
    """여러 종목의 과거 데이터를 모아 조건별로 '매도 조건 뜰 때까지 들고 있었을 때 수익'을 비교해 가중치와 기준선을 정함."""
    parts = []
    for df in frames:
        if len(df) < 120:
            continue
        f = flags(df)
        f = f[f["valid"] & f["ret_exit"].notna()]
        # 극단값(감자·병합 등 데이터 오류) 제외
        f = f[f["ret_exit"].between(-60, 150)]
        parts.append(f[list(BUY) + list(SELL) + ["ret_exit", "hold_days"]])
    allf = pd.concat(parts, ignore_index=True)
    base_avg, base_win = allf["ret_exit"].mean(), (allf["ret_exit"] > 0).mean() * 100

    def stat(mask):
        x = allf.loc[mask, "ret_exit"]
        return {"n": int(len(x)), "avg": round(float(x.mean()), 3) if len(x) else 0.0,
                "days": round(float(allf.loc[mask, "hold_days"].mean()), 1) if len(x) else 0.0,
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
            x = allf.loc[m, "ret_exit"]
            rows.append({"t": float(t), "n": int(m.sum()), "avg": float(x.mean()), "win": float((x > 0).mean() * 100),
                         "days": float(allf.loc[m, "hold_days"].mean())})
        if not rows:
            return float(grid[-1]), {}
        r = max(rows, key=lambda r: sign * r["avg"])
        return r["t"], {k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()}

    bt, bres = best(bs, +1)
    st, sres = best(ss, -1)
    model.update({
        "buy_threshold": bt, "sell_threshold": st, "buy_result": bres, "sell_result": sres,
        "base": {"avg": round(float(base_avg), 3), "win": round(float(base_win), 1), "n": int(len(allf))},
        "stocks": len(parts), "metric": "exit", "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    return model


def save_model(model: dict) -> None:
    try:
        MODEL_FILE.write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


# ---------------- 화면용 ----------------
def details(d: pd.DataFrame, i: int, keys: list[str]) -> list[str]:
    """조건마다 실제 숫자를 넣은 설명."""
    r, p = d.iloc[i], d.iloc[max(i - 1, 0)]
    f = lambda x: f"{x:,.0f}원"  # noqa: E731
    vr = r.volume / r.vol20 if r.vol20 else 0
    out = []
    for k in keys:
        if k == "b_vol_dry":
            w = d["volume"].iloc[max(i - 6, 0):i].mean()
            out.append(f"최근 조정 6일 동안 거래량이 평소의 {w / r.vol20 * 100:.0f}% 수준으로 줄어 → 파는 사람이 별로 없었어요")
        elif k == "b_ma20":
            out.append(f"20일선({f(r.ma20)}) 근처까지 내려왔다가 그 위({f(r.close)})에서 마감 → 지지선 역할을 했어요")
        elif k == "b_higher_low":
            lo1 = d["low"].iloc[max(i - 9, 0):i + 1].min()
            lo0 = d["low"].iloc[max(i - 30, 0):max(i - 9, 1)].min()
            out.append(f"최근 저점 {f(lo1)}이 그 전 저점 {f(lo0)}보다 높아요 → 바닥을 높여가는 중이에요")
        elif k == "b_vol_bull":
            out.append(f"거래량이 20일 평균의 {vr:.1f}배로 터지면서 {((r.close / p.close) - 1) * 100:+.1f}% 양봉 → 큰 매수세가 들어왔어요")
        elif k == "b_rsi":
            rmin = d["rsi"].iloc[max(i - 3, 0):i + 1].min()
            out.append(f"RSI가 {rmin:.0f}까지 내려갔다가 {r.rsi:.0f}로 반등 → 과매도에서 벗어나는 중이에요")
        elif k == "b_gc":
            out.append(f"20일선({f(r.ma20)})이 60일선({f(r.ma60)})을 위로 뚫었어요(골든크로스) → 중기 추세가 위로 돌았어요")
        elif k == "b_near_high":
            out.append(f"52주 신고가 {f(r.high52)}까지 {(r.high52 / r.close - 1) * 100:.1f}% 남음 → 위에서 물려 있는 매물이 적어요")
        elif k == "b_oversold":
            out.append(f"최근 5일 RSI 최저 {d['rsi'].iloc[max(i - 4, 0):i + 1].min():.0f}, 20일선보다 "
                       f"{(1 - (d['close'] / d['ma20']).iloc[max(i - 4, 0):i + 1].min()) * 100:.0f}%까지 빠졌어요 → 단기로 과하게 떨어진 구간이에요")
        elif k == "b_capit":
            out.append(f"최근 5일 안에 거래량이 터지며 {f(r.capit_low)}까지 찍고 말려 올라간 날이 있어요 → 던질 사람은 다 던진 '투매' 흔적이에요")
        elif k == "b_reversal":
            out.append(f"오늘 종가({f(r.close)})가 전날 고가({f(p.high)})를 넘었어요({((r.close / p.close) - 1) * 100:+.1f}%) → 반등이 시작됐다는 확인 신호예요")
        elif k == "b_base_break":
            out.append(f"{int(r.top_age)}일 전 고점 {f(r.box_top)}을 넘지 못하고 횡보하다가 오늘 {f(r.close)}로 돌파했어요"
                       f"(거래량 {vr:.1f}배) → 오래 묶여 있던 매물을 다 소화하고 새 구간으로 올라선 신호예요")
        elif k == "b_retest":
            out.append(f"최근 {f(r.break_lvl)} 돌파 뒤 그 근처까지 눌렸다가 오늘 전날 고가를 다시 넘었어요 → "
                       f"돌파 자리가 지지선으로 바뀐 걸 확인한 재돌파예요")
        elif k == "s_ma20_break":
            out.append(f"종가 {f(r.close)}가 20일선({f(r.ma20)}) 아래로 내려갔어요 → 단기 추세가 꺾였어요")
        elif k == "s_top_bear":
            out.append(f"고점 근처에서 거래량 {vr:.1f}배 음봉({((r.close / p.close) - 1) * 100:+.1f}%) → 큰손이 팔고 나간 흔적이에요")
        elif k == "s_rsi_hot":
            out.append(f"RSI가 {p.rsi:.0f}(과열)에서 {r.rsi:.0f}로 꺾였어요 → 단기 고점일 가능성")
        elif k == "s_low_break":
            lo = d["low"].iloc[max(i - 10, 0):i].min()
            out.append(f"최근 10일 저점 {f(lo)}을 깨고 {f(r.close)}에 마감 → 손절 라인 이탈이에요")
        elif k == "s_dead":
            out.append(f"5일선({f(r.ma5)})이 20일선({f(r.ma20)}) 아래로 내려갔어요(데드크로스)")
    return out


def analyze(df: pd.DataFrame, model: dict | None = None) -> dict:
    d = flags(df)
    buy_v, sell_v = verdicts(d, model)
    i = len(d) - 1
    r = d.iloc[i]
    is_rebound = bool(rebound(d).iloc[i]) and not bool(sell_v.iloc[i])
    pat = ("돌파 후 재돌파" if r.b_retest else "박스 돌파" if r.b_base_break else "급락 후 반등" if is_rebound
           else "눌림목") if bool(buy_v.iloc[i]) else ""
    overheat = bool(r.overheat) if r.overheat == r.overheat else False
    buy = [BUY[k] for k in BUY if r[k]]
    sell = [SELL[k] for k in SELL if r[k]]
    gap = (r.high52 - r.close) / r.high52 * 100 if r.high52 else np.nan
    if sell_v.iloc[i]:
        verdict = "매도 신호"
    elif buy_v.iloc[i]:
        verdict = "바닥 매수 신호"
    elif bool(r.overheat) and len(buy) >= 2:
        verdict = "과열(매수 보류)"
    elif sell:
        verdict = "주의"
    elif len(buy) >= 2:
        verdict = "관찰"
    else:
        verdict = "-"
    return {"date": r.date, "close": float(r.close), "rsi": float(r.rsi), "high52": float(r.high52),
            "gap_to_high_pct": round(float(gap), 1), "near_high": bool(r.b_near_high),
            "buy": buy, "sell": sell, "verdict": verdict,
            "stop": (float(r.capit_low) if is_rebound else float(r.break_lvl) * 0.97 if pat in ("박스 돌파", "돌파 후 재돌파")
                     else float(r.stop)),
            "rebound": is_rebound, "pattern": pat, "overheat": overheat,
            "detail_map": {k: details(d, i, [k])[0] for k in list(BUY) + list(SELL) if r[k]},
            "buy_detail": details(d, i, [k for k in BUY if r[k]]),
            "sell_detail": details(d, i, [k for k in SELL if r[k]]),
            "chg": float((r.close / d["close"].iloc[i - 1] - 1) * 100) if i > 0 else 0.0}


def history(df: pd.DataFrame, model: dict | None = None) -> pd.DataFrame:
    d = flags(df)
    buy_v, sell_v = verdicts(d, model)
    d["buy_signal"] = [", ".join(BUY[k] for k in BUY if row[k]) if b else "" for (_, row), b in zip(d.iterrows(), buy_v)]
    d["sell_signal"] = [", ".join(SELL[k] for k in SELL if row[k]) if s else "" for (_, row), s in zip(d.iterrows(), sell_v)]
    d["detail"] = [" / ".join(details(d, i, [k for k in (BUY if b else SELL) if d.iloc[i][k]])) if (b or s) else ""
                   for i, (b, s) in enumerate(zip(buy_v, sell_v))]
    return d


WHY = {
    "b_vol_dry": "빠질 때 거래량이 줄어 파는 힘이 약해짐",
    "b_ma20": "20일선 근처에서 더 안 빠지고 버팀",
    "b_higher_low": "저점이 점점 높아지는 중",
    "b_vol_bull": "오늘 거래량이 평소보다 크게 늘며 양봉",
    "b_rsi": "RSI가 40대에서 다시 반등",
    "b_gc": "20일선이 60일선을 뚫음(골든크로스)",
    "b_near_high": "52주 신고가가 코앞이라 위에 물량이 적음",
    "b_oversold": "단기로 과하게 떨어진 구간",
    "b_capit": "투매(대량 거래) 흔적",
    "b_reversal": "전날 고가를 뚫는 반등",
    "b_base_break": "몇 달 횡보 끝에 전고점 돌파",
    "b_retest": "돌파 후 눌렸다가 재돌파",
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
        if a.get("pattern") in ("박스 돌파", "돌파 후 재돌파"):
            tail = (f"{a['pattern']} 신호예요. 돌파한 자리({a['stop'] / 0.97:,.0f}원) 아래로 다시 내려가면(-3%) "
                    f"가짜 돌파로 보고 손절하는 게 원칙이에요.")
        elif a.get("rebound"):
            tail = f"급락 후 반등 신호예요. 투매 때 찍은 저점({a['stop']:,.0f}원)을 깨면 바로 손절하는 게 원칙이에요."
    elif a["verdict"] == "매도 신호":
        keys, res, tail = keys_s, (model or {}).get("sell_result", {}), "매도·손절을 고려할 때예요."
    else:
        return ""
    if model:   # 학습에서 효과가 컸던 조건부터
        side = model["buy"] if a["verdict"] == "바닥 매수 신호" else model["sell"]
        keys = sorted(keys, key=lambda k: -side.get(k, {}).get("w", 0))
    dm = a.get("detail_map", {})
    first = ["b_retest", "b_base_break", "b_capit", "b_oversold", "b_reversal"]
    keys = [k for k in first if k in keys] + [k for k in keys if k not in first]
    lines = [dm.get(k, WHY[k]) for k in keys]
    txt = "\n".join(f"• {x}" for x in lines[:4]) + f"\n→ {tail}"
    if res:
        if model.get("metric") == "exit":
            txt += (f" 과거 같은 신호 {res.get('n', 0):,}번: 사서 매도 신호까지 평균 {res.get('days', 0):.0f}일 보유, "
                    f"평균 {res.get('avg', 0):+.1f}%, 수익 난 확률 {res.get('win', 0):.0f}%.")
        else:
            txt += " (학습을 다시 돌리면 '매도 신호까지 보유' 기준 성과가 나와요.)"
    return txt
