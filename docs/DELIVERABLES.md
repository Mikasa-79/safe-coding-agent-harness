# Safe Coding Agent Harness：交付物索引

> 更新日期：2026-08-05

本目录集中保存课程要求、项目规格、实施过程、验证证据和最终总结。仓库根目录只保留 `README.md` 作为安装与使用入口，避免交付文档分散在多个位置。

## 1. 建议阅读顺序

1. [`../README.md`](../README.md)：项目简介、安装、运行和体验入口。
2. [`SPEC.md`](SPEC.md)：项目目标、范围、机制设计与验收标准。
3. [`HARDENING_SUMMARY.md`](HARDENING_SUMMARY.md)：0.2.0 最终能力、验证结果和剩余边界。
4. [`PROJECT_STATUS.md`](PROJECT_STATUS.md)：当前完成状态、测试证据和待办。
5. [`AGENT_LOG.md`](AGENT_LOG.md)：开发过程、关键决策、问题与修正记录。
6. [`SPEC_PROCESS.md`](SPEC_PROCESS.md)：SPEC 的形成、迭代和变更流程。
7. [`REFLECTION.md`](REFLECTION.md)：对 LLM/Harness 边界、治理与工程取舍的反思。
8. [`PLAN.md`](PLAN.md)：分阶段实施计划与完成情况。
9. [`COLD_START_VALIDATION.md`](COLD_START_VALIDATION.md)：全新环境安装、测试与演示证据。

## 2. 正式交付文档

| 文件 | 作用 | 状态 |
| --- | --- | --- |
| `SPEC.md` | 定义问题、范围、非目标、机制和验收标准 | 已完成 |
| `PLAN.md` | 记录实施阶段、任务状态和验证基线 | 已完成 |
| `AGENT_LOG.md` | 记录开发活动、设计决策、失败与修正 | 已完成 |
| `SPEC_PROCESS.md` | 说明需求如何收敛以及规格如何演进 | 已完成 |
| `REFLECTION.md` | 总结职责边界、工程经验和生产级差距 | 已完成 |
| `PROJECT_STATUS.md` | 提供当前进度、测试证据和下一状态 | 持续更新 |
| `HARDENING_SUMMARY.md` | 汇总 0.2.0 工程增强和最终交付结论 | 已完成 |
| `COLD_START_VALIDATION.md` | 证明项目可在干净环境中安装和运行 | 已完成 |

## 3. 课程要求原文

| 文件 | 内容 |
| --- | --- |
| [`AI4SE_Final_Project_A_Coding_Agent_Harness.md`](AI4SE_Final_Project_A_Coding_Agent_Harness.md) | A 路线：Coding Agent Harness 项目要求 |
| [`AI4SE_Final_Project_B_应用类项目.md`](AI4SE_Final_Project_B_应用类项目.md) | B 路线：应用类项目要求，仅供对照 |
| [`ADVANCED_LAB_PROJECT.md`](ADVANCED_LAB_PROJECT.md) | Advanced Lab 项目说明 |

## 4. 非文档交付物入口

- Harness 源码：`../src/safe_harness/`
- 自动测试：`../tests/`
- 确定性演示：`../demos/mechanism_demo.py`
- 治理配置：`../config/policy.json`
- CI 工作流：`../.github/workflows/tests.yml`

正式提交时建议提供 GitHub 仓库 `main` 分支链接，并从根目录 README 进入本索引。API Key、`.env.local`、虚拟环境、缓存、审计日志和跨会话记忆都不属于提交内容。
