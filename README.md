# Tongqi Timeline 同期年表

**Ask any year — see China and the wider world side by side at the same moment.**
**问任意年份——看同一时刻的中国与世界并排对照。**

Tongqi （同期， "the same period") is an interactive web timeline built for the
Merry Shipmas hackathon (Open build track). History is usually taught in
separate silos — Chinese history in one book, world history in another — so
the same year rarely appears in both. Tongqi puts them on one logarithmic
axis spanning 300,000 years: search a year or an event (618, 221 BCE,
Confucius) and China and the wider world appear side by side, with dynasty
duration bars and a "preservation bias" note on what survives in the record
versus what actually existed. Deep links (`?year=618`, `?year=-221`) open the
exact year being discussed.

「同期」是为 Merry Shipmas 黑客松（Open build 赛道）开发的交互式网页年表。
中国史与世界史通常分开讲授，同一个年份很少同框；同期把两者放到一条跨越
30 万年的对数轴上：搜年份或事件（618、公元前221年、孔子），中国与世界
并排呈现，附朝代时长条与「保存偏差」一节（留存下来的 ≠ 当时存在的）。
深链（`?year=618`、`?year=-221`）可直接打开所讨论的年份。

- Web app 网页版：https://muse.ai/s/tong-qi-zhong-xi-dui-zhao-nian-biao-xed79bjxsxdxyxfxa/CNoBbRVWZVvWV6-uaWVh5zwYGrik8kIX7YBJZilVbRc
- Agent 智能体：**Tongqi Timeline 同期年表** · handle `@tongqi-timeline`
- Address: `agent1q27xk2fqd2svpv9n48kfvz08v7lsw3s58cxeam0yavnjw973txsa5wk2ge8`
- Profile: https://agentverse.ai/agents/details/agent1q27xk2fqd2svpv9n48kfvz08v7lsw3s58cxeam0yavnjw973txsa5wk2ge8/profile

> Status note (Dec 19): the Agentverse agent is deployed and discoverable in
> ASI:One, and its logic passes 20 local tests, but conversational replies in
> ASI:One were not yet working at submission time (messages are read, no
> reply text). The web timeline above is the primary submitted product; the
> agent code in this repo is the companion implementation.
>
> 现状说明（12月19日）：智能体已部署、在 ASI:One 可搜到，逻辑层本地测试
> 20/20；但提交时 ASI:One 对话回复尚未打通（消息已读、无回复正文）。
> 本次提交的主产品是上面的网页年表，仓库中的智能体代码为配套实现。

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
