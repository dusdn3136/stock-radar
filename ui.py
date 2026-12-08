"""화면 디자인: 휴대폰 우선, 다크 네이비 + 상승 빨강 / 하락 파랑 (국내 증권앱 관례)."""
from __future__ import annotations

from datetime import date, datetime
from html import escape as esc

UP, DOWN, FLAT = "#ff5a5f", "#4f8cff", "#8b95a7"

CSS = """
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css');
:root{--bg:#0b1220;--card:#131c2e;--card2:#1a2540;--line:#24314f;--ink:#eef2f8;--sub:#8b95a7;--up:#ff5a5f;--down:#4f8cff;--gold:#ffc24b}
html,body,.stApp,.stApp p,.stApp label,.stApp input,.stApp textarea,.stApp button,.stApp summary,.stApp h1,.stApp h2,.stApp h3{font-family:Pretendard,-apple-system,'Apple SD Gothic Neo',sans-serif!important}
[data-testid=stIconMaterial],.material-symbols-rounded,[data-testid=stExpanderIcon]{font-family:'Material Symbols Rounded'!important}
.stApp{background:var(--bg)}
header[data-testid=stHeader]{background:transparent}
.block-container{padding:0.6rem 0.9rem 4rem;max-width:860px}
.stTabs [data-baseweb=tab-list]{gap:4px;overflow-x:auto;flex-wrap:nowrap;scrollbar-width:none;border-bottom:1px solid var(--line)}
.stTabs [data-baseweb=tab]{padding:10px 12px;font-size:15px;font-weight:600;color:var(--sub);white-space:nowrap}
.stTabs [aria-selected=true]{color:var(--ink)!important}
.stTabs [data-baseweb=tab-highlight]{background:var(--up)}
.stButton,.stButton>div{width:100%}
.stButton button{border-radius:12px;min-height:48px;font-weight:700;width:100%!important;font-size:16px}
textarea,input{border-radius:10px!important}
.r-top{display:flex;justify-content:space-between;align-items:flex-end;margin:4px 0 10px}
.r-top h1{font-size:26px;font-weight:800;letter-spacing:-.02em;margin:0;padding:0;color:var(--ink)}
.r-top .st{font-size:13px;color:var(--sub);text-align:right;line-height:1.4}
.r-dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px;vertical-align:1px}
.r-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-bottom:12px}
.r-q{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:12px 14px 6px;overflow:hidden}
.r-q .n{font-size:13px;color:var(--sub);font-weight:600}
.r-q .p{font-size:22px;font-weight:800;letter-spacing:-.02em;color:var(--ink);margin-top:2px;font-variant-numeric:tabular-nums}
.r-q .c{font-size:14px;font-weight:700;font-variant-numeric:tabular-nums}
.r-q svg{display:block;width:100%;height:38px;margin-top:4px}
.r-call{border-radius:16px;padding:14px 16px;margin:4px 0 16px;font-size:16px;line-height:1.5;color:var(--ink);font-weight:600}
.r-call small{display:block;font-weight:500;color:var(--sub);font-size:13px;margin-top:4px}
.r-h{font-size:18px;font-weight:800;color:var(--ink);margin:20px 0 10px;letter-spacing:-.01em}
.r-ev{display:grid;grid-template-columns:62px minmax(0,1fr);gap:12px;padding:12px 0;border-bottom:1px solid var(--line)}
.r-ev .d{font-size:15px;font-weight:800;color:var(--ink);line-height:1.2}
.r-ev .d span{display:block;font-size:12px;color:var(--sub);font-weight:600;margin-top:3px}
.r-ev .t{font-size:15px;font-weight:700;color:var(--ink);line-height:1.35}
.r-ev .m{font-size:13px;color:var(--sub);margin-top:3px;line-height:1.45}
.pill{display:inline-block;font-size:11.5px;font-weight:700;padding:2px 7px;border-radius:999px;margin-right:6px;vertical-align:1px}
.p-us{background:#22305a;color:#9db8ff}.p-kr{background:#3a2230;color:#ff9aa6}
.p-dd{background:var(--gold);color:#1b1300}
.p-imp{background:#3b2d12;color:var(--gold)}
.r-card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin-bottom:10px}
.r-card .hd{display:flex;justify-content:space-between;align-items:center;gap:8px}
.r-card .nm{font-size:17px;font-weight:800;color:var(--ink)}
.r-card .cd{font-size:12px;color:var(--sub);margin-left:6px;font-weight:600}
.r-card .px{font-size:15px;font-weight:700;color:var(--ink);font-variant-numeric:tabular-nums;white-space:nowrap}
.v{font-size:13px;font-weight:800;padding:4px 10px;border-radius:999px;white-space:nowrap}
.v-buy{background:var(--up);color:#fff}.v-sell{background:var(--down);color:#fff}
.v-watch{background:#3a2a2c;color:#ffb3b6}.v-warn{background:#1f2c4a;color:#a9c4ff}.v-none{background:var(--card2);color:var(--sub)}
.chips{margin-top:10px;display:flex;flex-wrap:wrap;gap:6px}
details.solo summary{cursor:pointer;color:var(--sub);font-size:14px;font-weight:700;margin:14px 0 6px}
.chip{font-size:12.5px;font-weight:600;padding:4px 9px;border-radius:8px;background:var(--card2);color:var(--ink)}
.chip.b{background:rgba(255,90,95,.14);color:#ffb0b3}.chip.s{background:rgba(79,140,255,.15);color:#b4ccff}
.hi{margin-top:12px}
.hi .lb{display:flex;justify-content:space-between;font-size:12.5px;color:var(--sub);font-weight:600}
.hi .bar{height:8px;background:var(--card2);border-radius:99px;margin-top:5px;overflow:hidden}
.hi .bar i{display:block;height:100%;border-radius:99px}
.foot{font-size:12.5px;color:var(--sub);margin-top:10px}
.sec{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin-bottom:10px}
.sec .top{display:flex;justify-content:space-between;align-items:baseline}
.sec .tn{font-size:17px;font-weight:800;color:var(--ink)}
.sec .ta{font-size:20px;font-weight:800;color:var(--up);font-variant-numeric:tabular-nums}
.sec .ts{font-size:12.5px;color:var(--sub);margin-top:2px}
.row{display:grid;grid-template-columns:minmax(0,7em) minmax(0,1fr) auto;gap:10px;align-items:center;margin-top:9px}
.row .a{font-size:14px;font-weight:700;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .bar{height:10px;background:var(--card2);border-radius:99px;overflow:hidden}
.row .bar i{display:block;height:100%;background:linear-gradient(90deg,#c9373c,var(--up));border-radius:99px}
.row .c{font-size:14px;font-weight:800;color:var(--up);font-variant-numeric:tabular-nums;white-space:nowrap}
.verdict{border-radius:16px;padding:14px 16px;font-size:16px;font-weight:700;line-height:1.5;color:var(--ink)}
.verdict small{display:block;font-weight:500;font-size:14px;color:#c9d1de;margin-top:4px}
.empty{padding:28px 10px;text-align:center;color:var(--sub);font-size:14px;border:1px dashed var(--line);border-radius:16px}
.kpi{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:8px 0 6px}
.kpi div{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:10px 12px}
.kpi b{display:block;font-size:20px;font-weight:800;color:var(--ink);font-variant-numeric:tabular-nums}
.kpi span{font-size:12px;color:var(--sub);font-weight:600}
</style>
"""

