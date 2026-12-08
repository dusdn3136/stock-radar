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
[data-testid=stMain],section.main{overflow-y:auto!important;-webkit-overflow-scrolling:touch}
.sec,.r-card{overflow:visible}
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
.p-er{background:#123b2d;color:#7be3b5}
.r-card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin-bottom:10px}
.r-card .hd{display:flex;justify-content:space-between;align-items:center;gap:8px}
.r-card .nm{font-size:17px;font-weight:800;color:var(--ink)}
.r-card .cd{font-size:12px;color:var(--sub);margin-left:6px;font-weight:600}
.r-card .px{font-size:15px;font-weight:700;color:var(--ink);font-variant-numeric:tabular-nums;white-space:nowrap}
.v{font-size:13px;font-weight:800;padding:4px 10px;border-radius:999px;white-space:nowrap}
.v-buy{background:var(--up);color:#fff}.v-sell{background:var(--down);color:#fff}
.v-watch{background:#3a2a2c;color:#ffb3b6}.v-warn{background:#1f2c4a;color:#a9c4ff}.v-none{background:var(--card2);color:var(--sub)}
.chips{margin-top:10px;display:flex;flex-wrap:wrap;gap:6px;align-items:flex-start}
.chips p{display:contents}
details.solo summary{cursor:pointer;color:var(--sub);font-size:14px;font-weight:700;margin:14px 0 6px}
.chip{display:inline-block;font-size:12.5px;font-weight:600;line-height:1.35;padding:4px 9px;border-radius:8px;background:var(--card2);color:var(--ink);white-space:nowrap;height:auto}
.chip.sc{background:#2b2550;color:#cfc4ff}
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
.row.lr{grid-template-columns:minmax(0,8.5em) minmax(0,1fr) auto}
.row .a small{display:block;font-size:12.5px;color:var(--sub);font-weight:600;font-variant-numeric:tabular-nums}
.why2{white-space:pre-line;margin-top:10px;font-size:14.5px;line-height:1.55;color:var(--ink);background:var(--card2);border-radius:10px;padding:10px 12px}
.aitxt{font-size:14.5px;line-height:1.6;color:var(--ink);margin:2px 0 6px}
.info{margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
.ab{font-size:13.5px;color:#c9d1de;line-height:1.55;margin-bottom:8px}
.ab em{display:block;font-style:normal;font-size:12px;font-weight:800;color:var(--sub);margin-bottom:3px}
a.nw{display:block;text-decoration:none;padding:6px 0;border-bottom:1px dashed var(--line)}
a.nw:last-child{border-bottom:0}
a.nw b{display:block;font-size:13.5px;font-weight:600;color:var(--ink);line-height:1.45}
a.nw span{font-size:11.5px;color:var(--sub)}
.why{margin:2px 0 6px}.why a.nw{padding:2px 0 4px;border:0}.why a.nw b{font-size:12.5px;color:#c9d1de;font-weight:500}
.gd{margin-top:10px;font-size:14px;line-height:1.55;color:var(--ink)}
.gd em{display:block;font-style:normal;font-size:12.5px;font-weight:800;margin-bottom:2px}
.cal-title{text-align:center;font-size:20px;font-weight:800;color:var(--ink)}
[data-testid=stHorizontalBlock]{flex-wrap:nowrap!important;gap:8px!important}
[data-testid=stHorizontalBlock]>[data-testid=stColumn]{min-width:0!important;width:auto!important}
.cal{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;margin:6px 0 14px}
.cal .wd{font-size:12px;font-weight:700;color:var(--sub);text-align:center;padding:4px 0}
.cal .wd.sun{color:#ff8a8e}.cal .wd.sat{color:#86a9ff}
.cal .dy{background:var(--card);border:1px solid var(--line);border-radius:10px;min-height:68px;padding:5px 4px;overflow:hidden}
.cal .dy.off{background:transparent;border-color:transparent}
.cal .dy.today{border-color:var(--gold);box-shadow:inset 0 0 0 1px var(--gold)}
.cal .dy.hol{background:#1a1420}
.cal .n{font-size:12.5px;font-weight:800;color:var(--ink)}
.cal .n.sun{color:#ff8a8e}.cal .n.sat{color:#86a9ff}
.cal .e{display:block;font-size:10px;letter-spacing:-.03em;font-weight:700;line-height:1.25;border-radius:5px;padding:2px 3px;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cal .e.us{background:#22305a;color:#b9ccff}.cal .e.kr{background:#3a2230;color:#ffb3bb}.cal .e.hot{background:var(--gold);color:#1b1300}
.cal .e.er{background:#123b2d;color:#7be3b5}
.cal .e.h{background:transparent;color:var(--sub);font-weight:600;padding:0 2px}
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
    flag = {"US": "<span class='pill p-us'>미국</span>", "KR": "<span class='pill p-kr'>한국</span>",
            "JP": "<span class='pill p-us'>일본</span>", "TW": "<span class='pill p-us'>대만</span>"}.get(c, "")
    dd = dday(d)
    ddp = f"<span class='pill p-dd'>{dd}</span>" if dd in ("오늘", "내일") else ""
    star = "<span class='pill p-imp'>중요</span>" if imp >= 3 else ""
    if "실적" in title:
        star += "<span class='pill p-er'>실적</span>"
    return (f"<div class='r-ev'><div class='d'>{dt.month}/{dt.day}<span>{WEEK[dt.weekday()]} {esc(t)}</span></div>"
            f"<div><div class='t'>{ddp}{flag}{star}{esc(title)}</div>"
            f"{f'<div class=m>{esc(note)}</div>' if note else ''}</div></div>")


VCLS = {"바닥 매수 신호": "v-buy", "매도 신호": "v-sell", "관찰": "v-watch", "주의": "v-warn"}


def signal_card(code: str, name: str, theme: str, a: dict, about: str = "", news: list | None = None,
                why: str = "", cap: str = "", reports: list | None = None, good: list | None = None,
                bad: list | None = None, ai: str = "") -> str:
    v = a["verdict"] if a["verdict"] != "-" else "신호 없음"
    gap = max(0.0, a["gap_to_high_pct"])
    fill = max(4.0, 100 - gap * 2)            # 신고가 50% 아래면 0, 신고가면 100
    hc = "#ffc24b" if a["near_high"] else "#5b6b8c"
    chips = "".join(f"<span class='chip b'>{esc(x)}</span>" for x in a["buy"]) + \
            "".join(f"<span class='chip s'>{esc(x)}</span>" for x in a["sell"])
    th = (f"<span class='chip'>{esc(cap)}</span>" if cap else "") + (f"<span class='chip sc'>섹터 {esc(theme)}</span>" if theme else "")
    return (f"<div class='r-card'><div class='hd'><div><span class='nm'>{esc(name or code)}</span>"
            f"<span class='cd'>{esc(code)}</span></div><span class='v {VCLS.get(v, 'v-none')}'>{esc(v)}</span></div>"
            f"<div class='chips'>{th}{chips or '<span class=chip>조건 충족 없음</span>'}</div>"
            f"{f'<div class=why2>{esc(why)}</div>' if why else ''}"
            f"<div class='hi'><div class='lb'><span>52주 신고가까지 {gap:.1f}%</span>"
            f"<span>{a['close']:,.0f}원 / RSI {a['rsi']:.0f}</span></div>"
            f"<div class='bar'><i style='width:{fill:.0f}%;background:{hc}'></i></div></div>"
            f"<div class='foot'>손절 기준 {a['stop']:,.0f}원 (최근 10일 저점)</div>{info(about, news, reports, good, bad, ai)}</div>")


def news_html(news: list | None) -> str:
    if not news:
        return ""
    return "".join(
        f"<a class='nw' href='{esc(x['link'])}' target='_blank'><b>{esc(x['title'])}</b>"
        f"<span>{esc(x['source'])} · {esc(x['when'])}</span></a>"
        for x in news if str(x.get("link", "")).startswith("https://"))


def info(about: str, news: list | None, reports: list | None = None,
         good: list | None = None, bad: list | None = None, ai: str = "") -> str:
    if not (about or news or reports or ai):
        return ""
    why = ""
    if ai or good or bad:
        tags = "".join(f"<span class='chip b'>{esc(g)}</span>" for g in (good or [])) + \
               "".join(f"<span class='chip s'>{esc(b)}</span>" for b in (bad or []))
        why = (f"<div class='ab'><em>왜 주목받나 (호재·기대감)</em>"
               f"{f'<div class=aitxt>{esc(ai)}</div>' if ai else ''}"
               f"{f'<div class=chips>{tags}</div>' if tags else ''}</div>")
    rp = ""
    if reports:
        rp = "<div class='ab'><em>증권사 리포트</em>" + "".join(
            f"<a class='nw' href='{esc(x['link'])}' target='_blank'><b>{esc(x['title'])}</b>"
            f"<span>{esc(x['broker'])} · {esc(x['date'])}</span></a>"
            for x in reports if str(x.get("link", "")).startswith("https://")) + "</div>"
    a = f"<div class='ab'><em>어떤 회사?</em>{esc(about)}</div>" if about else ""
    n = f"<div class='ab'><em>오르는(내리는) 이유가 담긴 뉴스</em>{news_html(news)}</div>" if news else ""
    if not (why or rp or n):
        n = "<div class='ab'><em>왜 주목받나</em>최근 2일 안에 관련 뉴스·리포트가 없어요. 재료 없이 차트만 움직인 경우일 수 있어요.</div>"
    return f"<div class='info'>{why}{rp}{a}{n}</div>"


def sector_block(name: str, rows: list[dict], total: int | None = None) -> str:
    avg = sum(r["chg_pct"] for r in rows) / len(rows)
    mx = max(r["chg_pct"] for r in rows) or 1
    body = "".join(
        f"<div class='row lr'><span class='a'>{esc(r['name'])}<small>{r.get('price', 0):,.0f}원</small></span>"
        f"<span class='bar'><i style='width:{r['chg_pct'] / mx * 100:.0f}%'></i></span>"
        f"<span class='c'>+{r['chg_pct']:.1f}%</span></div>"
        + (f"<div class='why'>{news_html(r.get('news', [])[:1])}</div>" if r.get("news") else "")
        for r in rows)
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
    """조건별로 '아무 날이나 샀을 때'보다 매도 조건까지 보유 수익이 몇 %p 좋았는지(빨강)/나빴는지(파랑)."""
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


SHORT = {"fomc": "FOMC", "inflation": None, "jobs": "고용", "bok": "금통위", "boj": "BOJ", "expiry": "만기",
         "holiday": "휴장", "other": None, "politics": "청문회", "event": None, "earnings": None}


def short_label(title: str, kind: str) -> str:
    if "수입물가" in title:
        return "수입물가"
    if "무역" in title:
        return "무역"
    for k in ("CPI", "PPI", "PCE", "GDP", "JOLTS"):
        if k in title:
            return k
    lab = SHORT.get(kind)
    if lab:
        return lab
    if kind == "earnings":
        nm = title.split()[0].split("·")[0]
        return {"삼성전자": "삼전", "SK하이닉스": "하닉"}.get(nm, nm[:4])
    if kind == "event":
        return title.split()[0][:6]
    return title.split()[-1][:5]


def month_grid(year: int, month: int, events: list) -> str:
    import calendar as _c
    cal = _c.Calendar(firstweekday=6)          # 일요일 시작
    by: dict[str, list] = {}
    for e in events:
        by.setdefault(e[0], []).append(e)
    head = "".join(f"<div class='wd{' sun' if i == 0 else ' sat' if i == 6 else ''}'>{w}</div>"
                   for i, w in enumerate("일월화수목금토"))
    cells, today = "", date.today()
    for d in cal.itermonthdates(year, month):
        if d.month != month:
            cells += "<div class='dy off'></div>"
            continue
        evs = by.get(d.isoformat(), [])
        wd = (d.weekday() + 1) % 7
        cls = "dy" + (" today" if d == today else "") + (" hol" if any(e[4] == "holiday" for e in evs) else "")
        tags = ""
        for e in sorted([e for e in evs if e[4] != "holiday"], key=lambda e: -e[5]):
            c = "er" if e[4] == "earnings" else "hot" if e[5] >= 3 else "kr" if e[2] == "KR" else "us"
            tags += f"<span class='e {c}'>{esc(short_label(e[3], e[4]))}</span>"
        hol = sorted({e[2] for e in evs if e[4] == "holiday"})
        if hol:
            tags += "<span class='e h'>휴장</span>"
        cells += (f"<div class='{cls}'><div class='n{' sun' if wd == 0 else ' sat' if wd == 6 else ''}'>{d.day}</div>"
                  f"{tags}</div>")
    return f"<div class='cal'>{head}{cells}</div>"


def past_signal(kind: str, d: str, close: float, detail: str, upto: float | None, held: int | None,
                still: bool, news: list | None, good: list | None = None) -> str:
    """종목별 보기: 과거 신호 하나 (날짜·그날 종가·이유·결과·그때 뉴스)."""
    buy = kind == "buy"
    c = UP if buy else DOWN
    lab = "바닥 매수" if buy else "매도"
    res = ""
    if upto is not None:
        txt = f"오늘까지 보유 중 {upto:+.1f}% ({held}일째)" if still else f"다음 매도 신호에 팔았으면 {upto:+.1f}% ({held}일 보유)"
        res = f"<span class='chip' style='color:{col(upto)}'>{txt}</span>"
    lines = "".join(f"<div>• {esc(x)}</div>" for x in detail.split(" / ") if x)
    if not buy and good:
        lines += (f"<div style='margin-top:6px;color:#ffd38a'>• 그때 뉴스는 호재({esc(', '.join(good[:3]))})였어요. "
                  f"악재가 아니라 단기 과열로 차익실현이 나온 구간이에요.</div>")
    nw = (f"<div class='ab' style='margin-top:8px'><em>{'이 때문에 올랐을 가능성' if buy else '그때 뉴스'}</em>"
          f"{news_html(news)}</div>") if news else \
         "<div class='ab' style='margin-top:8px'><em>그때 뉴스</em>이유가 담긴 기사를 못 찾았어요. 차트·수급만으로 움직였을 수 있어요.</div>"
    return (f"<div class='r-card' style='border-left:4px solid {c}'><div class='hd'><div><span class='nm'>{esc(d)}</span>"
            f"<span class='cd'>그날 종가 {close:,.0f}원</span></div><span class='v {'v-buy' if buy else 'v-sell'}'>{lab}</span></div>"
            f"<div class='why2'>{lines}</div>{f'<div class=chips>{res}</div>' if res else ''}{nw}</div>")


def event_detail(e: tuple, g: dict) -> str:
    """날짜를 눌렀을 때: 일정 설명 + 이렇게 나오면 오름/내림 + 주의할 점."""
    d, t, c, title, kind, imp, note = e
    flag = {"US": "미국", "KR": "한국", "JP": "일본", "TW": "대만"}.get(c, "")
    sec = lambda lab, items, colr: (f"<div class='gd'><em style='color:{colr}'>{lab}</em>"  # noqa: E731
                                    + "".join(f"<div>• {esc(x)}</div>" for x in items) + "</div>") if items else ""
    return (f"<div class='r-card'><div class='hd'><div><span class='nm'>{esc(title)}</span></div>"
            f"<span class='pill {'p-us' if c != 'KR' else 'p-kr'}'>{flag} {esc(t) if t else ''}</span></div>"
            f"{f'<div class=foot style=font-size:14px;color:#c9d1de>{esc(note)}</div>' if note else ''}"
            f"{sec('이렇게 나오면 오를 가능성 ↑', g.get('up'), UP)}"
            f"{sec('이렇게 나오면 내릴 가능성 ↑', g.get('down'), DOWN)}"
            f"{sec('주의할 점', g.get('caution'), '#ffc24b')}</div>")
