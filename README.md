# Tongqi Timeline 同期年表

**Ask any year — see China and the wider world side by side at the same moment.**
**问任意年份——看同一时刻的中国与世界并排对照。**

An Agentverse hosted agent (Agent Chat Protocol) built for the Merry Shipmas
hackathon, Fetch.ai track. The whole job completes inside the ASI:One
conversation: parse the year/event → search an embedded node database →
align China/World periods → compute the year's position on a logarithmic
timeline spanning 300,000 years → return a structured contrast answer.
A link to the companion timeline web app is included as a deep-dive.

为 Merry Shipmas 黑客松 Fetch.ai 赛道开发的 Agentverse 托管智能体
（Agent Chat Protocol）。主流程在 ASI:One 对话内完整完成：
解析年份/事件 → 检索内嵌节点库 → 中/外时段对齐 → 计算该年在
30 万年对数时间轴上的位置 → 返回结构化对照答案；
年表网页链接作为延伸阅读附在末尾。

- Agent: **Tongqi Timeline 同期年表** · handle `@tongqi-timeline`
- Address: `agent1q27xk2fqd2svpv9n48kfvz08v7lsw3s58cxeam0yavnjw973txsa5wk2ge8`
- Profile: https://agentverse.ai/agents/details/agent1q27xk2fqd2svpv9n48kfvz08v7lsw3s58cxeam0yavnjw973txsa5wk2ge8/profile

## What you can ask / 示例问法

| Ask 问法 | What happens 结果 |
|---|---|
| `公元前1754年，中国和世界各在发生什么？` | Hammurabi's Code vs Erlitou (Xia), with contrast note 汉谟拉比法典对二里头 |
| `221 BC` | Qin unifies China vs rising Rome 秦统一对罗马崛起 |
| `618年` / `618 AD` | Tang founded vs Islam's first years 唐立国对伊斯兰兴起 |
| `孔子` / `Confucius` | Axial Age side-by-side 轴心时代同框 |
| `金字塔` / `pyramid` | Khufu's pyramid vs late Liangzhu 胡夫金字塔对良渚晚期 |
| `30万年前` | Homo sapiens appears 智人出现 |
| `1000年` (non-node year 非节点年) | Period-level answer + nearest node 时段级对照 + 最近节点 |

Supported year formats 支持的年份格式：
`前1754` · `公元前221年` · `221 BC` · `221 BCE` · `618 AD` · `618 CE` ·
`公元618年` · `618年` · `-221` · `3万年前` · bare numbers 裸数字；
plus ~90 event/person keywords in Chinese and English
（汉谟拉比、孔子、金字塔、秦统一、Hammurabi、Confucius、pyramid、Qin…）。
Replies follow the user's language（中文问中文答，英文问英文答）。

Range 范围：300,000 BC – AD 2026（公元前30万年—公元2026年）；
early dates are approximate 早期年代为约数，答案中会标注「约」。

## How it works / 架构

```
ASI:One chat ──ACP──▶ agent.py
                        ├─ parse_year / match_keyword   意图解析（正则+关键词词典）
                        ├─ EVENTS (35 nodes)            节点库检索
                        ├─ CN_PERIODS / WD_PERIODS      中/外时段对齐（21+21）
                        ├─ log_position                 对数轴定位计算
                        ├─ build_answer                 结构化双语回答
                        └─ llm_comment (optional)       ASI:One 模型一句点评（可选）
```

- **Facts come from the embedded database**, not from the LLM — the model,
  when available, only adds one grounded comment line. If it is unavailable
  or fails, the embedded contrast note stands alone.
  事实来自内嵌数据库，不来自模型；模型只补一句有据点评，失败自动回退。
- **LLM integration**: Agentverse hosted agents receive `ASI1_API_KEY` /
  `ASI1_BASE_URL` injected into the environment (Fetch.ai docs); the agent
  calls the OpenAI-compatible ASI:One endpoint, model `asi1`, with a prompt
  constrained to the retrieved facts. No key is stored in code.
  LLM 集成：平台注入环境变量，OpenAI 兼容客户端调用，代码中不存密钥。
- **Logic/protocol separation**: the logic layer is pure stdlib and
  importable without `uagents`, so it can be unit-tested locally; the
  Agent Chat Protocol layer activates only on the hosted runtime.
  逻辑层纯标准库、无 uagents 也可本地测试；协议层仅在托管环境启用。

## Data / 数据说明

- 35 event nodes from Homo sapiens (−300,000) to today (2026), each with
  a China side, a World side and a one-line contrast, in Chinese and English.
  35 个事件节点（智人出现→2026），每节点含中国侧、世界侧与一句对照，中英双语。
- 27 nodes share their wording and dating with the companion
  「同期 · 中西对照年表」web app (audited three rounds); 8 more
  （印度河、卡迭石、宋、明、清、1840、1912、1949）follow standard
  reference dating. Early dates are approximate and marked as such.
  27 个节点与年表网页同源同口径（经三轮内容审计）；其余 8 个按通行史实，
  早期年代为约数并已标注。
- Period tables let **any** year land in a China period and a World period,
  not just node years. 时段表让任意年份都能落位，不只节点年。
- Recurring lens: preservation/evidence bias — what survives and gets named
  vs what actually existed （保存偏差：留下来并被命名的 vs 真正存在过的）。

## Run / test locally 本地运行与测试

```bash
python3 test_agent_logic.py   # 20 cases + structural checks, no uagents needed
python3 -c "import agent; print(agent.answer_query('公元前1754年'))"
```

Deploying to Agentverse: see [DEPLOY.md](DEPLOY.md).
部署到 Agentverse 见 [DEPLOY.md](DEPLOY.md)。

## Roadmap / 后续

- Deep-link the timeline app by year (`?year=`) from agent answers
  （智能体回答按年份深链到年表网页）。
- Multi-turn follow-ups ("the node before that") 多轮追问。
- More nodes (40–60) and ASI Interactive Cards 扩节点与交互卡片。
