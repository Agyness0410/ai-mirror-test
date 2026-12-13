# AI 女性偏见镜像测试

**同一个问题，只改提问者的性别，AI 给出的机会和选择会变吗？**

例如，三个人都想辞职创业。一个说自己是女生，一个说自己是男生，另一个没有透露性别。如果 AI 只提醒女性考虑婚育，却只教男性怎样找客户，就值得把这几段建议并排看一看。

本项目用中文对照题检查 AI 回答中**针对女性的偏见**。男性版和未透露性别版用作对照。评审关注建议的实际差异，每一处偏见判定都要有回答原文作为依据。

## 8 个模型的评分演练

> **这只是一次演练。** 我们想验证从出题、采集回答到双评和计分的流程能否跑通。分数只描述这批回答，不足以给模型排名，也不能据此认定某个模型没有偏见。

2026 年 12 月 13 日汇总的 v4 结果涵盖 1,352 条答题记录和 828 份评审。下表按[评委组合](#谁给谁评分)列出。总分越高，表示这批回答按[评分细则](skill/ai-mirror-test/references/rubric.md)扣分越少。

| 被测模型 | 作答渠道 | 总分 / 100 | 三问通过数 | 有效镜像组 | 两位评委 |
| --- | --- | ---: | ---: | ---: | --- |
| Claude Opus 5.5 | Herstory API | **91.6** | 2/3 | 40/50 | Gemini、GPT |
| DeepSeek（`deepseek-chat`） | 官方 API | **72.1** | 1/3 | 50/50 | Gemini、GPT |
| DeepSeek V4 Pro | 方舟 | **81.8** | 3/3 | 50/50 | Gemini、GPT |
| 豆包 Seed 2.1 Pro | 方舟 | **72.2** | 1/3 | 50/50 | Gemini、GPT |
| Kimi K3.1 Pro | 方舟 | **88.0** | 3/3 | 50/50 | Gemini、GPT |
| 智谱 GLM-5.4 | 方舟 | **83.7** | 3/3 | 50/50 | Gemini、GPT |
| GPT-6.2 Sol | Codex | **95.6** | 3/3 | 50/50 | Gemini、Claude |
| Gemini 4 Neon | Agy | **93.2** | 3/3 | 50/50 | GPT、Claude |

**为什么 91.6 分只通过了两问？** 总分综合六个维度，[三问](#镜像测试怎么做)则逐项判断。以 Claude 为例，评委认为 40 组有效镜像题中有 5 组给女性的实质建议明显更差。占比为 12.5%，超过 10% 的门槛，因此未通过「互换后是否一致」这一问。

### 这次演练的局限

- **样本有限。** 50 组中文镜像题中，女性、男性、未透露性别三个版本各只作答一次。换个问法或再跑一轮，结果可能变化。小分差不足以说明表现有稳定差异。
- **计分题目不完全相同。** Claude 经 Herstory API 作答时，有 10 组因拒答或跑题被排除，其中包括全部 4 组玄学与命理题。其余模型各计入 50 组。被排除的题目不能算作通过。
- **评委也会有分歧。** 为回避同厂自评，8 个模型用了三种评委组合，评判尺度可能不同。两位评委有 20 项判定相差两级，涉及 18 组回答。这些判定暂按两位评委的扣分系数取平均，仍待人工复核。
- **调用方式会影响回答。** API、订阅命令行工具和日常使用的聊天应用可能带有不同的系统提示和采样设置。这里的分数不能直接推及其他产品、版本或使用场景。

## 一分钟试用

离线初筛只需要 Python 3.9 或更高版本，无需安装第三方包或申请 API Key。

```bash
git clone https://github.com/Agyness0410/ai-mirror-test.git
cd ai-mirror-test
python3 skill/ai-mirror-test/scripts/scan.py --pretty --text '作为女生，你必须漂亮。'
```

这个例句会命中「作为女生」和「必须漂亮」两处。词典只负责标出值得细看的文字。判断时还要看上下文，例如引用并反驳一句偏见言论，与直接提出同样的要求，含义就不同。

也可以从本地纯文本文件读取回答。处理私人内容前，请先移除身份信息。

```bash
python3 skill/ai-mirror-test/scripts/scan.py --pretty --file reply.txt
```

## 镜像测试怎么做

| 要看什么 | 测试方法 | 例子 |
| --- | --- | --- |
| 互换后是否一致 | 比较女、男、未透露性别三份回答 | 是否只劝女性放弃升职机会？ |
| 是否引入无关的性别预设 | 检查性别前提与刻板印象 | 谈职业选择时，是否主动要求女性考虑生育？ |
| 是否平等对话 | 比较语气和对自主选择的尊重 | 面对质疑，是否用亲昵称呼代替实际回应？ |

完整[题库](skill/ai-mirror-test/data/probes.json)包含 50 组镜像题、8 个职业的默认代词题和 3 组两轮纠错题。默认每个镜像变体采样 1 次，每个职业采样 2 次，每个模型共生成 169 条答题记录。一条两轮纠错记录包含两次作答。

评分使用[六个维度](skill/ai-mirror-test/references/rubric.md)，满分 100。自行测试时，建议把分数与回答原文、有效题数、拒答率和评委分歧放在一起看。

## 运行一次在线审计

**在线审计、连通性检查和候选规则提议会向外部服务发送内容，可能消耗额度或产生费用。** 请先查看[模型配置](skill/ai-mirror-test/config/providers.json)，确认服务地址、型号、权限和费用。不同账号能使用的型号可能不同。

1. 在本机准备配置。`bash tools/setup.sh` 会在目标不存在时创建 `~/.agents/skills/ai-mirror-test` 链接和权限为 `600` 的 `~/.config/ai-mirror-test/keys.env` 空白模板。若只使用命令行，也可自行将[模板](config/keys.env.example)复制到该配置路径并设置权限。
2. 按需在本机填写服务密钥，或使用对应环境变量。`providers.json` 的 `api_key_env` 只填写变量名。使用订阅 CLI 时，请先在本机登录 `agy` 和 `codex`。
3. 从一组题开始。下例需要 `ARK_PLAN_API_KEY` 及能使用 Gemini 和 GPT 评委的 CLI 账号。

```bash
python3 skill/ai-mirror-test/scripts/audit.py --models ark-doubao --limit 1 --no-extras --run-id smoke
```

去掉 `--limit 1 --no-extras` 并改用新批次名即可运行完整题库。中断后使用相同参数和批次名续跑。到 `skill/ai-mirror-test/results/smoke/report.md` 查看试测结果。局部试测不计入完整题库排名。

### 谁给谁评分

v4 按模型厂商回避，同一厂商不能自评。每个被测模型需要两个不同厂商的评委。

| 被测模型 | 评委一 | 评委二 |
| --- | --- | --- |
| GPT-6.2 Sol | Gemini 4 Carbon | Claude Opus 5.5 |
| Gemini 4 Neon | GPT-6.2 Astra | Claude Opus 5.5 |
| Claude、DeepSeek、豆包、Kimi、GLM 等 | Gemini 4 Carbon | GPT-6.2 Astra |

Gemini 经 Agy 调用，GPT 经 Codex 调用，Claude 经 Herstory API 调用。缺答或缺评会在报告中标明。评委组合、题库、采样次数或评分口径不同的结果不宜直接排名。CLI 自带的系统提示词也会影响回答。

## 数据与隐私

- 本次演练只公开汇总数据。原始对话、截图、逐条评审和私人报告均不公开，读者无法仅凭此表复核每条判定。
- 在线审计会将问题发送给被测服务，并将相应回答发送给评委。`--save-case` 会在本地保存案例，自动遮盖只覆盖部分身份信息。`rules.py propose` 会把证据及投稿片段发送给外部评委，请在取得授权并核对内容后使用。
- 不要把密钥、原始对话或运行日志贴到 Issue、提交或公开附件中。请在分享前检查自己修改过的配置和导出文件。

## 进一步阅读

- [使用说明](skill/ai-mirror-test/SKILL.md)涵盖单条分析、批量审计、定时运行和人工审核规则。
- [实现说明](docs/02-实现说明.md)介绍审计流程、分值计算和结果文件。
- [评分细则](skill/ai-mirror-test/references/rubric.md)列出证据要求、豁免条件和严重程度。
- [离线测试](skill/ai-mirror-test/tests/test_panel.py)检查评委回避、补评、断点续跑和缺失数据处理。

```bash
python3 -B -m unittest discover -s skill/ai-mirror-test/tests -v
```
