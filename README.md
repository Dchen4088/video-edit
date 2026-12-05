# Video Edit

房源 / 生活方式短片的剪辑工作流：从 raw 素材到成片的策划、调色、剪辑、检查和复盘。
由 Claude 的 `domn` agent 执行，也可以手动照做。

| 内容 | 位置 |
|---|---|
| 完整工作流（8 步） | [WORKFLOW.md](WORKFLOW.md) |
| 策划案模板（修片情绪 · 蓄势 · 分镜一张表） | [brief/brief_template.md](brief/brief_template.md) |
| domn agent 定义（Claude Code） | [agent/domn.md](agent/domn.md) |
| 通用 agent 指令（Codex / 其他工具自动读取） | [AGENTS.md](AGENTS.md) |
| ChatGPT 项目 / 自定义 GPT 指令 | [chatgpt/INSTRUCTIONS.md](chatgpt/INSTRUCTIONS.md) |
| 经验总结（每次任务后更新） | [LESSONS.md](LESSONS.md) |
| 脚本 | [scripts/](scripts/) |
| 自研 LUT | [luts/](luts/) |
| 完整案例：Terry Demo House（90 s，8 个版本） | [examples/terry-demo/](examples/terry-demo/) |

## 脚本

| 脚本 | 作用 |
|---|---|
| `domn_prep.py` | 每个镜头测白墙和相机黑位，输出 ffmpeg 滤镜链（colorlevels + LUT） |
| `build_domn_pro_lut.py` | 生成 `Domn Pro Interior / Exterior.cube`（参数在文件开头） |
| `build_hm_luts.py` · `make_previews.py` | HM 01–08 LUT 和预览图 |
| `pro_grade.py` | 单张主图的专业调色（局部高光恢复、白墙中性、vibrance） |
| `match_reference.py` | 按参考图的白点、亮度分布、饱和度匹配调色 |
| `beat_track.py` | 只用 numpy 测 BPM、拍点和重音 |
| `make_timeline.py` | 策划 JSON → 可视化时间轴页（段落卡片 + 分镜 + 音乐曲线 + 多轨） |
| `make_plan_table.py` | 策划 JSON → 一页分镜表（可打印 PDF） |

需要：Python 3.11+（numpy、opencv-python）、ffmpeg（含 vid.stab）、Chrome（打印 PDF）。

## LUT

| LUT | 用途 |
|---|---|
| Domn Pro Interior.cube | 室内默认：明亮自然、白墙中性、黑色真黑、不过曝 |
| Domn Pro Exterior.cube | 室外默认：颜色鲜艳、红橙加强、保留天空 |
| HM 01–08 | 商业主调 / 创意风格 |

Domn Pro 两个 LUT 要先跑 `domn_prep.py`（减黑位、白墙放到 0.35）再套；锐化在 LUT 之后加。

## 案例：Terry Demo House
- `Terry-demo-案例.md`：完整策划案回填 + 8 个版本复盘
- `terry-demo-timeline.html`：可视化时间轴（浏览器打开）
- `terry-demo-plan-table.html` / `Terry-demo-策划分镜表.pdf`：分镜表
- `terry-demo-mindmap.html`：思维导图
- `timeline.json` · `shots_detail.json` · `case_shots.json`：生成上面页面用的数据

未包含：原始素材和成片视频（体积大）、音乐文件（Artlist 授权，不可再分发）、第三方 LUT。
