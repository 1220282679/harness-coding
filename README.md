# harness-coding

**简体中文** · [English](README.en.md)

**让编程 Agent 根据项目现状拆解需求、执行任务，并用实际验证结果说明交付状态。**

harness-coding 是一套可安装到 Agent 宿主的 Skill。它会读取已有项目规则、需求文档、设计方案和接口契约，结合当前代码判断工作范围。简单修改可以直接处理，复杂变更可以保存规格、计划和任务，供后续会话继续执行。

[下载 v3.1.0](https://github.com/1220282679/harness-coding/releases/tag/v3.1.0) · [使用入口](SKILL.md) · [行为评估](evals/README.md) · [版本记录](CHANGELOG.md) · [MIT 许可](LICENSE)

## 快速开始

运行脚本需要 Python 3.11 或更高版本，仅依赖标准库。宿主负责读取 Skill、操作文件和执行命令。

1. 从发布页下载 `harness-coding-v3.1.0.zip` 并解压。
2. 将 `harness-coding` 目录复制或链接到宿主的技能目录。以项目级安装为例，确认入口位于 `.agents/skills/harness-coding/SKILL.md`。
3. 在目标项目中开启新会话，输入下面的请求。

> 使用 harness-coding 分析这个项目。说明主要模块、现有测试和验证命令。只做分析，不修改文件。

也可以从源码构建。在本仓库根目录运行以下命令，然后安装生成的 `dist/harness-coding/`。

```bash
python scripts/build-dist.py
python scripts/build-dist.py --check
```

第一条命令生成安装目录和可复现的 ZIP。第二条命令只读核对两者与源码是否一致。

### 安装位置

下表列出常见目录，具体以宿主配置为准。项目级安装适合在单个仓库试用，用户级安装适合跨项目复用。

| 宿主或约定 | 项目级目录 | 用户级目录 |
| --- | --- | --- |
| 共享技能目录 | `.agents/skills/` | `~/.agents/skills/` |
| Codex | `.codex/skills/` | `~/.codex/skills/` |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| OpenCode | `.opencode/skills/` | `~/.opencode/skills/` |
| WorkBuddy | `.workbuddy/skills/` | `~/.workbuddy/skills/` |

文件访问和命令审批由宿主管理。配置权限时请使用实际安装路径。`--run-gate` 会执行项目任务中登记的命令，运行前应核对命令内容和执行范围。

## 可以怎样使用

| 场景 | 可以直接发给 Agent 的请求 |
| --- | --- |
| 接手已有项目 | 梳理订单模块的数据流，指出关键文件和现有测试覆盖的行为。 |
| 拆解已有需求 | 对照 PRD 和 OpenAPI 拆解订单查询任务，列出冲突和待确认项，先保存计划。 |
| 修复缺陷 | 重复提交订单会产生两条记录。先写出能复现问题的测试，再修复并复跑。 |
| 记录架构决策 | 比较两种缓存失效方案，确认选型后保存 ADR 和实施计划。 |
| 跨会话继续 | 继续处理 `specs/order-search/`，检查上次进度，执行下一项任务及其验证。 |
| 交付评审 | 检查验收条件、测试证据和未解决的评审意见，判断是否可以关闭。 |

只读分析可以直接给出结论。若需要维护项目级 `AGENTS.md`，可明确要求 Agent 将已核实的构建命令、测试入口和长期约束写入其中，并保留已有规则。单次需求的进度记录在对应任务目录中。详见[项目上下文规则](references/project-context.md)。

## 如何选择工作流程

Agent 优先复用宿主提供的材料和已有任务。新需求按范围与追踪需要选择记录方式，后续会话根据 `specs/<需求标识>/` 中的文件推导当前阶段。

| 方式 | 适用情况 | 保存内容 |
| --- | --- | --- |
| 直接处理 | 咨询、简单修改、只需结论的审查 | 按需直接回复或修改目标文件 |
| Standard | 单一目标、需要记录任务和验证结果 | `intent.md`，包含意图、命令、任务和评审 |
| Full | 多项验收条件、跨模块设计、需要独立评审 | `spec.md`、`plan.md`、`tasks.md`，按需附加决策记录和验证日志 |

例如，订单查询新增筛选条件时，Agent 会先核对已有接口定义和空结果行为。如果需要变更公共契约，可在 Full 规格中声明 CDD，登记契约检查命令，再把每项验收条件关联到实施任务。

### 工程方法

规格驱动开发（SDD）是基础。Full 规格可通过 `Method:` 组合以下方法，具体规则见[工程方法说明](references/methods.md)。

| 方法 | 用途 |
| --- | --- |
| BDD · 行为驱动开发 | 用 Given / When / Then 描述业务场景和边界条件 |
| CDD · 契约驱动开发 | 关联接口契约，验证实现与契约的一致性 |
| TDD · 测试驱动开发 | 记录测试先失败、修复后通过的过程 |
| ADR · 架构决策记录 | 保存决策背景、备选方案、取舍及影响 |

### 提示词与任务恢复

[SKILL.md](SKILL.md) 定义核心规则。[流程配置](references/flow.toml) 将阶段绑定到[提示词](references/prompts/)。继续已有任务时，Agent 先用 `--flow` 读取阶段和阻断项，再加载对应指令。执行前按[任务模板](references/prompts/task.template.md) 说明任务、涉及文件、验收条件、约束和验证命令。

## 常用命令

以下示例在目标项目根目录运行，假设 Skill 安装在 `.agents/skills/harness-coding/`，已有需求目录为 `specs/order-search/`。请按实际路径替换。开发本仓库时，可直接使用 `scripts/` 下的同名脚本。

```bash
# 检查规格与任务记录
python .agents/skills/harness-coding/scripts/artifact-check.py specs/order-search/

# 查看当前阶段、下一项任务及阻断原因
python .agents/skills/harness-coding/scripts/artifact-check.py --flow specs/order-search/
python .agents/skills/harness-coding/scripts/artifact-check.py --next specs/order-search/

# 判断是否满足交付条件，并按需输出报告
python .agents/skills/harness-coding/scripts/artifact-check.py --require-close specs/order-search/
python .agents/skills/harness-coding/scripts/derive-report.py specs/order-search/
```

普通校验允许存在待办任务。`--flow` 和 `--next` 只读取进度。`--require-close` 只有在流程到达 `close` 且没有阻断项时才返回 `0`。未解决的重大评审意见或尚未确认的安全假设会阻止关闭。

### 质量门禁与验证证据

项目在任务行中用 `verify:` 登记测试命令，用 `verify[lint]:` 等字段登记其他检查。执行顺序为静态检查、格式、类型、构建、测试和已声明的契约检查。豁免项需要在 `## Gate Exemptions` 中说明原因和范围。

需要可追溯的验证记录时，在 Full 的 `spec.md` 首个二级标题之前加入以下字段。

```text
Evidence: journal
Quality-Gates: strict
```

执行下列命令会运行 T1 登记的测试，并将结果追加到需求目录中的 `evidence.jsonl`。严格模式要求已勾选任务的测试和其他已登记检查都有匹配的通过记录。

```bash
python .agents/skills/harness-coding/scripts/artifact-check.py --run-gate specs/order-search/ T1 test
```

迁移旧任务时，可先用 `artifact-check.py --migrate specs/ --dry-run` 预览门禁豁免变更，确认后去掉 `--dry-run` 执行。查找其他可用技能时，可用 `find-skill.py "查询词"`。详见[流程与证据规则](references/flow.md)。

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| [SKILL.md](SKILL.md) | Skill 入口和按需加载规则 |
| [references/](references/) | 能力约定、流程配置、工程方法、提示词与文档模板 |
| [scripts/](scripts/) | 三个运行时入口、Python 内核、构建和发布工具 |
| [fixtures/](fixtures/) 与 [tests/](tests/) | 回归样例和单元测试 |
| [evals/](evals/) | 独立会话评估脚本、评分标准和历史结果 |
| [docs/](docs/) | 架构决策与维护计划 |
| `specs/` | 当前项目按需创建的需求目录 |
| `dist/` | 本地构建产物与评估输出 |

安装包包含 `SKILL.md`、`LICENSE`、`references/`、三个运行时入口和 `scripts/hc/` 下的 Python 模块。开发工具和评估材料仅用于维护源码仓库。

## 开发与验证

发布工作流使用 Python 3.12。在仓库根目录执行以下命令，开发依赖版本由 [requirements-dev.txt](requirements-dev.txt) 固定。

```bash
python -m pip install -r requirements-dev.txt
ruff check scripts/ --isolated --target-version py311 --select E,F,W,UP,B,SIM,RUF --line-length 120
ruff format --check scripts/ --isolated --target-version py311 --line-length 120
mypy --strict scripts/
python -m unittest discover -s tests
python scripts/artifact-check.py --fixtures fixtures/
python scripts/artifact-check.py --migrate-fixtures fixtures/migrate/
python scripts/find-skill.py --fixtures fixtures/skills/
python scripts/artifact-check.py --conformance references/
python scripts/build-dist.py
python scripts/build-dist.py --check
```

当 `specs/` 中有需求记录时，额外运行 `python scripts/artifact-check.py specs/`。独立会话的运行方式与结果见[行为评估说明](evals/README.md)。
