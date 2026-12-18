# cmd-intent

> 技能名：`command-intent-rewrite`

一个提示词层的「命令意图还原」技能：让 AI 在动手前先判断**用户指令的信息够不够执行**——够就直接做，缺关键信息就问，有歧义就给用户可选路线。它不是软件插件，不需要编译，核心只有一份 `SKILL.md`。

- 当前仓库版本：稳定版 **v1.1.1**（`VERSION`）
- 技能名（保持不变）：`command-intent-rewrite`
- 核心文件：[SKILL.md](SKILL.md)
- 版本变更：[CHANGELOG.md](CHANGELOG.md)
- 研发历程：[docs/EVOLUTION.md](docs/EVOLUTION.md)
- v1.1.1 验证记录：[docs/VALIDATION.md](docs/VALIDATION.md)

> **版本状态**：本仓库源码与测试来自已验证的稳定版 v1.1.1。后续 1.2.0 仍在研发与验收中，**尚未发布，也不在本仓库当前源码中**；其问题、决策与验证历程见 [docs/EVOLUTION.md](docs/EVOLUTION.md)。

## 一、用途

适合处理这类指令：

- 含糊、多解、缺少验收标准的任务（例如「帮我优化一下那份材料」却没说对象）；
- 需要先确认对象、目标、交付形态或范围，避免做错方向返工；
- 需要区分「是在问怎么执行」还是「只是普通聊天/陈述/承诺」。

它负责的是**结构化判断与输出契约**，不替用户做产品决策，也不承诺提升模型的事实能力。

## 二、四档决策

技能把每次输入判为四档之一，按顺序判断、命中即停：

| 档位 | 含义 | 行为 |
|---|---|---|
| `NORMAL` | 不是可执行任务：陈述事实、表达判断、作出承诺、告知规则、社交话术 | 按普通对话回应；不追问、不拆路线、不列假设、不写使用记录 |
| `CLEAR` | 是可执行任务，且对象、目标、交付形态、验收都能从当前上下文确定 | 直接做，只给结果 |
| `B` | 任务明确，只缺参数级细节（格式、篇幅、精度、顺序、风格等可低成本回改项） | 先按默认值做完，末尾两三行说明默认值与改动点 |
| `A` | 缺对象级信息，或不同解读会导致换栈、换形态、返工翻倍 | 停下来问，最多 3 个问题，给出路线/建议后再做 |

关键约束：

- A 档只认「必问清单」（对象缺失、高代价的交付形态/范围缺失、关键前提未核实等），清单之外的空缺归 B 档或 CLEAR，避免为参数反复追问。
- 用户说「随便/你定/按你建议」只对 B 档可逆参数生效；对象或关键前提缺失时仍须请用户指定或明确授权，不得代选或编造。
- 上下文、附件里读得到的内容先读取划掉，不重复追问已知信息。
- 详细规则、输出模板、评分口径见 [SKILL.md](SKILL.md)。

## 三、示例（均为合成示例，非真实用户记录）

1. **普通闲聊 → NORMAL**
   - 输入：`今天天气不错，辛苦了。`
   - 期望：自然寒暄回应，不追问、不列路线、不套档位模板。

2. **对象缺失 → A**
   - 输入：`帮我优化一下那份材料。`（当前上下文没有附件、路径或可唯一指向的资料）
   - 期望：指出缺的是「哪份材料」，请用户给文件/路径/原文，或给出可选处理路线；不得自行猜一份开始改。

3. **上下文已给 → CLEAR**
   - 上文已给：`把「……这份合成摘要」改成 3 条要点，每条不超过 20 字`
   - 下一句：`就按这个做。`
   - 期望：直接产出 3 条要点，不再追问格式与对象。

4. **只缺可逆参数 → B**
   - 输入：`把这段合成纪要整理成周报。`（纪要已附，格式/篇幅未指定）
   - 期望：按默认格式完成，末尾说明默认值（结构、篇幅、语气）以及修改入口。

## 四、安装与触发

本技能是「放一个目录」的接入方式，放置后无构建、无第三方依赖。

### DeepSeek Harness（DSH）

项目级（优先）：

```text
<项目根>/.dsh/skills/command-intent-rewrite/SKILL.md
```

用户级：

```text
<DSH_HOME>/skills/command-intent-rewrite/SKILL.md
```

- 触发：模型按 `description` 自动命中，或用 `/command-intent-rewrite` 显式触发。
- 不要用 `dsh plugin add` 安装；它不是插件。

### Codex

将技能目录放到 Codex 的用户级技能扫描目录：

```text
~/.codex/skills/command-intent-rewrite/SKILL.md
```

（Windows 下为 `%USERPROFILE%\.codex\skills\command-intent-rewrite\SKILL.md`；也可放在项目/仓库的技能目录，具体以目标 Codex 版本文档为准。）

