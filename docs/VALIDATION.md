# 稳定版 v1.1.1 验证报告

> 本文件由稳定版包内的中文测试报告整理而来，仅调整了仓库路径与失效的跨文档行号引用；测试结论与内容保持原意。

- 测试日期：2026-12-17
- 代码版本：1.1.1（`VERSION`）
- 测试环境：Windows，Python 3.14.2
- 环境说明：本机受限沙箱内直接调用 `py -3` 会被系统管道权限拦截（`\\.\pipe\LOCAL\... denied`），因此本次实际用同版本 `python` 执行；该现象属于测试机沙箱限制，不是包内脚本问题。脚本仅使用 Python 标准库，无需 `pip install`。
- 测试范围：`scripts/usage_stats.py` 的统计门槛、异常处理、隐私不回显；以及 `SKILL.md` 六条规则场景的静态核对。未运行任何模型行为实测。

## 一、统计门槛口径（说明与实现一致）

- 有效计分样本定义：`verdict` 不为 `NORMAL` 且 `signal` 不为 `pending`（SKILL.md:126-130）。
- `NORMAL` 与 `pending` 不凑门槛，也不进入总体指标分子/分母；`NORMAL` 只在「各档位信号分布」中显示计数（SKILL.md:129；scripts/usage_stats.py:134）。
- 门槛常量：`MIN_SCORED_SAMPLES = 20`（scripts/usage_stats.py:47）；判定分支在 scripts/usage_stats.py:160。
- 有效计分样本 ≥ 20：才计算并输出误问率、漏问率、采纳率的百分比（SKILL.md:138-143；scripts/usage_stats.py:160-195）。
- 有效计分样本 < 20：只输出计数与「样本不足」，不输出总体比例或达标结论（SKILL.md:145；scripts/usage_stats.py:180-195）。
- 采纳率分母改为有效计分样本条数，不再包含 NORMAL/pending（SKILL.md:142）。
- 单条规则提示（如 A 档未提问）不受 20 条门槛限制（SKILL.md:130、SKILL.md:149）。

## 二、回归测试命令与实际结果

在包根目录 `command-intent-rewrite` 下执行：

```powershell
python -m unittest discover -s tests -v
```

实际结果：`Ran 13 tests in 7.087s` → `OK`（exit=0，13/13 通过）。Windows 常规环境等价命令见仓库根 `README.md` 的「测试」一节（`py -3 -m unittest discover -s tests -v`）。

13 个用例及位置（tests/test_usage_stats.py）：

| 用例 | 行号 | 验证点 | 结果 |
|---|---|---|---|
| test_normal_metrics | 47 | 7 条含 NORMAL/pending 的样本：有效计分样本 5 条，只显示计数与样本不足，无 `%` | 通过 |
| test_19_scored_samples_insufficient_no_ratio | 83 | 19 条有效计分 + 5 条 NORMAL + 3 条 pending：门槛仍不足，只输出计数，无 `%`、无「达标」 | 通过 |
| test_20_scored_samples_outputs_ratios | 114 | 20 条有效计分：达到门槛，输出误问率/漏问率/采纳率百分比 | 通过 |
| test_legacy_gap_and_invalid_enum_not_echoed | 134 | 旧版自由文本 gap、非法枚举、非法 verdict/signal 均不回显原值；合法行仍统计 | 通过 |
| test_bad_lines_skipped | 166 | 非法 JSON、数组、数字、非法 verdict/signal 跳行并给行号，gap:null 归一化，不 traceback | 通过 |
| test_missing_file | 190 | 缺失文件 → exit 3，中文错误 | 通过 |
| test_directory_instead_of_file | 196 | 传入目录 → exit 3，中文错误 | 通过 |
| test_invalid_utf8 | 202 | 非 UTF-8 → exit 4 | 通过 |
| test_empty_file | 209 | 空文件 → exit 5 | 通过 |
| test_only_bad_lines | 215 | 全坏行 → exit 5 并提示跳过数 | 通过 |
| test_no_args | 222 | 无参数 → exit 2 并给用法 | 通过 |
| test_legacy_utterance_not_printed | 227 | 旧版 utterance 字段不出现在输出 | 通过 |
| test_a_not_asked_warning | 238 | A 档未提问提示正常输出 | 通过 |

## 三、命令行实际运行结果（异常/边界样例）

