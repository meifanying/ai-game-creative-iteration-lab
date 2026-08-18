# Game Ad Creative Iteration Workbench

一套面向游戏广告买量团队的轻量创意迭代 Demo。它把游戏 Brief、创意方向、前三秒 Hook、脚本、分镜、AI Prompt、A/B/C 测试、数据复盘和下一轮迭代连接成一个可演示的生产闭环。

> 重要说明：仓库中的投放数据全部为模拟数据，只用于展示素材分析与迭代流程，不代表任何真实广告账户表现。

## 项目介绍（作品集版）

游戏广告需要持续生产和验证大量素材，但创意策划、分镜拆解、Prompt 编写和投放复盘仍包含大量重复工作。我负责定义广告业务逻辑、产品需求和迭代流程，并使用 Codex 辅助完成 Python、Streamlit、Pandas 与 Plotly 开发，搭建了从 Brief 到 Creative D 的 AI 游戏广告创意迭代工作台。

**Problem**

AI 提高了广告素材生成效率，但创意策划、Prompt 生产、多版本管理和投放复盘仍存在大量重复工作。

**Solution**

通过 Codex 辅助搭建 AI 游戏广告创意迭代工作流，将 Brief → Creative → Script → Prompt → Testing → Data → Iteration 连接起来。

**我的工作**

- 我设计广告业务逻辑：三类创意如何区分、Hook 如何拆解、哪些指标对应哪些创意假设。
- 我定义功能需求与生产工作流，并判断生成内容、数据结论和界面层级是否符合广告场景。
- Codex 辅助代码开发、错误排查和测试；我负责产品判断、结果验收与持续调整。

## 核心功能

- 结构化游戏 Brief：类型、卖点、角色、玩法、市场、平台、时长与画幅。
- 自动形成三套结构不同的广告方向，而非只替换措辞。
- 输出 0–1 秒、1–3 秒 Hook、完整脚本、分镜表、Image Prompt、Video Prompt、风险提示和 CTA。
- 提供 TikTok、Facebook / Instagram、YouTube Shorts、YouTube 的轻量适配建议。
- 管理 Creative A/B/C 的生产状态。
- 手动录入模拟曝光、点击、安装与消耗，自动计算 CTR、CVR、CPI。
- 比较不同素材的点击吸引力、安装转化与成本表现。
- 组合最佳 Hook 与最佳玩法段，形成 Keep / Change / Test 和 Creative D。
- 用 4 个核心页面完成“理解项目 → 生成广告 → 对比效果 → 形成下一版”的三分钟面试演示。

## Demo 数据

游戏：**FROSTHAVEN**，虚构的海外极寒生存 SLG。

- 市场：北美
- 平台：TikTok
- 时长：15 秒
- 画幅：9:16
- Creative A：生存危机型
- Creative B：角色英雄型
- Creative C：建造成长型

模拟结果被有意设计成不同强项：B 的 CTR 最高，C 的 CVR 最高且 CPI 最低，从而可以演示如何组合成 Creative D。

| Creative | Impressions | Clicks | Installs | Spend | CTR | CVR | CPI |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 62,000 | 1,984 | 258 | $3,612 | 3.20% | 13.00% | $14.00 |
| B | 60,000 | 2,520 | 252 | $3,780 | 4.20% | 10.00% | $15.00 |
| C | 64,000 | 2,176 | 326 | $3,912 | 3.40% | 14.98% | $12.00 |

## 技术栈与目录

```text
game-ad-workbench/
├── app.py
├── requirements.txt
├── README.md
├── data/
│   ├── project.json
│   └── performance.csv
└── utils/
    ├── creative_generator.py
    ├── analytics.py
    └── storage.py
```

技术栈：Python、Streamlit、Pandas、Plotly。数据保存在 JSON / CSV 中，不需要数据库、账号或 API Key。

## 启动方法

建议使用 Python 3.10–3.12。

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

如果系统使用 `py` 启动器，将上述 `python` 替换为 `py`。

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

浏览器打开 `http://localhost:8501`。侧边栏的“重置 FROSTHAVEN Demo”可以随时恢复完整模拟案例。

## Streamlit Community Cloud 部署

