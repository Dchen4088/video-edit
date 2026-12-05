"""Turn a reel plan (timeline.json) into a one-file visual timeline page: coloured sections, emotion and
grading mood per section, energy curve, music structure, techniques and a storyboard strip.

python -I reel-agent/make_timeline.py <timeline.json> <out.html> [--video <file to grab thumbnails from>]

timeline.json (see out/terry-demo/case/timeline.json): title, subtitle, duration, mood_line, grade_line,
sections[{name,start,end,color,purpose,emotion,grade,energy}], energy_curve[[t,e]], music{name,parts[]},
techniques[{name,start,end}], shots_file (list of [n, clip, start, end, src_in, len, note, flag]),
frames_dir (thumbnails <n>.jpg; created from --video at each shot's midpoint when missing).
Thumbnails are embedded, so the page works on its own when copied anywhere."""
import base64
import html
import json
import os
import subprocess
import sys

src, out = sys.argv[1], sys.argv[2]
video = sys.argv[sys.argv.index('--video') + 1] if '--video' in sys.argv else None
base = os.path.dirname(os.path.abspath(src))
P = json.load(open(src, encoding='utf-8'))
shots = json.load(open(os.path.join(base, P['shots_file']), encoding='utf-8'))
fdir = os.path.join(base, P.get('frames_dir', 'thumbs'))
os.makedirs(fdir, exist_ok=True)

thumbs = {}
for s in shots:
    n, a, b = s[0], s[2], s[3]
    f = os.path.join(fdir, f'{n:02d}.jpg')
    if not os.path.exists(f) and video:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{(a + b) / 2:.2f}', '-i', video, '-frames:v', '1',
                        '-vf', 'scale=320:180', '-q:v', '5', f], check=True)
    if os.path.exists(f):
        thumbs[n] = 'data:image/jpeg;base64,' + base64.b64encode(open(f, 'rb').read()).decode()

D = P['duration']
PX = 64                                   # pixels per second on the detailed timeline
W = int(D * PX)
e = html.escape


def sec_of(t):
    for s in P['sections']:
        if s['start'] <= t < s['end']:
            return s
    return P['sections'][-1]


# ---- overview + section cards
ov = ''.join(f'<a class="ov" href="#t" data-t="{s["start"]}" style="left:{s["start"] / D * 100:.3f}%;width:{(s["end"] - s["start"]) / D * 100:.3f}%;background:{s["color"]}">'
             f'<b>{e(s["name"])}</b><small>{s["start"]:g}–{s["end"]:g} s</small></a>' for s in P['sections'])
cards = ''.join(f'<article class="card" style="--c:{s["color"]}"><div class="ch"><b>{e(s["name"])}</b><span>{s["start"]:g}–{s["end"]:g} s · 能量 {"▮" * int(s["energy"])}</span></div>'
                f'<p class="emo">情绪：{e(s["emotion"])}</p><p><i>叙事</i>{e(s["purpose"])}</p><p><i>修片</i>{e(s["grade"])}</p></article>' for s in P['sections'])

# ---- storyline: section cards alternating above / below one axis (user: 「下面的描述，用卡片形式放在时间轴的上下方」)
def _music_in(a, b):
    return ' → '.join(m['name'] for m in P['music']['parts'] if m['start'] < b and m['end'] > a)


def _tech_in(a, b):
    return [x['name'] for x in P['techniques'] if x['start'] < b and x['end'] > a]


CW, GAP = 17.0, 1.0                        # card width and gap, % of the axis
items = []
for i, s in enumerate(P['sections']):
    c = (s['start'] + s['end']) / 2 / D * 100
    sh = [x[0] for x in shots if s['start'] <= x[2] < s['end']]
    rng = f'#{sh[0]:02d}–{sh[-1]:02d} · {len(sh)} 镜' if sh else ''
    chips = ''.join(f'<span class="chip">{e(t)}</span>' for t in _tech_in(s['start'], s['end']))
    # minimal card (user: 「这里更简约」): title + time, emotion, one line of story
    body = (f'<div class="sct"><b>{e(s["name"])}</b><span>{s["start"]:g}–{s["end"]:g}s</span></div>'
            f'<p class="emo">{e(s["emotion"])}</p><p class="pp">{e(s["purpose"])}</p>'
            # storyboard inside the card: every shot of the section in order, number on each frame
            + '<div class="sb">' + ''.join(
                f'<figure title="#{x[0]:02d} · {x[2]:g}–{x[3]:g}s · {e(str(x[1]))}"><img src="{thumbs.get(x[0], "")}" alt=""><span>{x[0]:02d}</span></figure>'
                for x in shots if s['start'] <= x[2] < s['end']) + '</div>')
    g = s.get('gradient')
    grad = f'linear-gradient(90deg,{g["from"]},{g["to"]})' if g else s['color']
    cov = thumbs.get(s.get('cover', sh[0] if sh else 0), '')
    img = (f'<div class="scimg"><img src="{cov}" alt="{e(s["name"])}"></div>' if cov else '')
    gl = ''
    items.append(dict(up=i % 2 == 0, c=c, color=s['color'], grad=grad, body=img + '<div class="scb">' + body + gl + '</div>'))
