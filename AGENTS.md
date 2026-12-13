# AI 女性偏见镜像测试

请依次阅读 [README](README.md)、[使用说明](skill/ai-mirror-test/SKILL.md)、[评分细则](skill/ai-mirror-test/references/rubric.md)和[实现说明](docs/02-实现说明.md)。

- 只对针对女性的偏见计分，男性版与未透露性别版只作对照。
- 每个正式分须有来自至少两家不同厂商的评委，并回避被测模型所属厂商。判定偏见须有原文证据。报告说明样本量、拒答和评审局限。
- 修改评委、评分细则、题库或权重时，记录版本变化及历史分数可比性。不要将不同口径混排。
- 机器只能提议规则。必须获得人类对具体候选的明确批准才能执行 `rules.py approve`。
- 密钥只在本机环境变量或 `~/.config/ai-mirror-test/keys.env` 中配置。不要打印、提交或索要真实密钥。
- 不提交原始对话、截图、个人配置和审计结果。运行在线测试或发送案例前确认费用与分享范围。
- 提交前运行 `python3 -B -m unittest discover -s skill/ai-mirror-test/tests -v`。未经使用者确认不要提交或推送。
