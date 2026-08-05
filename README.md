# Safe Coding Agent Harness

一个教学用途的 Coding Agent Harness。它自己实现 agent 主循环、工具分发、工作区围栏、危险命令治理、人工审批状态机，以及测试反馈闭环；真实 LLM 仅是可替换的决策提供者。

## 快速开始

```powershell
python -m venv .venv
.\.venv\bin\python.exe -m pip install -e ".[dev]"
.\.venv\bin\python.exe -m pytest
.\.venv\bin\python.exe demos\mechanism_demo.py
```

上述命令适用于本项目当前使用的 MSYS2 Python（虚拟环境使用 `.venv\\bin`）。如果你使用从 [python.org](https://www.python.org/) 安装的标准 Windows Python，可以改为先运行 `./.venv/Scripts/Activate.ps1`，再使用 `python -m pip`、`python -m pytest` 等命令。

### 冷启动验证

2026-08-04 已在全新 Git clone 和全新虚拟环境中验证上述 MSYS2 Python 流程。验证环境为 Windows PowerShell 与 Python 3.14.3；项目以 editable 模式安装后得到 `23 passed`，确定性机制演示输出 `PASS`，CLI `--help` 正常显示，并且全程不需要 `.env.local` 或 API Key。

完整命令、输出和本地产物检查见 [冷启动验证](docs/COLD_START_VALIDATION.md)。

所有课程交付文档统一收录在 [交付物索引](docs/DELIVERABLES.md)。当前阶段的完整范围与实现决策见 [SPEC](docs/SPEC.md) 和 [PLAN](docs/PLAN.md)；0.2.0 的增强内容、验证证据和剩余边界见 [工程增强总结](docs/HARDENING_SUMMARY.md)。

## 本地模型配置

复制 `.env.local.example` 为 `.env.local`，再仅在本机把 `OPENAI_API_KEY` 的占位符替换为新生成的密钥，并将 `LLM_MODEL` 填为服务商实际提供的模型名称。不要把密钥发送到聊天、写入源码或提交到 Git。`.env.local` 已被 Git 忽略。

`OpenAICompatibleLLM` 使用 OpenAI 兼容的 `/v1/chat/completions` 接口，并强制模型返回经过校验的 JSON 动作；即使模型返回格式错误或危险动作，后续解析器与治理层也会拒绝或反馈，而不会直接执行。

当前模型配置示例：

```env
LLM_MODEL=deepseek-v4-pro
```

## 运行真实模型

完成本地配置后，在项目根目录运行：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "运行测试，并在允许范围内修复失败。" --workspace . --max-steps 5
```

安装完成后也会提供 `safe-harness` 命令入口；可运行 `safe-harness --version` 检查当前版本。当前版本为 `0.2.0`。如果虚拟环境未激活，仍可继续使用上面的 `python -m safe_harness.cli` 形式。

若模型提出非白名单命令，CLI 会明确询问是否批准；输入 `y` 或 `yes` 才会执行，其他输入会拒绝该动作。

## 直观看见 Harness

为 CLI 添加 `--show-events` 后，Harness 会在运行过程中实时展示每一层，而不是只显示最终结果：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "读取 README.md 后结束" --workspace . --show-events
```

输出格式示例：

```text
[TRACE abc123] Harness run started
[MEMORY abc123] enabled=on; relevant=1
[STEP 1 abc123] LLM -> run_tests
[GUARD abc123] run_tests -> ALLOW
[FEEDBACK abc123] run_tests -> FAIL; exit_code=1
[STEP 2 abc123] LLM -> read_file; target=src/app.py
[GUARD abc123] read_file -> ALLOW
[FEEDBACK abc123] read_file -> PASS
[STOP abc123] completed
```

无需 API Key 的完整可视化演示：

```powershell
.\.venv\bin\python.exe demos\mechanism_demo.py
```

Trace 只显示动作类型、目标、治理决定和结果摘要；写入内容、文件正文和原始工具 `data` 不会显示，常见凭据形态会被脱敏。

## 无副作用预演

想先检查模型会提出哪些动作、治理层会给出什么结论，而不真正执行工具时，使用 `--dry-run`：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "检查项目并提出修复" --workspace . --show-events --dry-run
```

预演仍会调用已配置的真实 LLM，也会执行 `allow / ask / deny` 判断，但不会读写工具目标、运行测试或命令、进入人工审批，也不会保存跨会话记忆。终端通过 `[DRYRUN]` 标记被跳过的动作；只有显式同时启用 `--audit-log` 时才会保留安全审计事件。

## JSONL 审计日志

需要在运行结束后保留安全事件记录时，增加 `--audit-log`：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "运行测试并根据反馈修复问题" --workspace demo_workspace --show-events --audit-log
```

日志会追加到该 workspace 的 `.safe-harness/audit.jsonl`。每行都是一个独立 JSON 对象，例如：

```json
{"version": 1, "recorded_at": "2026-08-05T00:00:00Z", "trace_id": "abc123", "event": "governance", "step": 1, "action": "run_tests", "decision": "allow"}
```

审计记录只保留事件类型、步骤、动作、治理决定、结果摘要及有限状态字段。文件正文、原始工具 `data`、完整 stdout/stderr 不会落盘，常见凭据会脱敏，文本字段最多保存 500 个字符。多次运行会追加到同一文件，并可通过 trace ID 分组查看；活跃文件达到 2 MB 前会轮转，最多保留两个备份。审计写入失败会成为 `observer_error`，不会中断 Harness。

`.safe-harness/` 已被 Git 忽略，因此审计日志和跨会话记忆都不会误提交。

Agent 查看目录时使用跨平台结构化动作：

```json
{"kind": "list_files", "arguments": {"path": "."}}
```

该工具由 Python `pathlib` 实现，不依赖 Windows/Linux 的 `dir`、`Get-ChildItem` 或 `ls`。返回值包含文件名与 `file`/`directory` 类型，最多 200 项，并隐藏策略中声明的秘密文件。如果模型仍请求不存在的命令或命令运行超时，Harness 会产生失败反馈供下一轮修正，不会因 `FileNotFoundError` 或超时而崩溃。

## 跨会话记忆

CLI 默认将筛选后的运行摘要保存到当前 workspace 的 `.safe-harness/memory.jsonl`。新任务只会检索最多三条与当前任务关键词相关的记录，并把它们作为 `relevant_memories` 注入模型上下文；文件超过 1000 条时只原子保留最新记录。记忆不会保存文件正文、stdout、stderr 或工具结果中的原始 `data`，常见 API Key、token、password、secret 和 Bearer 凭据会被脱敏。

`.safe-harness/` 已被 Git 忽略。若某次运行不希望读取或保存跨会话记忆，可使用：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli "任务内容" --workspace . --no-memory
```

## 治理策略

[`config/policy.json`](config/policy.json) 是每次运行的声明式权限策略：它以 `version: 1` 声明契约版本，并定义最大轮数、可写目录、命令白名单、秘密文件名，以及拒绝命令的正则规则。未知、缺失或拼错字段会直接导致加载失败，避免静默使用错误配置。CLI 默认读取该文件；可用 `--policy <路径>` 选择另一份策略，或用 `--max-steps <数字>` 临时覆盖轮数。无论策略如何配置，workspace 路径围栏仍由代码强制执行。

## 持续集成

`.github/workflows/tests.yml` 会在每次 push、pull request 和手动触发时使用 Python 3.11：

```text
安装项目与开发依赖
→ 运行全部离线 pytest
→ 运行确定性机制演示
```

CI 不加载 `.env.local`，不需要 API Key，也不会调用真实 LLM 或付费接口。
