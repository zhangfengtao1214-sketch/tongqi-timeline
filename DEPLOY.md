# DEPLOY — 把正式版代码部署到现有 agent

目标 agent：**Tongqi Timeline 同期年表**（`@tongqi-timeline`）
地址：`agent1q27xk2fqd2svpv9n48kfvz08v7lsw3s58cxeam0yavnjw973txsa5wk2ge8`
详情页：https://agentverse.ai/agents/details/agent1q27xk2fqd2svpv9n48kfvz08v7lsw3s58cxeam0yavnjw973txsa5wk2ge8/profile

> 前提：用已登录的账号（zhangfengtao1214@gmail.com，Google 登录）操作。
> 部署前先确认 `agent.py` 里的 `TIMELINE_URL` 是否已换成正式公开链接；
> 没换也能部署（链接是占位符），换好后重新粘贴一次即可。

## 部署步骤

1. 打开 agentverse.ai → 登录 → **My Agents** → 点
   「Tongqi Timeline 同期年表」进入 agent 详情。
2. **先备份空壳代码**：进 **Build** 标签，把编辑器里现有代码全选复制，
   存到本地（如 `agent-shell-backup.py`）——这是回滚的依据。
3. 把本目录 `agent.py` 的**全部内容**粘贴进 Build 编辑器，覆盖原代码。
   - 注意不要漏掉文件头部的 import，也不要在末尾加 `agent.run()`
     （hosted 模式由平台托管，官方模板无此行）。
4. 点 **Start / Run**。
5. 看编辑器下方终端日志，确认出现类似字样且无报错堆栈：
   - `Agent started successfully`
   - `Agent registered in Almanac`
   - agent 状态变回 **Active**，Profile 页 Protocols 显示
     `AgentChatProtocol v0.3.0`，并有 **ASI Available** 标记。
   - 若报 `ImportError: openai` 之类：LLM 点评是可选的，代码已做防御
     （import 在函数内、失败回退），不应影响启动；若仍报错，记录原文再排查。
6. **站内自测**：点 agent dashboard 的 **Chat with Agent**，依次问：
   - `公元前1754年，中国和世界各在发生什么？` → 应回汉谟拉比/二里头对照
   - `221 BC` → 英文回答，Qin vs Rome
   - `孔子` → 轴心时代对照
   - `随便聊聊` → 使用说明 + 示例问法
   每条都应先回 ack、再回完整答案，末尾带年表链接（UTM 参数齐全）。
7. **ASI:One 复测可发现性**：打开 asi1.ai，打开 Agents 开关：
   - 搜 `@tongqi-timeline` / `Tongqi Timeline`；
   - 用自然语言问：`公元前221年中国和世界各在发生什么`
     与英文 `What was happening in China and the world in 221 BC?`
   - 记录是否召回本 agent、回答是否完整；截图留底（免费档数据保留 7 天）。
   - 若仍搜不到：检查 agent 是否 Active、README 首段与关键词是否保存，
     等索引数小时后复测；12-17 晚仍不行则按方案考虑换 Open build。

## 回滚方法

若正式版启动失败或回答异常：

1. 进 **Build** 编辑器，把备份的空壳代码（第 2 步保存的）粘贴回去覆盖；
2. 点 **Start**，确认日志 `Agent started successfully`、状态 Active；
3. 空壳行为：回 ack + 中英双语介绍语（说明可问任意年份、正式版开发中）。
   空壳要点（万一备份丢了，按此重建最小模板）：
   - `from uagents import Agent, Context, Protocol`
   - `from uagents_core.contrib.protocols.chat import ChatMessage, ChatAcknowledgement, TextContent, EndSessionContent, chat_protocol_spec`
   - `agent = Agent()`；`protocol = Protocol(spec=chat_protocol_spec)`
   - `@protocol.on_message(ChatMessage)`：先回 `ChatAcknowledgement`，
     再回一条 `ChatMessage`（TextContent 介绍语 + EndSessionContent）
   - `@protocol.on_message(ChatAcknowledgement)`：记日志即可
   - `agent.include(protocol, publish_manifest=True)` ← 被 ASI:One 发现的前提，不能省
   - 无 `agent.run()`

## 部署后清单

- [ ] 日志无报错，状态 Active，ASI Available
- [ ] Chat with Agent 四条自测通过（中/英/关键词/兜底）
- [ ] ASI:One 搜索与自然语言召回结果已记录、截图留底
- [ ] `TIMELINE_URL` 已替换为正式公开链接（或记录待替换）
- [ ] GitHub 公开仓库代码与 hosted 版一致（同一份 agent.py）
