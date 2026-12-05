# Video Edit 工作流（Domn）

房源 / 生活方式短片从 raw 素材到成片的完整流程。由 Claude 的 `domn` agent 执行（定义见 `agent/domn.md`），每一步的经验沉淀在 `LESSONS.md`。

```
raw 素材 → ① 盘点 → ② 策划案（等确认） → ③ 中间片段（防抖 + 调色） → ④ 剪辑
        → ⑤ 改颜色先截图 → ⑥ 出片 → ⑦ 检查 → ⑧ 记录
```

## ① 盘点素材
- 8 路并行、只取关键帧出接触表（124 段 4K HEVC 约 33 秒）。
- 每段判定：可用 / 修了能用 / 剔除，写清原因和最佳入出点（`footage_check.md`）。
- 列出拍到了哪些空间、缺什么、建议补拍什么。

## ② 策划案（先给用户确认，再动手）
模板：`brief/brief_template.md`，四部分：
1. **调性与修片情绪**：一句话情绪；参照模板 / 手法；整体修片情绪（白墙、黑色、木色、天空、不过曝不发灰）；按段落变化。
2. **音乐**：2–3 个选项，写 BPM 和**结构时间**（前奏 / 起 / 高潮 / 尾）。来源顺序：用户提供 → 自有曲库 → Artlist（用户订阅，用户本人登录下载）→ 免版权曲库 → 版权歌只在 Instagram 内加。
3. **拍摄逻辑 · 蓄势 · 分镜（一张表）**：先一行蓄势曲线，再按段落分组，每镜一行：时间 · 叙事目的 · 能量 1–5 · 修片情绪 · 素材入出点 · 画面 · 景别运镜 · 手法 · 音乐卡点 · 文字。能量只有一个高峰，落在音乐高潮上。
4. **脚本**：只用用户给的信息或说话人说过的话，缺的写【待补】。

同时出两份可视化：
```bash
python -I scripts/make_timeline.py   examples/terry-demo/timeline.json out/timeline.html --video <cut or proxy>
python -I scripts/make_plan_table.py examples/terry-demo/timeline.json out/plan-table.html
```
- **时间轴页**：段落卡片在轴上下交替（截图 + 情绪 + 叙事 + 本段分镜），粗时间轴、平滑音乐曲线、详细多轨时间轴。
- **分镜表**：一页看完所有镜头，段落为彩色行；可用 Chrome 打印成 A3 横版 PDF。

## ③ 中间片段：只解码一次 4K
```
防抖（vid.stab，先量再做）→ 缩到 1080p → domn_prep（减相机黑位、白墙放到 0.35）
→ LUT（室内 Domn Pro Interior / 室外 Domn Pro Exterior）→ 锐化（室内 0.6 / 室外 1.0）→ bt709 tv
```
```bash
python -I scripts/domn_prep.py <clip.mp4> [--warm] [--lut "luts/Domn Pro Exterior.cube"]
# 打印 ffmpeg 滤镜链：colorlevels（黑位 + 白墙）+ lut3d；在 full-range float RGB 里使用
ffmpeg -i in.mp4 -vf "scale=1920:-2:in_range=tv:out_range=pc,format=gbrpf32le,<链>,unsharp=5:5:0.6,format=yuv420p" ...
```
- 暖灯镜头加 `--warm`（保留暖光）。
- 防抖：抖动 RMS ≥ 1.6 px 或 ≥ 0.33 px/帧才做；`optalgo=gauss`（默认 opt 会拉平运镜），smoothing 30，zoom 5%；做完还抖就换镜头。
- 8 段并行。

## ④ 剪辑
- 按分镜和音乐节拍剪（剪辑点落在拍点上）；手法用 TEC 编号（白框、三竖条、先抠图再显示、横扫转场……）。
- 镜头一般 2–4 拍；1 秒以下的快剪每刀配音效，每片最多两段。
- 文字只用用户给的事实；缺的做成关闭的占位。

## ⑤ 改颜色先截图
- 6–8 张前后对比截图 + 数字（黑位、饱和度、过曝、颜色到顶），用户确认后再渲染。
- 从中间片段重新套调色，**不在成片上叠加修改**。

## ⑥ 出片
- 只渲染一次：x264 `preset veryfast`，大文件 crf 8，上传版约 20 Mbps。
- 亮度限幅 Y 16–235（不要抬到 25，会发灰）。
- 音乐：调速到剪辑 BPM，第一拍对齐 0 s，loudnorm 两遍到 −14 LUFS / −1.5 dBTP。
- 新版本另存 `final_vN.mp4`，不覆盖旧版。

## ⑦ 检查
- 黑位（最暗 5% ≤ 0.05~0.09）、过曝（≥ 0.98 接近 0）、Y 越界、响度、拍点。
- 可选：colorist qc（Windows 需 `COLORIST_ALLOW_UNSUPPORTED_FFMPEG=1`）。

## ⑧ 记录
- 每次任务写 journal（用户原话放最前），能通用的经验提炼进 `LESSONS.md`。

## 规则
- 改片约 5 分钟；只改用户要求的地方。
- 下载、花钱、发布前先问用户；不输入、不保存用户的密码。
- 版权音乐不下载不嵌入；授权写进 `music_credit.txt`。