st_up, st_dn, st_lines = [], [], []
for up in (True, False):
    band = [it for it in items if it['up'] == up]
    lefts = [min(max(it['c'] - CW / 2, 0), 100 - CW) for it in band]
    for k in range(1, len(lefts)):                       # push right so cards never overlap
        lefts[k] = max(lefts[k], lefts[k - 1] + CW + GAP)
    if lefts and lefts[-1] > 100 - CW:                   # then pull back from the right edge
        lefts[-1] = 100 - CW
        for k in range(len(lefts) - 2, -1, -1):
            lefts[k] = min(lefts[k], lefts[k + 1] - CW - GAP)
    for it, left in zip(band, lefts):
        (st_up if up else st_dn).append(f'<article class="sc" style="left:{left:.2f}%;width:{CW}%;--c:{it["color"]};--g:{it["grad"]}">{it["body"]}</article>')
        st_lines.append(f'<i class="cn {"u" if up else "d"}" style="left:{it["c"]:.2f}%;--c:{it["color"]}"></i>')
def _g(s):
    g = s.get('gradient')
    return f'linear-gradient(90deg,{g["from"]},{g["to"]})' if g else s['color']


axis = ''.join(f'<div class="ax" style="left:{s["start"] / D * 100:.3f}%;width:{(s["end"] - s["start"]) / D * 100:.3f}%;background:{_g(s)}"></div>' for s in P['sections'])
# music band parallel to the axis: area height follows the music level, filled with a Library gradient
mg = P['music'].get('gradient', {'from': '#f97316', 'to': '#fde68a', 'name': '', 'code': ''})
# music as one smooth line (user: 「音乐也是平滑的直线」): points at each part's start / middle / end, Catmull-Rom curve
_pts = []
for m in P['music']['parts']:
    y = 30 - m['level'] / 4 * 24
    for t in (m['start'] + 0.15 * (m['end'] - m['start']), (m['start'] + m['end']) / 2, m['end'] - 0.15 * (m['end'] - m['start'])):
        _pts.append((t / D * 1000, y))
_pts = [(0, _pts[0][1])] + _pts + [(1000, _pts[-1][1])]
_d = f'M{_pts[0][0]:.1f},{_pts[0][1]:.1f}'
for k in range(len(_pts) - 1):
    p0, p1, p2, p3 = _pts[max(k - 1, 0)], _pts[k], _pts[k + 1], _pts[min(k + 2, len(_pts) - 1)]
    c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
    c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
    _d += f' C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}'
mband = (f'<svg class="mband" viewBox="0 0 1000 32" preserveAspectRatio="none">'
         f'<path d="{_d}" fill="none" stroke="{mg["from"]}" stroke-width="2.5" vector-effect="non-scaling-stroke" stroke-linecap="round"/></svg>'
         + ''.join(f'<span class="mlab" style="left:{(m["start"] + m["end"]) / 2 / D * 100:.2f}%">{e(m["name"])}</span>' for m in P['music']['parts'])
         + f'<span class="mname">♪ {e(P["music"]["name"])}' + (f' · {e(mg["name"])} {e(mg.get("code", ""))}' if mg.get('name') else '') + '</span>')
strip = ''.join(f'<div class="fs" style="left:{x[2] / D * 100:.3f}%;width:{(x[3] - x[2]) / D * 100:.3f}%">'
                + (f'<img src="{thumbs[x[0]]}" alt="">' if x[0] in thumbs else '') + '</div>' for x in shots)
aticks = ''.join(f'<span class="at" style="left:{t / D * 100:.3f}%">{t}s</span>' for t in range(0, int(D) + 1, 10))
story = (f'<div class="storywrap"><div class="story"><div class="band up">{"".join(st_up)}</div>'
         f'<div class="axis">{"".join(st_lines)}<div class="axbar">{axis}</div><div class="music2">{mband}</div><div class="aticks">{aticks}</div></div>'
         f'<div class="band dn">{"".join(st_dn)}</div></div></div>')