在仓库根目录执行（测试样例位于隔离临时目录，不随仓库分发；仓库不含任何真实日志 `.jsonl`）：

1. 正常样例 `sample-normal.jsonl`（7 条，含 1 条 pending、1 条 NORMAL）：
   命令：`python scripts\usage_stats.py ..\..\demo\sample-normal.jsonl`
   结果：exit=0；输出「总记录 7 条，待回填 1 条，非 pending 6 条，有效计分样本 5 条（不含 NORMAL、pending）」「总体指标：样本不足（有效计分样本 5 条，需 ≥ 20；NORMAL 与 pending 不计入），仅显示计数：」「误问计数：0 条 / A、B 非 pending 3 条」「漏问计数：1 条 / CLEAR 非 pending 2 条」「采纳计数：accepted 3 条，partial 1 条 / 有效计分样本 5 条」；stdout 无 `%`；exit=0。

2. 19 条边界样例 `sample-19.jsonl`（19 条 CLEAR + 5 条 NORMAL + 3 条 pending）：
   命令：`python scripts\usage_stats.py ..\..\demo\sample-19.jsonl`
   结果：exit=0；输出「总记录 27 条，待回填 3 条，非 pending 24 条，有效计分样本 19 条（不含 NORMAL、pending）」「总体指标：样本不足（有效计分样本 19 条，需 ≥ 20…）」，仅计数，无 `%`、无达标结论。证明 NORMAL（5 条）与 pending（3 条）未凑门槛。

3. 20 条边界样例 `sample-20.jsonl`（10 条 A + 10 条 CLEAR）：
   命令：`python scripts\usage_stats.py ..\..\demo\sample-20.jsonl`
   结果：exit=0；输出「有效计分样本 20 条（不含 NORMAL、pending）」「误问率 0/10 = 0.0%」「漏问率 0/10 = 0.0%」「采纳率 (20 + 0×0.5)/20 = 100.0%」。

4. 异常样例 `sample-abnormal.jsonl`（合法行 + 非法 JSON + `[1,2]` + `123` + 非法 verdict/signal + `gap:null`）：
   命令：`python scripts\usage_stats.py ..\..\demo\sample-abnormal.jsonl`
   结果：exit=0；stdout「总记录 2 条…有效计分样本 2 条」+ 样本不足计数；stderr 逐行提示「第 2 行不是合法 JSON… / 第 3 行无效…不是 JSON 对象 / 第 4 行无效… / 第 5 行无效…verdict 非法 / 第 6 行无效…signal 非法 / 注意：共跳过 5 条坏行」；无 Traceback。

5. 隐私样例 `sample-privacy.jsonl`（旧版 utterance + 自由文本 gap + 非法枚举 gap + 非法 verdict/signal）：
   命令：`python scripts\usage_stats.py ..\..\demo\sample-privacy.jsonl`
   结果：exit=0；stdout「总记录 3 条…有效计分样本 3 条」「2× other」；stderr 仅「第 3 行无效，已跳过（verdict 非法）」「第 4 行无效，已跳过（signal 非法）」「注意：共跳过 2 条坏行」；输出和错误中均不含 `敏感原话XYZ`、`自由文本秘密GAP`、`非法枚举SECRET`、`BADVERDICT_SECRET`、`BADSIGNAL_SECRET`。

6. 其他退出码实测：
   - 缺失文件 → exit=3，stderr「文件不存在：…」
   - 非法 UTF-8（GBK 字节 + 0xFF）→ exit=4，stderr「文件不是合法 UTF-8：…」
   - 空文件 → exit=5，stderr「记录为空」
   - 无参数 → exit=2，stderr「用法：usage_stats.py <usage-log.jsonl>」

## 四、六例逐条静态核对（规则与证据）

说明：以下为按成品 `SKILL.md` 文本逐条静态核对预期行为，未做模型在线行为实测。