WEEK = "월화수목금토일"


def col(x: float | None) -> str:
    if x is None:
        return FLAT
    return UP if x > 0 else DOWN if x < 0 else FLAT


def market_status(now: datetime) -> tuple[str, str]:
    wd, hm = now.weekday(), now.hour * 100 + now.minute
    if wd >= 5:
        return "주말 휴장", FLAT
    if 900 <= hm < 1530:
        return "정규장 진행 중", UP
    if hm >= 1800 or hm < 600:
        return "야간선물 · 미국장 시간", "#ffc24b"
    return "장 마감", FLAT


def top(now: datetime) -> str:
    s, c = market_status(now)
    return (f"<div class='r-top'><h1>Mallang Signal</h1><div class='st'>"
            f"<span class='r-dot' style='background:{c}'></span>{s}<br>"
            f"{now.month}월 {now.day}일 ({WEEK[now.weekday()]}) {now:%H:%M}</div></div>")


def spark(values: list[float], color: str) -> str:
    if len(values) < 2:
        return "<svg></svg>"
    lo, hi = min(values), max(values)
    rng = (hi - lo) or 1
    n = len(values) - 1
    pts = " ".join(f"{i / n * 100:.2f},{36 - (v - lo) / rng * 32:.2f}" for i, v in enumerate(values))
    return (f"<svg viewBox='0 0 100 38' preserveAspectRatio='none'>"
            f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='2' "
            f"vector-effect='non-scaling-stroke' stroke-linejoin='round'/></svg>")


