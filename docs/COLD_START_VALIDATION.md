# 冷启动验证记录

> 验证日期：2026-08-04
> 验证提交：`227a7a0`（PR #2 合并后的 `main`）
> 验证环境：Windows PowerShell、MSYS2 Python 3.14.3

## 1. 目标

验证一位首次接触项目的使用者能否从 GitHub 获取干净副本，仅依照 README 创建环境、安装项目、运行测试并观察 Harness，而不依赖开发目录中的虚拟环境、缓存、本地记忆或 API Key。

## 2. 隔离方式

原开发目录：

```text
C:\Users\37612\Desktop\AI4Coding_Project
```

冷启动副本：

```text
C:\Users\37612\Desktop\safe-harness-cold-start
```

副本通过 `git clone` 从远程 `main` 创建，没有复制原目录中的 `.venv`、`.env.local` 或 `.safe-harness`。

初始检查结果：

```text
branch: main...origin/main
commit: 227a7a0
.venv: absent
.env.local: absent
.safe-harness: absent
```

## 3. 创建环境与安装

严格按照 README 的 MSYS2 Python 命令执行：

```powershell
python -m venv .venv
.\.venv\bin\python.exe -m pip install -e ".[dev]"
```

验证结果：

```text
Python: 3.14.3
package: safe-coding-agent-harness 0.1.0
editable project location: C:\Users\37612\Desktop\safe-harness-cold-start
pytest: 9.1.1
```

项目和开发依赖均安装到冷启动副本的 `.venv`，没有使用原开发环境。

## 4. 自动化测试

运行：

```powershell
.\.venv\bin\python.exe -m pytest -q
```

结果：

```text
23 passed in 3.26s
```

测试过程没有要求 `.env.local`、API Key 或网络访问。

## 5. 确定性机制演示

运行：

```powershell
.\.venv\bin\python.exe demos\mechanism_demo.py
```

结果：

```text
feedback loop: failed -> passed
feedback final status: completed (5 steps)
dangerous action: denied destructive command
protected file survived: yes
before approval: awaiting_approval
after approval: command passed
deterministic mechanism demo: PASS
```

终端同时显示 `[TRACE]`、`[MEMORY]`、`[STEP]`、`[GUARD]`、`[FEEDBACK]`、`[HITL]` 和 `[STOP]`，证明无需真实模型也能直观看见 Harness。

## 6. CLI 入口

运行：

```powershell
.\.venv\bin\python.exe -m safe_harness.cli --help
```

帮助信息正常显示任务参数，以及：

```text
--workspace
--policy
--max-steps
--show-events
--no-memory
```

该检查证明安装后的模块和 CLI 入口可被 Python 正确发现。真实模型任务不属于无密钥冷启动验收，未在副本中创建 `.env.local`。

## 7. 本地产物与安全检查

验证结束后，`git status --short --branch` 仍只显示：

```text
## main...origin/main
```

本地产物均被正确忽略：

```text
!! .pytest_cache/
!! .venv/
!! src/safe_coding_agent_harness.egg-info/
!! src/safe_harness/__pycache__/
!! tests/__pycache__/
```

额外检查：

```text
.env.local: absent
.safe-harness: absent
```

因此安装、测试和演示没有修改受 Git 管理的文件，也没有生成秘密配置或项目根目录记忆。

## 8. 结论

本次冷启动验证通过。当前 README 的 MSYS2 Python 快速开始命令可以从干净克隆完成安装、23 项测试和确定性演示；离线核心流程不需要 API Key。标准 Windows Python 的 `.venv\Scripts` 说明和 Linux/Python 3.11 路径由 README 与 GitHub Actions 分别覆盖，但本次人工冷启动的实际环境为 MSYS2 Python 3.14.3。

本记录通过 PR #3 合并到 `main`，合并提交为 `ba8f60f`；PR CI 与合并后的 `main` Actions 运行 `30920932217` 均成功。
