"""把 routes.csv 變成排行榜網頁。"""
import csv
from collections import Counter
from html import escape

COLUMNS = ["時間", "從", "到", "類型"]
TOP = 12


def load(log):
    if not log.exists():
        return []
    with log.open(encoding="utf-8-sig", newline="") as f:
        return [tuple(row[c] for c in COLUMNS) for row in csv.DictReader(f)]


def build(log, page):
    rows = load(log)
    days = len({t[:10] for t, *_ in rows}) or 1
    moves = [r for r in rows if r[1] != r[2]]  # 同一個程式內的複製貼上不是斷層
    page.write_text(TEMPLATE.replace("{{body}}", body(moves, len(rows) - len(moves), days)), encoding="utf-8")


def body(moves, inside, days):
    if not moves:
        return ('<h1>還沒有跨程式的紀錄</h1><p class="sub">先照平常那樣用電腦。'
                '從一個程式複製、用 Ctrl+V 貼到另一個程式，就會出現在這裡。</p>')

    routes = Counter((src, dst) for _, src, dst, _ in moves).most_common()
    kinds, last = {}, {}
    for t, src, dst, kind in moves:
        kinds.setdefault((src, dst), Counter())[kind] += 1
        last[src, dst] = max(t, last.get((src, dst), ""))

    def average(n):
        return f"{n / days:.1f}".removesuffix(".0")

    def types(route):
        return "、".join(f"{k} {n}" for k, n in kinds[route].most_common())

    def recent(route):
        return last[route][5:16].replace("-", "/")

    (src, dst), best = routes[0]
    top3 = round(100 * sum(n for _, n in routes[:3]) / len(moves))
    first, final = min(moves)[0], max(moves)[0]
    period = "/".join(first[5:10].split("-")) + ("" if days == 1 else " 到 " + "/".join(final[5:10].split("-")))
    early = '<p class="note">紀錄還不滿 7 天，名次可能會變，先別急著下結論。</p>' if days < 7 else ""
    bars = "".join(
        f'<li tabindex="0"><span class="name">{name(route)}</span>'
        f'<span class="track"><span class="bar" style="width:{100 * n / best:.1f}%"></span><b>{n:,}</b></span>'
        f'<span class="tip" role="tooltip"><b>平均一天 {average(n)} 次</b>'
        f'{escape(types(route))}，最近一次 {recent(route)}</span></li>'
        for route, n in routes[:TOP])
    table = "".join(
        f"<tr><td>{escape(s)}</td><td>{escape(d)}</td><td>{n:,}</td><td>{average(n)}</td>"
        f"<td>{escape(types((s, d)))}</td><td>{recent((s, d))}</td></tr>"
        for (s, d), n in routes)
    rate = f"，平均一天 {average(best)} 次" if days > 1 else ""
    share = f"，前 3 條路線佔 {top3}%" if len(routes) > 3 else ""
    return f"""
<p class="sub">{period}，有紀錄的共 {days} 天</p>
<h1>{name((src, dst))}</h1>
<p class="lead">你最常搬的路線，共 {best:,} 次{rate}。</p>
{early}
<h2>跨程式搬運排行</h2>
<p class="sub">總共 {len(moves):,} 次{share}</p>
<ol>{bars}</ol>
<details><summary>全部 {len(routes)} 條路線</summary>
<div class="scroll"><table><thead><tr><th>從</th><th>到</th><th>次數</th><th>一天平均</th><th>類型</th><th>最近一次</th></tr></thead>
<tbody>{table}</tbody></table></div></details>
<p class="foot">只算鍵盤貼上（Ctrl+V、Shift+Insert），滑鼠右鍵貼上不會計入。同一個程式內的 {inside:,} 次沒有列入。</p>"""


def name(route):
    return f'{escape(route[0])} <i aria-label="貼到">→</i> {escape(route[1])}'


TEMPLATE = """<!doctype html>
<html lang="zh-Hant-TW">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>複製貼上排行榜</title>
<style>
:root {
  color-scheme: light dark;
  --plane: #f9f9f9; --surface: #fff; --ink: #191919; --muted: #666;
  --line: #e7e7e7; --axis: #c2c2c2; --bar: #257de0; --shadow: 0 6px 20px rgba(0, 0, 0, .14);
}
@media (prefers-color-scheme: dark) {
  :root {
    --plane: #0b0b0b; --surface: #191919; --ink: #efefef; --muted: #9c9c9c;
    --line: #303030; --axis: #474747; --bar: #338ced; --shadow: 0 6px 20px rgba(0, 0, 0, .6);
  }
}
* { box-sizing: border-box; margin: 0; }
body {
  background: var(--plane); color: var(--ink); padding: 48px 20px;
  font: 16px/1.6 system-ui, "Microsoft JhengHei UI", "PingFang TC", sans-serif;
}
main { max-width: 760px; margin: auto; padding: 40px; background: var(--surface); border-radius: 16px; }
h1 { font-size: clamp(28px, 6vw, 44px); line-height: 1.25; margin: 4px 0 8px; font-weight: 600; }
h2 { font-size: 19px; margin-top: 40px; font-weight: 600; }
i { font-style: normal; color: var(--muted); font-weight: 400; }
.sub, .foot, .note { color: var(--muted); font-size: 14px; }
.lead { font-size: 18px; }
.note { margin-top: 12px; }
.foot { margin-top: 24px; }
ol { list-style: none; padding: 0; margin-top: 16px; }
li {
  position: relative; display: grid; grid-template-columns: 220px 1fr;
  gap: 12px; padding: 0 8px; margin: 0 -8px; border-radius: 8px;
}
li:hover, li:focus-visible { background: var(--plane); outline: none; }
.name { font-size: 15px; line-height: 1.35; overflow-wrap: anywhere; padding: 7px 0; }
.track { display: flex; align-items: center; gap: 8px; border-left: 1px solid var(--axis); padding-right: 48px; }
.bar { height: 18px; min-width: 2px; background: var(--bar); border-radius: 0 4px 4px 0; }
.track b { font-size: 14px; font-weight: 600; font-variant-numeric: tabular-nums; margin-right: -48px; }
.tip {
  position: absolute; right: 8px; bottom: calc(100% - 4px); z-index: 1; padding: 8px 12px; font-size: 13px;
  color: var(--muted); background: var(--surface); border-radius: 8px; box-shadow: var(--shadow);
  opacity: 0; pointer-events: none; transition: opacity .12s;
}
.tip b { display: block; color: var(--ink); font-size: 14px; }
li:hover .tip, li:focus-visible .tip { opacity: 1; }
details { margin-top: 24px; }
summary { cursor: pointer; font-size: 15px; }
.scroll { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 14px; }
th, td { text-align: left; padding: 8px 12px 8px 0; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; }
th { color: var(--muted); font-weight: 400; white-space: nowrap; }
td:nth-child(n + 3) { font-variant-numeric: tabular-nums; white-space: nowrap; }
@media (max-width: 560px) {
  body { padding: 0; }
  main { border-radius: 0; padding: 28px 20px; min-height: 100vh; }
  li { grid-template-columns: 1fr; gap: 0; padding-bottom: 8px; }
  .name { padding: 6px 0 4px; }
}
</style>
<main>{{body}}</main>
</html>
"""