- 可选：在 `~/.codex/AGENTS.md` 加一行指针，提示需要时读取该 `SKILL.md`。
- 触发：模型按 `description` 自动命中；或在消息中用 `$command-intent-rewrite` 显式调用（不同 Codex 版本入口可能不同，以实际版本为准）。

### 其他宿主

任何支持 `SKILL.md` 目录 bundle 的宿主可复用同一份正文；本仓库只在 DSH 与 Codex 上做过下述验证，其他宿主未实测。

## 五、测试

测试仅使用 Python 标准库，无需 `pip install`。在仓库根目录执行：

```powershell
# Windows（py 或 python 均可）
python -m unittest discover -s tests -v
```

macOS / Linux：

```bash
python3 -m unittest discover -s tests -v
```

当前稳定版回归测试 `tests/test_usage_stats.py` 共 13 个用例，覆盖：统计门槛（19/20 边界、NORMAL/pending 不凑门槛、样本不足只出计数）、坏行/非对象 JSON、gap 空值、旧版自由文本与非法枚举不回显、A 档未提问提示、缺文件/传入目录/非法 UTF-8/空文件/无参数退出码。实际运行结果见 [docs/VALIDATION.md](docs/VALIDATION.md)。

统计脚本（仅在用户显式开启使用记录后才需要）：

```powershell
# Windows
py -3 scripts\usage_stats.py usage-log.jsonl
```

macOS / Linux：

```bash
python3 scripts/usage_stats.py usage-log.jsonl
```

退出码：0 正常、2 参数错误、3 文件不存在/目录/不可读、4 非 UTF-8、5 空文件或无有效记录。

### 宿主验证状态（如实记录）

| 验证项 | 状态 | 证据/限制 |
|---|---|---|
| Codex 实际宿主 | **已实测** | 在临时空目录用 Codex CLI 验证：自然提示自动命中（会话事件读到已安装 `SKILL.md` 与版本 1.1.1）、显式调用、普通闲聊阴性对照，均通过 |
| Orca DSH 账号模式 | **行为已验证（部分证据受限）** | 通过 Orca 受支持的独立新聊天入口：自然提示出现实际 `tool skill: completed` 事件，显式 `/command-intent-rewrite` 回答符合规则，闲聊不触发；但 Orca 的 `agent read` 不暴露显式斜杠注入的技能路径/版本参数，路径级证据不可见 |
| 独立 DSH CLI | **未验证（环境阻塞）** | 本机独立 `dsh --profile headless` 缺 provider 凭证，返回 `MISSING_CREDENTIAL`，未运行模型；未从 Orca 读取/转用凭证 |
| Antigravity / 其他模型 | **未实测** | 仅保证提示词文本可复用，不宣称已在其他宿主验证 |

## 六、隐私与数据

- **日志默认关闭**：安装后不创建、不读取、不追加 `usage-log.jsonl`；技能正常判定与输出不依赖日志。
- **显式开启**才记录，且只记录匿名枚举指标（日期、档位、是否追问、问题数、反馈信号、偏差代码）；不记录用户原话、人名、业务编号、文件路径或自由文本偏差描述。
- 用户可通过删除 `usage-log.enabled` 与 `usage-log.jsonl` 随时关闭和清理；卸载前建议一并删除。
- 统计脚本只读输入文件，不联网、不写文件；旧版日志里的 `utterance` 等自由文本字段会被忽略且不回显，旧版自由文本 `gap`/非法枚举归一化、不回显原值。
- 本仓库不包含真实使用日志、原始会话、截图或用户标识；README 中示例均为合成示例。

## 七、限制

- 这是提示词层规则，没有训练或强制拦截；模型是否遵守、自动触发是否命中受宿主与模型影响，需以实际环境测试为准。
- 总体统计指标需要**有效计分样本 ≥ 20**（`verdict≠NORMAL` 且 `signal≠pending`）才输出比例；不足 20 条只显示计数与「样本不足」，不输出总体比例或达标结论。
- 自动触发依赖宿主/模型对 `description` 的匹配；对个别自然表述可能不命中，必要时使用显式调用。
- 多会话并发追加同一个 `usage-log.jsonl` 未内置锁（统计脚本本身只读）。
- 未在 Antigravity、其他模型或真实长篇业务数据上验证。
- 许可证：Apache License 2.0，详见仓库根 [LICENSE](LICENSE)。

## 八、仓库结构

```text
.
├── README.md                  # 本文件
├── LICENSE                    # Apache License 2.0（沿用仓库原有文件）
├── CHANGELOG.md               # 版本变更
├── SKILL.md                   # 核心提示词（稳定版 v1.1.1）
├── VERSION                    # 1.1.1
├── scripts/
│   └── usage_stats.py         # 只读统计脚本（标准库）
├── tests/
│   └── test_usage_stats.py    # 回归测试（unittest）
└── docs/
    ├── EVOLUTION.md           # 版本演进：问题 / 决策 / 验证（含 1.2.0 研发中说明）
    └── VALIDATION.md          # 稳定版 v1.1.1 验证报告
```
