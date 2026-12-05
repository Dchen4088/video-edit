"""One-page plan table for a reel: every shot in one table, grouped by coloured section rows that carry the
story purpose, emotion and grading mood; each shot shows its time (with a position bar), storyboard frame,
picture, framing / move, energy, technique, music part and beat, source clip and on-screen text.

python -I reel-agent/make_plan_table.py <timeline.json> <out.html>
Uses timeline.json (see make_timeline.py), its shots_file, frames_dir thumbnails (run make_timeline.py with
--video first) and an optional shots_detail.json next to it: {"<n>": [picture, framing, move]}."""
import base64
import html
import json
import os
import sys

src, out = sys.argv[1], sys.argv[2]
base = os.path.dirname(os.path.abspath(src))
P = json.load(open(src, encoding='utf-8'))
shots = json.load(open(os.path.join(base, P['shots_file']), encoding='utf-8'))
det_path = os.path.join(base, 'shots_detail.json')
DET = json.load(open(det_path, encoding='utf-8')) if os.path.exists(det_path) else {}
fdir = os.path.join(base, P.get('frames_dir', 'thumbs'))
D = P['duration']
bpm = P.get('bpm', 120)
e = html.escape


def thumb(n):
    f = os.path.join(fdir, f'{n:02d}.jpg')
    return 'data:image/jpeg;base64,' + base64.b64encode(open(f, 'rb').read()).decode() if os.path.exists(f) else ''


def energy_at(t):
    c = P['energy_curve']
    for (t0, v0), (t1, v1) in zip(c, c[1:]):
        if t0 <= t <= t1:
            return v0 + (v1 - v0) * (t - t0) / max(t1 - t0, 1e-6)
    return c[-1][1]


def music_at(t):
    for m in P['music']['parts']:
        if m['start'] <= t < m['end']:
            return m['name']
    return P['music']['parts'][-1]['name']


def techs(a, b):
    return [x['name'] for x in P['techniques'] if x['start'] < b and x['end'] > a]


def bar(a, b, color):
    return (f'<div class="pos"><i style="left:{a / D * 100:.2f}%;width:{max((b - a) / D * 100, 1):.2f}%;background:{color}"></i></div>')


def meter(v):
    full = round(v * 2) / 2
    return ''.join('<b class="on"></b>' if i < int(full) else ('<b class="half"></b>' if i < full else '<b></b>') for i in range(5))


rows = []
for s in P['sections']:
    sh = [x for x in shots if s['start'] <= x[2] < s['end']]
    rows.append(f'''<tr class="sec" style="--c:{s["color"]}"><td colspan="10"><div class="sech">
<span class="sname">{e(s["name"])}</span><span class="stime">{s["start"]:g}–{s["end"]:g} s · {len(sh)} 镜</span>
<span class="smeter">能量 {meter(s["energy"])}</span></div>
<div class="sgrid"><div><em>叙事</em>{e(s["purpose"])}</div><div><em>情绪</em><strong>{e(s["emotion"])}</strong></div><div><em>修片情绪</em>{e(s["grade"])}</div></div></td></tr>''')
    for x in sh:
        n, clip, a, b, sin, ln, note = x[0], x[1], x[2], x[3], x[4], x[5], x[6]
        d = DET.get(str(n), [note, '', ''])
        text = '地址位（关闭）' if 'address slot' in note else ('片尾位（关闭）' if 'end-card' in note else '—')
        tq = techs(a, b)
        beat = int(round(a * bpm / 60)) + 1
        th = thumb(n)
        rows.append(f'''<tr style="--c:{s["color"]}">
<td class="n">{n:02d}</td>
<td class="t"><b>{a:g}–{b:g} s</b><small>{b - a:g} s</small>{bar(a, b, s["color"])}</td>
<td class="img">{f'<img src="{th}" alt="#{n}" loading="lazy">' if th else ''}</td>
<td class="pic">{e(d[0])}</td>
<td class="fm">{e(d[1])}<small>{e(d[2])}</small></td>
<td class="en"><span class="meter">{meter(energy_at((a + b) / 2))}</span></td>
<td class="tq">{''.join(f'<span class="chip">{e(t)}</span>' for t in tq) or '<span class="muted">硬切</span>'}</td>
<td class="mu">{e(music_at(a))}<small>第 {beat} 拍</small></td>
<td class="src">{e(str(clip))}<small>入点 {sin:g} s</small></td>
<td class="tx">{e(text)}</td></tr>''')

legend = ''.join(f'<div class="lg" style="width:{(s["end"] - s["start"]) / D * 100:.3f}%;background:{s["color"]}" title="{e(s["name"])}">'
                 f'<b>{e(s["name"])}</b><small>{s["start"]:g}–{s["end"]:g}s</small></div>' for s in P['sections'])
mus = ''.join(f'<div class="ml" style="width:{(m["end"] - m["start"]) / D * 100:.3f}%;opacity:{.35 + m["level"] * .15:.2f}"><span>{e(m["name"])}</span></div>'
              for m in P['music']['parts'])