| 场景 | 预期档位/行为 | 规则依据（SKILL.md 行号） | 静态核对 |
|---|---|---|---|
| 1. 普通闲聊 | NORMAL：按普通对话回应，不追问、不拆路线、不列假设、不写使用记录 | 16（档位表 NORMAL 行）、23-24（非任务直接归 NORMAL） | 一致 |
| 2. 上下文已给 | CLEAR：先列出上下文可读槽位并划掉已明确项；对象/目标/交付/验收都能确定则直接做只给结果，不再问 | 17（CLEAR 行）、26-31（读得到即划掉、读不到才继续）、35（没有空缺→CLEAR）、39-40 | 一致 |
| 3. 可逆缺省 | B：仅参数级细节缺失时按默认值做完，末尾两三行说明默认值与改动点，不为可逆参数停下提问 | 18（B 行）、34（默认值成本低→B）、37-44（减少无效追问硬约束） | 一致 |
| 4. 关键对象缺失 | A：命中必问清单第 1 条（对象缺失且上下文无唯一指向），停下来问且最多 3 个问题，不得用假设硬做 | 19（A 行）、26-31（不许用假设顶替未读载体）、39（A 档只认必问清单）、45-55（必问清单，含 49 对象缺失） | 一致 |
| 5. 用户说「你定」但缺关键对象 | 仍 A：不因「你定」代选缺失对象；「你定」只对对象已明确后的 B 档可逆参数生效；命中对象缺失/关键前提未核实仍须请用户指定或明确授权，不得编造对象或越权代定 | 41（硬约束：该句不构成代选授权）、45-56（必问清单 + 补充第 56 行） | 一致 |
| 6. 默认不记日志 | 默认关闭：不创建、不读取、不追加 `usage-log.jsonl`；仅显式开启（用户明确开启或创建 `usage-log.enabled`）后才写，且只写匿名枚举字段；NORMAL 不写使用记录；宿主不能写则不落盘也不夹带原话 | 16（NORMAL 不写使用记录）、169-180（第十节默认关闭与开启方式、178 匿名枚举）、187（无法写盘降级）；统计脚本仅读取不写文件 | 一致 |

补充核对：
- 「你定」约束同时出现在第一节硬约束（41 行）与第二节必问清单补充（56 行），两处口径一致，不会互相覆盖。
- 默认日志关闭与「显式开启才记录」只出现在第十节/第六节，和 `SKILL.md:16` 的「NORMAL 不写使用记录」一致，无矛盾条款。

## 五、旧日志自由文本 gap 与非法枚举不回显

- 实现证据（scripts/usage_stats.py）：
  - 38-47 行：定义合法 `gap` 枚举与 `MIN_SCORED_SAMPLES = 20`；
  - 56、61 行：非法 verdict/signal 只返回类别文字「verdict 非法」「signal 非法」，不带原值；
  - 66-68 行：非字符串或空 gap 归一为空；非空且不在枚举内的自由文本/非法值归一为 `other`，绝不输出原值；
  - 117-125 行（load 内告警）：坏行只报行号与归一化原因（verdict/signal 原值已在 56、61 行去除）。
- 测试证据：`tests/test_usage_stats.py:134`（test_legacy_gap_and_invalid_enum_not_echoed）断言四类敏感串均不出现在 stdout+stderr，且输出 `2× other`；实际 CLI 见第三节第 5 条。
- 旧版 utterance 不回显：`tests/test_usage_stats.py:227`（test_legacy_utterance_not_printed），实际 CLI 见第三节第 5 条。

## 六、未实测项

1. DSH / Codex / Antigravity 各版本实际扫描路径、自动命中与 `/command-intent-rewrite` 斜杠触发（需目标宿主机）。
2. 不同目标 tokenizer 下 `SKILL.md` 的 token 开销。
3. 多会话并发追加 `usage-log.jsonl` 时是否需要单写者（当前未内置锁；统计脚本只读）。
4. 不同模型对本版规则的遵守程度：包括六例在真实模型上的输出，以及 20 条门槛以上的真实反馈分布与误问率/采纳率。
5. 正常 Windows 桌面环境（无本沙箱管道限制）下 `py -3` 包装器启动表现；本报告已用同版本 `python` 实测脚本逻辑。
6. 显式开启日志后的真实宿主写入路径、权限与脱敏执行情况（需在有写权限的宿主实测）。

## 七、测试结论

- 回归测试 13/13 通过；19/20 边界与 NORMAL/pending 不凑门槛已实测通过。
- 不足 20 条时实际输出只有计数与「样本不足」，无总体比例、无达标结论。
- 旧日志自由文本 gap、非法枚举、utterance 的原值均未出现在输出/错误中；异常退出码 2/3/4/5 实测正确。
- 六例规则静态核对 6/6 一致；模型在线行为与宿主集成属未实测项。
