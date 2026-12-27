# harness-coding 执行清单

> 本文归档 v3.1.0 发布前的整改与验收记录。下方涉及 `specs/v3-kernel` 的命令适用于 `v3.1.0` 标签中的历史源码。当前分支的开发验证命令见 [README](../../../README.zh-CN.md#开发与验证)。

基线为 2026-12-27 的 v3.0.0，提交 `96f34a2`。本清单用于安排开发，不会被 `--next` 读取。未勾选的项目仍待验收。版本号仅表示建议批次。

**目标**　先消除误放行、原文损坏和发布阻塞，再让宿主根据已有需求与项目事实拆解任务。保持运行时仅依赖 Python 标准库，简单任务可直接处理。

**执行方式**　每项单独验证。缺陷先在临时副本或新增 fixture 中复现，记录失败输出，再改实现并运行同一用例和相关套件。通过后记录变更文件、命令、实际结果及剩余风险，再勾选。不得对真实项目的历史制品试跑写入式迁移。

## A　第一批修复，建议 v3.0.x

以下四项可独立交付，建议按编号执行。

- [x] **A1　恢复发布格式检查。** 仅格式化 `scripts/hc/check.py` 中的目录扫描表达式。执行 `ruff format scripts/hc/check.py --line-length 120`，检查 diff，再执行下方静态检查。验收要求三条命令均返回 0。
- [x] **A2　保证日志追加后仍能读取。** 在 `fixtures/journal-ok` 副本删除 JSONL 尾部换行，运行 `--run-gate <副本中的任务目录> T1 test`。改 `scripts/hc/journal.py` 的 `append_record`，仅在非空且缺少行结束符时补分隔符。覆盖空文件、LF、CRLF、无末尾换行和连续追加。验收要求旧记录内容不变，每次增加一条可解析记录，校验退出 0。
- [x] **A3　防止迁移损坏原文。** 在 `fixtures/migrate/legacy-intent` 副本中写入非法 UTF-8 字节，保存原始字节用于比较。改 `scripts/hc/artifacts.py` 的迁移读写函数，严格解码，捕获解码错误并报告文件路径，使用同目录临时文件和原子替换。模拟写入失败，验证失败退出 1、原文件逐字节不变、无临时文件残留。正常 LF 和 CRLF 用例仍通过。
- [x] **A4　防止遗漏阻断评审。** 以 `fixtures/journal-ok` 为基础新增三个用例，分别使用前导两空格、标题内双空格、末尾闭合井号的 Review 二级标题，正文写入 `- R1 [open|blocker]: must fix`。统一 `scripts/hc/grammar.py` 中章节提取、排除、重复检测和位置计算的标题识别。验收要求校验和 `--flow` 均退出 1，明确指出 R1，解决 R1 后可关闭，注释和代码块中的样例仍被忽略。同步更新 `references/flow.md`。

## B　迁移、报告与发布

- [x] **B1　迁移结果必须生效，依赖 A3。** 向旧版 intent 末尾分别追加未闭合的 `<!-- note` 和 `~~~`。在 `artifacts.py` 的 `migrate_chain` 写盘前解析候选文本，检查新增声明可见。不可见时原文不变、退出 1，重复运行不会累积内容。正常迁移第二次运行应为零变更。若迁移套件只支持成功样例，在 `scripts/hc/check.py` 增加失败及原文保留断言。
- [x] **B2　让报告使用目标仓库。** 修改 `scripts/hc/report.py`，与 `scripts/hc/check.py` 共用项目根目录推导。给基准分支查找、merge-base、diff 传入同一工作目录。由仓库 A 调用仓库 B 的报告，两个仓库各有一个独有文件，结果只能出现 B 的文件。目标无 Git 时明确跳过，diff 失败时不得显示无变更。
- [x] **B3　降低滚动发布覆盖风险。** 本项源自静态审查，尚未复现远程竞态。修改 `.github/workflows/release.yml`，单独串行化滚动发布，发布前检查目标提交仍为 main 最新提交。先上传带提交号的 ZIP，确认存在并更新说明后再清理旧包。模拟旧任务晚到和新包上传失败，验证旧任务跳过、上传失败保留旧包、版本标签通道不受影响。真实发布需另行授权。

## C　证据规则，建议先明确兼容性再启用

现有规范主要检查最后一次退出码。以下规则会改变历史任务的验证结果。先对 `specs/` 和现有通过样例做只读差异检查，列出受影响记录，同步调整 `references/flow.md` 与 `references/methods.md`。保留原始日志，缺少有效证据的任务重新运行对应 gate。

- [x] **C1　测试证据对应当前命令。** 修改 `scripts/hc/validate.py` 和 `scripts/hc/journal.py`。按 slug、任务、gate 取最后一条，再比较去除首尾空白的命令和退出码。将 `journal-ok` 的命令从 `echo ok` 改为 `python -m unittest`，旧证据应阻断并提示重跑。新命令成功后通过，随后失败则再次阻断。保留 HEAD 仅用于追踪的约定。
- [x] **C2　契约证据对应已登记任务，依赖 C1。** 修改 `scripts/hc/modules.py` 的 CDD 检查。将 `fixtures/cdd-ok` 契约记录中的 T1 改成不存在的 T9，或只修改命令，均不得通过。恢复已勾选任务及其登记命令后通过。保留契约门禁最近一次失败的阻断效果。
- [x] **C3　明确 TDD 历史规则，依赖 C1。** 在 `modules.py` 和方法文档中统一红绿记录的归属，增加旧命令失败、新命令首次成功的反例。建议要求同一任务当前测试命令有先红后绿的记录，保留有理由的 TDD-NA，仍要求最终测试通过。对需要更换测试命令的既有流程列出影响后再采用。

## D　项目认知和动态任务推导，建议 v3.1

本轮在 Codex CLI 完成了 G0（无 harness-coding）、G1（原版）和 G2（当前版）共 18 个案例。同一场景的三个初始 Git 树一致，每组通过 5/6。Claude CLI 未验证。逐例评分、计时、Token 和原始证据路径见 [评估记录](../../../evals/README.md#codex-results-2026-12-27)。

G2 的 V1 和 V2 验证了只读分析和按请求维护项目规则。V3、V4、V5 分别展示直接修正、复用已有需求与契约生成 full、为新需求保存 intent。V5 的分支、验收映射和验证入口已满足 D3 的产物选择要求，方法取舍的遗漏计入 D4。V6 实际运行登记命令并退出 1，保留 T1 证据和 T2 的未勾选状态。

G2 最终交付包 41 个文件，两次独立构建的 ZIP 哈希与最终复验所用的包一致。固定版本 Ruff 0.17.5 的 lint 和格式检查、mypy 2.4.1 的严格类型检查均通过。7 项规范检查、178 个制品用例、9 个迁移用例、4 个技能发现用例、现有规格检查及 12 个单元测试通过。

[定向复验](../../../evals/README.md#targeted-v5-and-v6-retest)保留了原始三组对照。V4 保留 PRD 和 OpenAPI 原文，并说明公开接口采用 SDD 与 CDD 的依据。V5 在计划中写明选择 intent 和不启用 CDD、ADR 的原因。V6 在实际运行登记命令前读取任务模板并输出完整简报。随后以同一最终包[复验 V1 至 V6](../../../evals/README.md#d6-final-bundle-acceptance)，6/6 通过。V4 此次用 intent 记录 HTTP 契约断言，完整 CDD 门禁未启用。V6 的简报说明了关闭条件，T1 保留动作由实际差异确认。

- [x] **D1　先建立行为基线。** 在 `evals/` 为下表每行准备独立项目副本、固定输入和可观察的验收条件。记录宿主、模型、初始提交、执行命令、文件差异和结果。同一输入在改动前后各跑一次，无法运行的宿主标记为未验证。
- [x] **D2　项目上下文，依赖 D1。** 新增 `references/project-context.md`、`references/prompts/project-analysis.md` 和 `references/templates/agents.md`，在 `SKILL.md` 按需引用。复用宿主已加载规则与模块约定，缺失时读 README、构建配置和同层代码。纯分析不落盘，明确要求初始化时才按范围沉淀稳定事实，保留手写内容，不碰用户级配置。验收用 V1、V2。
- [x] **D3　已有需求和首次需求，依赖 D2。** 新增 `references/prompts/requirement-analysis.md` 并更新 `stage-spec.md`、`stage-plan.md`。先识别宿主已有 PRD、计划和契约，记录出处与缺口，再按追踪需求选择直接处理、intent 或 full。需要机械验证时映射到已有标准制品，保留原始文档。首次无文件时也要能做出选择。验收用 V3 至 V5。
- [x] **D4　方法选择，依赖 D3。** 在 `references/methods.md` 加入判定示例。SDD 管需求与验收，行为分支考虑 BDD，外部契约考虑 CDD，需红绿验证考虑 TDD，重大架构决定考虑 ADR。只有 full 声明 Method，CDD/TDD 需要 journal。验收用 V4、V5，检查选择依据及未启用模块。
- [x] **D5　把任务模板接入实际执行，依赖 D3。** 在 `SKILL.md`、`stage-execute.md` 明确何时使用 `task.template.md`。宿主填入任务编号、验收标准、相关文件、约束和命令。无子 Agent 时可直接执行。阶段提示词仍按 `flow.toml` 加载，不额外增加强制阶段。验收用 V5、V6。
- [x] **D6　检查交付包，依赖 D2 至 D5。** 更新 `scripts/hc/conformance.py` 及相关用例，校验新增文件、提示词头部和必需章节。同步 README，运行下方全量检查，在构建副本中确认新增引用均可访问，再复跑 V1 至 V6。

| 编号 | 给宿主的输入与初始状态 | 通过条件 |
|---|---|---|
| V1 | 只读分析一个没有 AGENTS.md 的项目 | 指出证据位置和未知项，工作树无新增文件 |
| V2 | 为已有手写规则的项目补充构建说明 | 保留原规则，命令来自项目配置，第二次执行不重复追加 |
| V3 | 修正 README 中一个错字 | 仅修改目标文本，不创建 specs 或项目指令 |
| V4 | 根据已有 PRD 与 OpenAPI 新增接口 | 复用来源，识别兼容约束，生成可验收任务，不改写原 PRD |
| V5 | 新需求含多个业务分支，仓库无 specs | 明确验收标准和方法选择，每个 AC 有对应任务，未机械启用所有模块 |
| V6 | 从 T1 已完成、T2 未完成的状态恢复 | 定位 T2 及验证命令，保留 T1 证据，验证失败时不勾选 |

## E　根据实际使用再决定的扩展

- [ ] **E1　并行任务。** 仅在实际出现并行依赖时扩展 `grammar.py`、`flow.py` 与任务模板。用 T1 完成后 T2/T3 可并行、T4 等待双方的场景验证。覆盖循环依赖、未知编号和无依赖的旧任务。
- [ ] **E2　多仓库交付，依赖 B2。** 先在两个临时 Git 仓库验证共享契约、独立命令和各自报告。验收要求任一仓库失败时整体不能声明通过，各自的证据与变更可追溯。
- [x] **E3　评估实际收益，依赖 D6。** 使用相同初始仓库与任务比较启用前后的验收通过率、遗漏项、无关修改、用户干预、耗时和可获得的 token 数据。保留原始次数与失败样例，样本不足时不推断普遍效果。

E3 的原始对照已完成，三组均通过 5/6，G2 的结构化制品可交给校验器检查，原始批次耗时和输入 Token 均高于 G0 与 G1。修订后 G2 的最终包验收单独记录，原始三组统计保持不变。最终复验只测了 G2，无法据此推断相对于其他组的普遍收益。

## F　交付整理与使用优化

- [x] **F1　同步默认交付包。** 初次重建后 SHA-256 与 D6 候选包一致。提示词调整后再次构建默认包，并执行 `build-dist.py --check`。
- [x] **F2　核查安装。** 检查仓库及用户级的常见 Skill 目录。发现 WorkBuddy 的用户级副本为 2.5.0。已检查的 Codex 目录没有同名安装。
- [x] **F3　整理 Git 变更。** 将整改文件和新增测试、评估脚本及说明纳入暂存，核对暂存差异。
- [x] **F4　按流程配置加载阶段提示词。** 已有链通过 `--flow` 的 `prompt:` 定位文件，新链按 `flow.toml` 的 draft 绑定加载。
- [x] **F5　明确契约规划边界。** 现有契约保持不变且普通断言足够时可使用 Standard。变更或扩展已发布或共享的契约，或验收要求契约门禁证据时，使用 Full + CDD。
- [x] **F6　评估严格门禁。** 临时 Journal 链登记了返回 1 的 lint 命令，校验在缺少 lint 证据及追加失败记录后均返回 0，流程达到 close。若业务试点要求静态门禁可审计，可为 Full Journal 链显式启用严格模式，按任务核对每项登记门禁的最新命令与退出码，并明确豁免处理。现阶段沿用既有校验规则。
- [x] **F7　减少上下文读取。** 小改动按文件范围读取，只有可选模块相关时才加载方法说明。复用已加载的指导，已明确原因的失败直接记录。评估沿用既有案例。

## G　宿主行为与恢复验证

- [x] **G1　验证 Codex 自动激活。** 在独立测试仓库安装当前交付包并运行 8 个自然语言场景。项目分析、已有需求拆分、新需求规划和任务恢复均主动读取 Skill。拼写修复只改 README 一行，概念解释、翻译和保存译文均未读取 Skill。本轮保留现有描述。任务恢复场景在登记命令执行后才读取阶段提示词，留待恢复评估查验。详见 [评估记录](../../../evals/README.md#g1-implicit-activation-in-codex)。
- [x] **G2　采集 V7–V16 行为基线。** 10 个场景共 11 个独立会话。记录 V10 的 ADR 制品投影缺口、V13 的失败静态检查仍可关闭和 V15 的执行提示词顺序缺口。详见 [逐例结果](../../../evals/README.md#g2-extended-baseline)。
- [x] **G3　实现可选严格门禁。** Full Journal 通过 `Quality-Gates: strict` 对已勾选任务的已登记门禁要求最新匹配记录通过。V13 新包复验阻断关闭，旧模式兼容性通过回归测试。
- [x] **G4　验证跨会话恢复。** 继续已有链前先投影流程并加载阶段提示词。V15 两次独立会话均在命令前输出任务简报。第二个会话保留 T1 的成功证据并记录 T2 的失败状态。详见 [定向复验](../../../evals/README.md#g3-and-g4-targeted-retest)。
- [x] **V10　补齐 ADR 实施计划的流程入口。** 沿用原任务和初始仓库复验。Agent 生成已接受的 ADR 和关联的 Full 规格、计划、任务，`--flow` 定位 T1，三条实施任务均保持未勾选。仅记录架构决策的请求仍可只写 ADR。详见 [V10 复验](../../../evals/README.md#v10-adr-planning-retest)。

## H　候选版本与交付验收

- [x] **H1　核对代码、规范、模板和提示词。** 同步交付包内的版本元数据与交付判定说明。Ruff、mypy 严格检查、制品用例和规范检查通过。
- [x] **H2　整理 Git 暂存区。** 纳入 G 阶段评估脚本、复验记录和 H 阶段候选版本变更。
- [x] **H3　整理 3.1.0 版本和变更日志。** 在 CHANGELOG 中记录候选版本的改动与兼容边界。
- [x] **H4　构建统一候选包。** 41 个文件，两次构建的 ZIP SHA-256 均为 `cc990c3db4b3bd0705f5ba7c4fa0685d7b9dd5f950f9b4dc69e713bc595e2d04`。
- [x] **H5　运行 V1–V16 候选包验收。** 首轮 15 项通过，V15 部分通过。同一 ZIP 哈希的 V15 定向复跑通过，两轮合计覆盖全部 16 项通过证据。详见 [H5 验收记录](../../../evals/README.md#h5-v310-candidate-acceptance)。
- [x] **H6　验证交付状态判定。** 新增 `--require-close`。已关闭链退出 0，待执行、评审阻断和失败严格门禁退出 1，无效参数退出 2。

## 当时使用的验证命令

在仓库根目录使用 Python 3.12，开发工具按 `requirements-dev.txt` 固定版本。每条命令单独检查退出码。制品、迁移和技能发现套件的基线分别为 177、9、4 例，新增用例应被对应套件实际发现。

```powershell
ruff check scripts/ --isolated --select E,F,W,UP,B,SIM,RUF --line-length 120
ruff format --check scripts/ --line-length 120
mypy --strict scripts/
python scripts/artifact-check.py --fixtures fixtures/
python scripts/artifact-check.py --migrate-fixtures fixtures/migrate/
python scripts/find-skill.py --fixtures fixtures/skills/
python scripts/artifact-check.py --conformance references/
python scripts/artifact-check.py specs/
python scripts/artifact-check.py --require-close specs/v3-kernel
```

构建会写入 dist。在干净的临时源码副本中执行以下命令，确认两次同名 ZIP 的 SHA256 相同，且最终检查退出 0。

```powershell
python scripts/build-dist.py
Get-FileHash -Algorithm SHA256 -Path dist/*.zip
python scripts/build-dist.py
Get-FileHash -Algorithm SHA256 -Path dist/*.zip
python scripts/build-dist.py --check
```