# ---- detailed tracks (all share PX px/s)
ticks = ''.join(f'<span class="tick" style="left:{t * PX}px">{t}s</span>' for t in range(0, int(D) + 1, 5))
secs = ''.join(f'<div class="blk" style="left:{s["start"] * PX}px;width:{(s["end"] - s["start"]) * PX}px;background:{s["color"]}"><b>{e(s["name"])}</b>'
               f'<small>{e(s["purpose"])}</small></div>' for s in P['sections'])
emos = ''.join(f'<div class="blk soft" style="left:{s["start"] * PX}px;width:{(s["end"] - s["start"]) * PX}px;--c:{s["color"]}"><b>{e(s["emotion"])}</b>'
               f'<small>{e(s["grade"])}</small></div>' for s in P['sections'])
pts = ' '.join(f'{t * PX:.1f},{(5 - v) / 5 * 70 + 6:.1f}' for t, v in P['energy_curve'])
area = f'0,76 {pts} {W},76'
bands = ''.join(f'<rect x="{s["start"] * PX}" y="0" width="{(s["end"] - s["start"]) * PX}" height="82" fill="{s["color"]}" opacity=".08"/>' for s in P['sections'])
mus = ''.join(f'<div class="mp" style="left:{m["start"] * PX}px;width:{(m["end"] - m["start"]) * PX}px;height:{8 + m["level"] * 9}px"><span>{e(m["name"])}</span></div>'
              for m in P['music']['parts'])
beats = ''.join(f'<i style="left:{t * PX}px"></i>' for t in range(0, int(D) + 1))
tech = ''.join(f'<div class="tq" style="left:{x["start"] * PX}px;width:{max((x["end"] - x["start"]) * PX, 8)}px" title="{e(x["name"])} {x["start"]:g}–{x["end"]:g} s"><span>{e(x["name"])}</span></div>'
               for x in P['techniques'])
board = ''.join(
    f'<figure class="sh" data-t="{s[2]}" style="left:{s[2] * PX}px;width:{(s[3] - s[2]) * PX - 3}px;--c:{sec_of(s[2])["color"]}">'
    + (f'<img src="{thumbs[s[0]]}" alt="#{s[0]}">' if s[0] in thumbs else '')
    + f'<figcaption><b>#{s[0]:02d}</b> {s[2]:g}–{s[3]:g}s<br>{e(str(s[1]))}</figcaption></figure>' for s in shots)

vid = P.get('video')
video_tag = (f'<video id="v" src="{e(vid)}" controls preload="metadata"></video>' if vid else '')