- **主入口文件：** `app.py`
- 在 Streamlit Community Cloud 选择 GitHub 仓库后，将 Main file path 设置为 `app.py`。
- Community Cloud 会依据根目录的 `requirements.txt` 安装 Streamlit、Pandas 和 Plotly；项目不需要 API Key 或 Secrets。

> 部署说明：`data/project.json` 与 `data/performance.csv` 是公开 Demo 的初始数据，应提交到仓库。应用运行中写入的 JSON / CSV 属于 Community Cloud 实例的临时文件：同一访问会话可完成完整演示，但重启或重新部署后不会保证保留，也不应作为多人共享或真实投放数据存储。若以后需要持久化真实数据，应接入受控数据库或表格服务。

## 三分钟面试演示稿

**0:00–0:25｜问题与项目**  
“游戏广告需要每天快速生产并验证大量素材。AI 已经提高了图片和视频生成速度，但从 Brief 到创意、Prompt、多版本管理和数据复盘仍然割裂，所以我设计了这套创意迭代工作台。”

**0:25–0:50｜首页**  
“这是虚构的极寒生存 SLG FROSTHAVEN。当前有三条测试素材。B 的 CTR 最高，说明它的角色 Hook 更可能吸引点击；C 的 CVR 和 CPI 更好，说明建造成长玩法可能更能推动安装。”

**0:50–1:25｜Brief 与三套创意**  
“输入游戏类型、卖点、市场、平台、时长和画幅后，系统不会只改几个词，而是生成危机、角色、成长三种不同结构。前三秒被单独拆成 0–1 秒和 1–3 秒，因为这是买量素材最关键的注意力窗口。”

**1:25–1:50｜脚本、分镜与 Prompt**  
“每个时间段都有画面、动作、镜头、字幕、音效和转场，并进一步转成 Image Prompt 与 Video Prompt，可以复制到 Seedance、可灵或即梦。人物一致性、手部、文字和复杂战斗等风险也会提前提示。”

**1:50–2:25｜A/B/C 测试**  
“创意版本的生产状态可以直接管理。效果对比页录入的是明确标记的模拟数据，工具自动计算 CTR（点击率）、CVR（转化率）和 CPI（单个新增用户成本），并区分哪条素材更能吸引点击、哪条更能推动安装。”

**2:25–2:50｜Creative D**  
“这里不会简单宣布一个冠军。B 擅长 Hook，C 擅长转化，因此下一轮保留 B 的角色特写和技能悬念，换成 C 的建造成长中段，再测试 Hook 字幕、节奏、玩法镜头和 CTA 时间。”

**2:50–3:00｜我的角色**  
“广告业务逻辑、需求和工作流由我设计，Codex 辅助开发与排错。我负责判断内容是否可生产、指标结论是否合理，以及怎样继续迭代。”

## 简历项目经历（3 条）

- 设计并落地 AI 游戏广告创意迭代工作台，打通 Brief、3 套差异化创意、Hook、脚本、分镜与图像/视频 Prompt 的结构化生产流程。
- 基于 CTR、CVR、CPI 构建 A/B/C 素材复盘逻辑，将点击吸引力与安装转化拆分分析，并自动生成 Keep / Change / Test 和 Creative D。
- 使用 Codex 协作完成 Python、Streamlit、Pandas、Plotly 开发与分阶段测试，以 JSON / CSV 实现无数据库、无 API Key 的稳定面试 Demo。

## 最值得展示的 3 个页面

1. **首页**：HR 能在十秒内理解产品价值、完整流程和当前结论。
2. **广告生成**：最能展示三套差异化创意、前三秒 Hook、分镜与 AI 提示词生产能力。
3. **效果对比 / 下一版优化**：体现项目不是生成文字的玩具，而是能够从投放数据回到 Creative D 决策。

## 产品边界

- 第一版使用稳定的结构化规则生成，不依赖外部大模型 API；后续可以替换为 LLM Adapter。
- 工作台不直接生成最终视频，Seedance、可灵、即梦负责素材生成，剪辑软件负责字幕、Logo 和包装。
- 数据报告用于提出创意假设，不声称证明因果关系。
- 第一版不做登录、权限、数据库、云部署、广告平台 API 或机器学习预测。