page = f'''<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(P["title"].replace("时间轴", "分镜表"))}</title><style>
:root{{--bg:#f5f5f2;--ink:#1d2430;--muted:#667085;--line:#e3e6eb;--card:#fff;--head:#f0f2f5}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#14171c;--ink:#e8eaee;--muted:#9aa3ae;--line:#2c333d;--card:#1b2027;--head:#232932}}}}
:root[data-theme="dark"]{{--bg:#14171c;--ink:#e8eaee;--muted:#9aa3ae;--line:#2c333d;--card:#1b2027;--head:#232932}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 Arial,'Microsoft YaHei',sans-serif}}
.wrap{{max-width:1400px;margin:0 auto;padding:22px 24px 40px}}
h1{{margin:0;font-size:22px}}.sub{{color:var(--muted);margin:6px 0 14px}}
.summary{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-bottom:14px}}
.sum{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}}.sum em{{display:block;font-style:normal;color:var(--muted);font-size:12px;margin-bottom:3px}}
.legend,.music{{display:flex;border-radius:8px;overflow:hidden;margin-bottom:4px}}
.lg{{color:#fff;padding:6px 7px;min-width:0;overflow:hidden;border-right:2px solid var(--bg)}}.lg b{{display:block;font-size:12px;white-space:nowrap}}.lg small{{font-size:11px;opacity:.85;white-space:nowrap}}
.music{{margin-bottom:16px}}.ml{{background:#475569;color:#fff;font-size:11px;padding:3px 6px;border-right:2px solid var(--bg);white-space:nowrap;overflow:hidden}}
.tablewrap{{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--card)}}
table{{border-collapse:collapse;width:100%;min-width:1120px}}
th{{position:sticky;top:0;z-index:2;background:var(--head);text-align:left;font-size:12px;color:var(--muted);padding:9px 8px;border-bottom:1px solid var(--line);white-space:nowrap}}
td{{padding:8px;border-bottom:1px solid var(--line);vertical-align:middle}}
tr:not(.sec) td:first-child{{border-left:5px solid var(--c)}}
td small{{display:block;color:var(--muted);font-size:12px}}
.n{{font-weight:700;color:var(--c);width:44px}}.t{{width:120px;white-space:nowrap}}
.pos{{position:relative;height:5px;background:var(--line);border-radius:3px;margin-top:5px}}.pos i{{position:absolute;top:0;bottom:0;border-radius:3px}}
.img{{width:176px}}.img img{{display:block;width:160px;height:90px;object-fit:cover;border-radius:6px}}
.pic{{min-width:180px}}.fm{{width:110px}}.en{{width:96px}}.mu{{width:90px}}.src{{width:96px;font-family:Consolas,monospace}}.tx{{width:110px;color:var(--muted)}}
.meter b{{display:inline-block;width:9px;height:12px;margin-right:2px;border-radius:2px;background:var(--line)}}.meter b.on{{background:var(--c)}}.meter b.half{{background:linear-gradient(90deg,var(--c) 50%,var(--line) 50%)}}
.chip{{display:inline-block;background:color-mix(in srgb,var(--c) 15%,var(--card));color:var(--c);border:1px solid color-mix(in srgb,var(--c) 40%,var(--card));border-radius:999px;padding:1px 8px;font-size:12px;margin:1px 2px 1px 0;white-space:nowrap}}
.muted{{color:var(--muted);font-size:12px}}
tr.sec td{{background:color-mix(in srgb,var(--c) 10%,var(--card));border-left:5px solid var(--c);padding:10px 12px}}
.sech{{display:flex;flex-wrap:wrap;gap:12px;align-items:baseline}}.sname{{font-size:16px;font-weight:700;color:var(--c)}}.stime{{color:var(--muted);font-size:13px}}
.smeter{{margin-left:auto;font-size:12px;color:var(--muted)}}.smeter b{{display:inline-block;width:9px;height:12px;margin-left:2px;border-radius:2px;background:var(--line);vertical-align:-1px}}.smeter b.on{{background:var(--c)}}
.sgrid{{display:grid;grid-template-columns:1fr 1fr 2fr;gap:12px;margin-top:6px;font-size:13px}}.sgrid em{{font-style:normal;color:var(--muted);margin-right:6px}}.sgrid strong{{color:var(--c)}}
@media (max-width:760px){{.wrap{{padding:16px}}.sgrid{{grid-template-columns:1fr}}}}
@media print{{.tablewrap{{overflow:visible;border:0}}th{{position:static}}}}
</style></head><body><div class="wrap">
<h1>{e(P["title"].replace("时间轴", "分镜表"))}</h1><p class="sub">{e(P["subtitle"])}</p>
<div class="summary"><div class="sum"><em>整体情绪</em>{e(P["mood_line"])}</div><div class="sum"><em>修片情绪</em>{e(P["grade_line"])}</div><div class="sum"><em>音乐</em>{e(P["music"]["name"])} · {bpm} BPM</div></div>
<div class="legend">{legend}</div><div class="music">{mus}</div>
<div class="tablewrap"><table><thead><tr><th>#</th><th>时间</th><th>分镜</th><th>画面</th><th>景别 · 运镜</th><th>能量</th><th>手法 · 转场</th><th>音乐 · 卡点</th><th>素材 · 入点</th><th>文字</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
</div></body></html>'''
open(out, 'w', encoding='utf-8').write(page)
print('wrote', out, f'{os.path.getsize(out) // 1024} KB,', len(shots), 'shots')