page = f'''<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(P["title"])}</title><style>
:root{{--bg:#f5f5f2;--ink:#1d2430;--muted:#667085;--line:#d9dee6;--card:#fff}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#14171c;--ink:#e8eaee;--muted:#9aa3ae;--line:#323944;--card:#1d2229}}}}
:root[data-theme="dark"]{{--bg:#14171c;--ink:#e8eaee;--muted:#9aa3ae;--line:#323944;--card:#1d2229}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 Arial,'Microsoft YaHei',sans-serif}}
header{{padding:22px 24px 8px}}h1{{margin:0;font-size:22px}}header p{{margin:6px 0 0;color:var(--muted)}}
.lines{{padding:4px 24px 0;display:grid;gap:4px}}.lines div{{font-size:13px}}.lines b{{display:inline-block;min-width:64px;color:var(--muted);font-weight:600}}
.overview{{position:relative;height:56px;margin:14px 24px 6px;border-radius:10px;overflow:hidden}}
.ov{{position:absolute;top:0;bottom:0;color:#fff;text-decoration:none;padding:7px 8px;border-right:2px solid var(--bg);overflow:hidden}}
.ov b{{display:block;font-size:13px;white-space:nowrap}}.ov small{{font-size:11px;opacity:.85;white-space:nowrap}}
.cards{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px;padding:10px 24px}}
.card{{background:var(--card);border:1px solid var(--line);border-top:5px solid var(--c);border-radius:10px;padding:10px 12px}}
.ch{{display:flex;justify-content:space-between;gap:6px;align-items:baseline}}.ch span{{color:var(--muted);font-size:12px;white-space:nowrap}}
.card p{{margin:6px 0 0;font-size:13px}}.card i{{font-style:normal;color:var(--muted);margin-right:6px}}.emo{{color:var(--c);font-weight:700}}
.storywrap{{overflow-x:auto;margin:10px 24px 6px}}.story{{position:relative;min-width:1180px}}
.band{{position:relative;height:300px}}.band.up .sc{{bottom:0}}.band.dn .sc{{top:0}}
.sc{{position:absolute;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:12px}}
.scimg{{position:relative}}.scimg img{{display:block;width:100%;aspect-ratio:16/9;object-fit:cover}}.scimg span{{position:absolute;left:6px;bottom:6px;background:rgba(0,0,0,.55);color:#fff;font-size:10px;border-radius:4px;padding:1px 5px}}.scb{{padding:8px 10px 10px}}.gl{{display:flex;align-items:center;gap:5px;color:var(--muted);font-size:10px}}.gl i{{display:inline-block;width:26px;height:8px;border-radius:4px}}.sct{{display:flex;justify-content:space-between;gap:6px;align-items:baseline}}.sct b{{font-size:14px;color:var(--c)}}.sct span{{color:var(--muted);white-space:nowrap}}
.scm{{color:var(--muted);margin-top:2px}}.mt i{{display:inline-block;width:7px;height:10px;margin-left:1px;border-radius:2px;background:var(--line)}}.mt i.on{{background:var(--c)}}
.sc p{{margin:4px 0 0;line-height:1.35}}.sc em{{font-style:normal;color:var(--muted);margin-right:5px}}.sc .emo{{font-weight:700;color:var(--c);font-size:13px;margin-top:2px}}.sc .pp{{color:var(--muted)}}.sb{{display:grid;grid-template-columns:repeat(5,1fr);gap:2px;margin-top:7px}}.sb figure{{position:relative;margin:0;border-radius:3px;overflow:hidden;background:#000}}.sb img{{display:block;width:100%;aspect-ratio:16/9;object-fit:cover}}.sb span{{position:absolute;left:1px;bottom:0;font-size:8px;line-height:1.2;color:#fff;background:rgba(0,0,0,.5);padding:0 2px;border-radius:2px}}
.chip{{display:inline-block;border:1px solid var(--c);color:var(--c);border-radius:999px;padding:0 6px;margin:1px 3px 0 0;font-size:11px;white-space:nowrap}}
.axis{{position:relative;height:84px}}.axbar{{position:absolute;left:0;right:0;top:16px;height:16px;border-radius:8px;overflow:hidden}}.ax span{{position:absolute;left:6px;top:3px;font-size:11px;font-weight:700;color:#fff;white-space:nowrap;text-shadow:0 1px 2px rgba(0,0,0,.35)}}
.ax{{position:absolute;top:0;bottom:0;border-right:2px solid var(--bg)}}
.strip{{position:absolute;left:0;right:0;top:52px;height:34px}}.fs{{position:absolute;top:0;bottom:0;overflow:hidden;border-right:1px solid var(--bg)}}.fs img{{width:100%;height:100%;object-fit:cover;display:block}}
.music2{{position:absolute;left:0;right:0;top:36px;height:32px}}.mband{{position:absolute;inset:0;width:100%;height:100%}}.mlab{{position:absolute;top:33px;font-weight:400;transform:translateX(-50%);font-size:10px;font-weight:700;color:#1e293b;white-space:nowrap}}.mname{{display:none}}.aticks{{position:absolute;left:0;right:0;top:-2px}}.at{{position:absolute;font-size:10px;color:var(--muted);transform:translateX(-50%)}}
.cn{{position:absolute;width:0;border-left:1px solid var(--c)}}.cn::after{{content:"";position:absolute;left:-4px;width:7px;height:7px;border-radius:50%;background:var(--c);border:2px solid var(--bg)}}
.cn.u{{top:0;height:24px}}.cn.u::after{{bottom:-4px}}.cn.d{{top:24px;height:60px}}.cn.d::after{{top:-4px}}
@media print{{.storywrap{{overflow:visible}}}}
.vidwrap{{padding:6px 24px}}video{{width:100%;max-width:560px;border-radius:8px;background:#000}}
h2{{font-size:15px;margin:18px 24px 6px}}.hint{{color:var(--muted);font-size:12px;font-weight:400;margin-left:8px}}
.scroll{{overflow-x:auto;margin:0 24px 30px;border:1px solid var(--line);border-radius:10px;background:var(--card)}}
.tl{{position:relative;width:{W + 120}px;padding:0 0 10px 120px}}
.row{{position:relative;margin-top:8px}}.lab{{position:sticky;left:0;z-index:5;display:block;margin-left:-120px;width:114px;height:100%;padding:4px 6px;font-size:12px;color:var(--muted);font-weight:700;background:var(--card);border-right:1px solid var(--line)}}
.ruler{{height:22px;border-bottom:1px solid var(--line)}}.tick{{position:absolute;top:4px;font-size:11px;color:var(--muted);transform:translateX(-50%)}}
.r-sec{{height:58px}}.r-emo{{height:64px}}.blk{{position:absolute;top:0;bottom:0;border-radius:7px;color:#fff;padding:6px 8px;overflow:hidden;border-right:2px solid var(--card)}}
.blk b{{display:block;font-size:13px;white-space:nowrap}}.blk small{{display:block;font-size:11px;opacity:.9;line-height:1.3}}
.blk.soft{{background:color-mix(in srgb,var(--c) 16%,var(--card));color:var(--ink);border-left:4px solid var(--c)}}.blk.soft b{{color:var(--c)}}.blk.soft small{{opacity:1;color:var(--muted)}}
.r-en{{height:82px}}.r-en svg{{position:absolute;left:0;top:0}}
.r-mu{{height:52px;border-bottom:1px dashed var(--line)}}.mp{{position:absolute;bottom:0;background:#64748b;opacity:.8;border-radius:5px 5px 0 0;border-right:2px solid var(--card)}}
.mp span{{position:absolute;top:-17px;left:4px;z-index:1;font-size:11px;color:var(--muted);white-space:nowrap}}.beats i{{position:absolute;bottom:0;height:5px;border-left:1px solid var(--line)}}
.r-tq{{height:26px}}.tq{{position:absolute;top:2px;height:20px;background:#111827;color:#fff;border-radius:4px;font-size:11px;padding:2px 4px;overflow:visible;white-space:nowrap}}
.tq span{{position:relative;z-index:1}}
.r-sb{{height:118px}}.sh{{position:absolute;top:0;margin:0;border-top:4px solid var(--c);border-radius:4px;overflow:hidden;background:#000;cursor:pointer}}
.sh img{{display:block;width:100%;height:66px;object-fit:cover}}.sh figcaption{{background:var(--card);color:var(--ink);font-size:10px;line-height:1.25;padding:3px 3px 4px}}
.sh:hover{{outline:2px solid var(--c);z-index:2}}
@media (max-width:700px){{header,.lines,.cards,.vidwrap{{padding-left:16px;padding-right:16px}}.overview,.scroll,h2{{margin-left:16px;margin-right:16px}}}}
</style></head><body>
<header><h1>{e(P["title"])}</h1><p>{e(P["subtitle"])}</p></header>
<div class="lines"><div><b>情绪</b>{e(P["mood_line"])}</div><div><b>修片</b>{e(P["grade_line"])}</div><div><b>音乐</b>{e(P["music"]["name"])}</div></div>

{story}
<div class="vidwrap">{video_tag}</div>
<h2>时间轴<span class="hint">左右滑动 · 点分镜跳到视频该处 · 1 秒 = {PX}px</span></h2>
<div class="scroll" id="sc"><div class="tl">
 <div class="row ruler">{ticks}</div>
 <div class="row r-sec"><span class="lab">段落 · 叙事</span>{secs}</div>
 <div class="row r-emo"><span class="lab">情绪 · 修片</span>{emos}</div>
 <div class="row r-en"><span class="lab">能量 / 蓄势</span><svg width="{W}" height="82">{bands}<polygon points="{area}" fill="#f97316" opacity=".18"/><polyline points="{pts}" fill="none" stroke="#f97316" stroke-width="3" stroke-linejoin="round"/></svg></div>
 <div class="row r-mu"><span class="lab">音乐结构</span>{mus}<div class="beats">{beats}</div></div>
 <div class="row r-tq"><span class="lab">手法 · 转场</span>{tech}</div>
 <div class="row r-sb"><span class="lab">分镜</span>{board}</div>
</div></div>
<script>
const v=document.getElementById('v'),sc=document.getElementById('sc');
document.querySelectorAll('.sh').forEach(f=>f.addEventListener('click',()=>{{if(v){{v.currentTime=+f.dataset.t+0.05;v.play().catch(()=>{{}})}}}}));
document.querySelectorAll('.ov').forEach(a=>a.addEventListener('click',ev=>{{ev.preventDefault();sc.scrollTo({{left:+a.dataset.t*{PX},behavior:'smooth'}});sc.scrollIntoView({{behavior:'smooth',block:'center'}})}}));
</script></body></html>'''
open(out, 'w', encoding='utf-8').write(page)
print('wrote', out, f'{os.path.getsize(out) // 1024} KB,', len(thumbs), 'thumbnails')
