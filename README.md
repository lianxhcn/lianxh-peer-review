# 论文独立模拟外审

让三位 AI 审稿人各自在新的上下文中读同一篇论文，自行判断最重要的贡献和最值得质疑的结论。收齐报告后，编者再回到原稿、推导和数据逐项核实。

适合投稿前的中英文论文，尤其是经济学、计量方法、实证研究与统计软件论文。默认只审不改。

## 下载与使用

| 使用环境 | 下载 | 如何开始 |
|---|---|---|
| 网页版 ChatGPT，有技能上传入口 | [原生安装包 v1.1.0](https://raw.githubusercontent.com/lianxhcn/lianxh-peer-review/main/downloads/lianxh-peer-review-web-v1.1.0.zip) | 打开 [技能](https://chatgpt.com/skills)，选择「添加技能 → 从电脑上传」。直接选择该 ZIP，按界面提示安装 |
| 网页版 ChatGPT，希望手工分送或没有技能入口 | [网页版完整工具包 v1.1.0](https://raw.githubusercontent.com/lianxhcn/lianxh-peer-review/main/downloads/lianxh-peer-review-chatgpt-kit-v1.1.0.zip) | 解压后先读 `START-HERE.md`。内含原生安装包和可直接粘贴的指令，无须安装也能使用 |
| 本地 Codex | [Codex 安装包 v1.0.0](https://raw.githubusercontent.com/lianxhcn/lianxh-peer-review/main/downloads/lianxh-peer-review-v1.0.0.zip) | 解压并保留最外层 `lianxh-peer-review/` 文件夹，放到用户技能目录 `~/.agents/skills/`，在新会话调用 |

[网页版分步指南](chatgpt/START-HERE.md) · [免安装启动词](chatgpt/00-start.md) · [Codex 操作手册](codex/lianxh-peer-review/references/runbook.md) · [文件校验值](downloads/SHA256SUMS.txt)

**网页版启动词** (先在编者对话中提供主稿和允许送审的附件)

> 请用「论文独立模拟外审」技能，对这篇论文做三人独立外审。不给审稿人看研发记录，不分配立场和重点。请保留三份报告原文，收齐后核查最影响投稿决定的证据，先不改稿。若当前环境无法独立委派，请给我分开投递的材料。

**Codex 启动词** (在论文项目中使用)

> 请用 $lianxh-peer-review 对当前主稿和附录做三人独立模拟外审。允许审稿人自行编写小程序核查关键结果，随稿程序只读。保留报告和核验记录，先不改稿。

## 怎样判断三份意见

假设 A、B 都认可一个定理，C 给了一个反例。先核对反例是否满足全部假设。若满足，一个反例就足以推翻全称命题。再检查哪些推论和实证建议依赖它。如果三人都说某张表的缺失率为 7%，却没有给出分母或原表，编者依然要标明待核。

1. **固定同一稿件。** 在副本中去除作者、稿次、批注和研发记录。检查正文、公式、图表及附录的等价性。
2. **独立送审。** 每位评审只接触同一套材料和 [同一份中性指令](chatgpt/lianxh-peer-review-web/references/02-reviewer.md)。不分配各自的专业角色，不要求凑满问题数量。
3. **独立验算。** 可重推、找反例、手算或自编短程序复核。没有数据或运行环境时，明确可核范围。
4. **收齐再综合。** 原样保留每份完整报告，辨别真正的分歧和单纯的未提及。按 [编者指南](chatgpt/lianxh-peer-review-web/references/03-editor.md) 回到证据，交付可保留的贡献、投稿风险、复核结果和待裁定事项。

## 独立性的边界

是否可以自动建立三个彼此隔离的任务，取决于当前模型、工具和工作区。技能本身不能增加平台权限。无法实际建立独立会话时，按 [分会话流程](chatgpt/START-HERE.md) 操作。不要在同一对话中扮演三人后称为独立评审。

即使会话分开，使用同一基础模型仍可能产生共同偏差。分目录不是操作系统级隔离。此工具供作者自查，不代表真人外审、期刊决定或录用概率。

只使用有权处理的材料。**本仓库公开，切勿把论文、评审报告、数据、凭据或私人对话提交到仓库、Issues 或 Pull Requests。** 反馈问题时请用虚构的最小示例。

[ChatGPT 技能说明](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) · [临时聊天与个性化](https://help.openai.com/en/articles/8914046-temporary-chat-in-chatgpt) · [技能目录与格式](https://learn.chatgpt.com/docs/build-skills)

## 维护

网页版和 Codex 版在本仓库分别维护、独立编号。修改源码后需要重新构建下载包，已安装的副本也需单独更新。详见 [维护和验证](MAINTAINING.md) 与 [变更记录](CHANGELOG.md)。