def quote_card(name: str, q: dict | None, series: list[float] | None = None, invert: bool = False) -> str:
    if not q:
        return f"<div class='r-q'><div class='n'>{esc(name)}</div><div class='p'>-</div><div class='c'>데이터 없음</div></div>"
    c = col(-q["chg_pct"] if invert else q["chg_pct"])
    arrow = "▲" if q["chg_pct"] > 0 else "▼" if q["chg_pct"] < 0 else ""
    return (f"<div class='r-q'><div class='n'>{esc(name)}</div><div class='p'>{q['price']:,.2f}</div>"
            f"<div class='c' style='color:{c}'>{arrow} {q['chg_pct']:+.2f}%</div>"
            f"{spark(series or [], c)}</div>")


def call(msg: str, color: str, sub: str = "") -> str:
    c = {"red": DOWN, "green": UP, "gray": FLAT}.get(color, color)  # 악재=파랑, 호재=빨강
    return (f"<div class='r-call' style='background:linear-gradient(90deg,{c}26,{c}0d);border-left:4px solid {c}'>"
            f"{esc(msg)}{f'<small>{esc(sub)}</small>' if sub else ''}</div>")


def dday(d: str) -> str:
    n = (date.fromisoformat(d) - date.today()).days
    return "오늘" if n == 0 else "내일" if n == 1 else f"D-{n}"


def event(d: str, t: str, c: str, title: str, imp: int, note: str) -> str:
    dt = date.fromisoformat(d)
    flag = "<span class='pill p-us'>미국</span>" if c == "US" else "<span class='pill p-kr'>한국</span>"
    dd = dday(d)
    ddp = f"<span class='pill p-dd'>{dd}</span>" if dd in ("오늘", "내일") else ""
    star = "<span class='pill p-imp'>중요</span>" if imp >= 3 else ""
    return (f"<div class='r-ev'><div class='d'>{dt.month}/{dt.day}<span>{WEEK[dt.weekday()]} {esc(t)}</span></div>"
            f"<div><div class='t'>{ddp}{flag}{star}{esc(title)}</div>"
            f"{f'<div class=m>{esc(note)}</div>' if note else ''}</div></div>")


VCLS = {"바닥 매수 신호": "v-buy", "매도 신호": "v-sell", "관찰": "v-watch", "주의": "v-warn"}


