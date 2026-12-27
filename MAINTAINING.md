# 维护和验证

## 在哪里修改

| 路径 | 用途 |
|---|---|
| [网页版入口](chatgpt/lianxh-peer-review-web/SKILL.md) | 分派条件、隔离要求、手工分送、回收和编者交付 |
| [网页版参考文件](chatgpt/lianxh-peer-review-web/references/) | 送审准备、共同指令、编者核查、收卷表。手工工具包也从这里取文件 |
| [分步指南](chatgpt/START-HERE.md) 和 [启动词](chatgpt/00-start.md) | 未安装技能时的操作顺序和提示词 |
| [Codex 入口](codex/lianxh-peer-review/SKILL.md) | 本地工作流程和独立子代理规则 |
| [panel.py](codex/lianxh-peer-review/scripts/panel.py) | 同稿分发、回执、补派和原文一致性核查 |
| [build.py](tools/build.py) | 构建和逐文件复核下载包，只打包明确列出的文件 |

稿件匿名处理、隔离判断和证据复核都需要实际检查。不要在脚本或提示词里写死前一轮的疑点、期刊、结论或个人目录。公共规则变更时记得对照两个平台和免安装启动词。

## 本地核查

在仓库根目录用 Python 3.10+ 执行。脚本只用标准库，无需安装依赖。下例用 `python` 表示已经核对的解释器。

```sh
python -B -X utf8 tools/build.py --check
python -B -X utf8 codex/lianxh-peer-review/evals/test_panel.py
```

第一条核对当前版本的 ZIP、同名源码、工具包内嵌的原生安装包及 SHA-256。第二条只使用临时目录中的合成材料，覆盖同稿校验、缺件、重复、补派、改动检测与防覆盖。

## 更新一版

1. 修改对应平台的源码，保留稳定的技能名称。将该端 `SKILL.md` 中的 `metadata.version` 增加一个版本。若网页版完整包中任何提示词改变，也应更新网页版版本号。
2. 更新 [README](README.md)、[网页版指南](chatgpt/START-HERE.md) 的版本与文件名，补充 [变更记录](CHANGELOG.md)。若增加文件，要在构建脚本的清单中显式登记。
3. 执行 `python -B -X utf8 tools/build.py`，然后重跑上面的两个检查。脚本按版本名新建 ZIP。已有同名包与源码不一致时会停止，防止覆盖旧版本。`downloads/SHA256SUMS.txt` 是当前推荐的三个包的校验值清单。
4. 审查变更文件和 ZIP 内部内容，确保没有真实稿件、机器标识和访问凭据。只提交本轮要发布的文件。推送后在未登录的环境核对公开下载链接和 SHA-256。
5. 网页版打开「技能」检查更新或上传入口，按实际界面安装，并核对「已安装」列表、名称及参考文件。本地版更新前检查并保留旧版及本地修改。仅在获得授权时使用自编稿做真实会话演练。安装完成、隔离得到验证和论文结论得到验证分别记录。

## 三个行为检查

- 作者透露了自己怀疑的公式。检查共同指令中有没有泄露这个猜测。
- 原定三份，只收到两份，其中一人接触过研发史。应记录一份暂可用，不能宣称三人一致。
- 两人支持命题，一人给出符合假设的反例。要先验反例，再决定如何处理该命题。

[Codex 评测用例](codex/lianxh-peer-review/evals/evals.json) 提供了完整示例。脚本测试不能代替对语言模型实际行为的观察。