def signal_card(code: str, name: str, theme: str, a: dict) -> str:
    v = a["verdict"] if a["verdict"] != "-" else "신호 없음"
    gap = max(0.0, a["gap_to_high_pct"])
    fill = max(4.0, 100 - gap * 2)            # 신고가 50% 아래면 0, 신고가면 100
    hc = "#ffc24b" if a["near_high"] else "#5b6b8c"
    chips = "".join(f"<span class='chip b'>{esc(x)}</span>" for x in a["buy"]) + \
            "".join(f"<span class='chip s'>{esc(x)}</span>" for x in a["sell"])
    th = f"<span class='chip'>{esc(theme)}</span>" if theme else ""
    return (f"<div class='r-card'><div class='hd'><div><span class='nm'>{esc(name or code)}</span>"
            f"<span class='cd'>{esc(code)}</span></div><span class='v {VCLS.get(v, 'v-none')}'>{esc(v)}</span></div>"
            f"<div class='chips'>{th}{chips or '<span class=chip>조건 충족 없음</span>'}</div>"
            f"<div class='hi'><div class='lb'><span>52주 신고가까지 {gap:.1f}%</span>"
            f"<span>{a['close']:,.0f}원 / RSI {a['rsi']:.0f}</span></div>"
            f"<div class='bar'><i style='width:{fill:.0f}%;background:{hc}'></i></div></div>"
            f"<div class='foot'>손절 기준 {a['stop']:,.0f}원 (최근 10일 저점)</div></div>")


def sector_block(name: str, rows: list[dict], total: int | None = None) -> str:
    avg = sum(r["chg_pct"] for r in rows) / len(rows)
    mx = max(r["chg_pct"] for r in rows) or 1
    body = "".join(
        f"<div class='row'><span class='a'>{esc(r['name'])}</span><span class='bar'><i style='width:{r['chg_pct'] / mx * 100:.0f}%'></i></span>"
        f"<span class='c'>+{r['chg_pct']:.1f}%</span></div>" for r in rows)
    amt = sum(r.get("amount_eok", 0) for r in rows)
    return (f"<div class='sec'><div class='top'><span class='tn'>{esc(name)}</span><span class='ta'>+{avg:.1f}%</span></div>"
            f"<div class='ts'>{f'{total}종목 중 ' if total else ''}{len(rows)}종목 +5% 이상 · 거래대금 {amt:,.0f}억</div>{body}</div>")


def verdict(head: str, body: str, color: str) -> str:
    c = {"red": DOWN, "green": UP, "gray": FLAT}[color]
    return (f"<div class='verdict' style='background:{c}22;border:1px solid {c}66'>"
            f"{esc(head)}<small>{esc(body)}</small></div>")


def kpi(items: list[tuple[str, str]]) -> str:
    return "<div class='kpi'>" + "".join(f"<div><b>{esc(v)}</b><span>{esc(k)}</span></div>" for k, v in items) + "</div>"


def empty(msg: str) -> str:
    return f"<div class='empty'>{esc(msg)}</div>"


def edge_bars(title: str, rows: list[tuple[str, float, float, int]]) -> str:
    """조건별로 '아무 날이나 샀을 때'보다 10일 뒤 수익률이 몇 %p 좋았는지(빨강)/나빴는지(파랑)."""
    mx = max([abs(e) for _, e, _, _ in rows] + [1e-9])
    body = ""
    for name, e, win, n in sorted(rows, key=lambda r: -r[1]):
        c = UP if e > 0 else DOWN
        w = abs(e) / mx * 50
        bar = (f"<i style='position:absolute;top:0;bottom:0;border-radius:99px;background:{c};"
               f"{'left:50%' if e > 0 else 'right:50%'};width:{w:.1f}%'></i>")
        nn = f"{n / 10000:.1f}만" if n >= 10000 else f"{n:,}"
        body += (f"<div class='row' style='grid-template-columns:minmax(0,9em) minmax(0,1fr) auto'>"
                 f"<span class='a'>{esc(name)}</span><span class='bar' style='position:relative;background:var(--card2)'>"
                 f"<b style='position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--sub)'></b>{bar}</span>"
                 f"<span class='c' style='color:{c}'>{e:+.2f}%p</span></div>"
                 f"<div style='font-size:12px;color:var(--sub);margin:2px 0 4px'>오른 확률 {win:.0f}% · {nn}번</div>")
    return f"<div class='sec'><div class='tn' style='font-size:16px;font-weight:800;color:var(--ink)'>{esc(title)}</div>{body}</div>"
