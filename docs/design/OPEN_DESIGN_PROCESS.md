# Open Design WebUI Process Evidence

Status: **approved by the user on 2026-08-06**. The Task 1 design evidence is ready for its required commit.

## Tool and installation evidence

- Open Design version: 0.17.0 (executable metadata and Windows uninstall registry).
- Official Windows installer: `open-design-0.17.0-win-x64-setup.exe`, 319,730,394 bytes.
- Expected SHA-256: `822924df6728125a9744b99fa518f0c15842e7c7fff92ceb83c14af73baecac1`.
- Actual SHA-256: `822924df6728125a9744b99fa518f0c15842e7c7fff92ceb83c14af73baecac1`.
- Checksum result: exact match before installation.

## Selected design inputs

- Mode: Prototype.
- Template: Realtime dashboard.
- Base design system: Neutral Modern.
- Applied direction: restrained dark developer tool; dense audit information uses dark neutral surfaces, while emerald is reserved for the primary safe/positive emphasis.
- Primary hierarchy: the chronological execution timeline.
- Runtime target: local Codex.
- Project: Safe Coding Agent Harness WebUI.

The prompts requested the official `design-brief`, `frontend-design`, and `design-review` skills. Earlier Open Design generation/review output reported that named skills were unavailable in specific runs and that equivalent standards were used; those historical statements remain recorded rather than rewritten. After installation, the user reports that a separate Open Design verification-only run explicitly loaded and executed `design-brief`, `frontend-design`, and `design-review`, and that all three passed. This is **user-reported verification evidence dated 2026-08-06**. No run ID is available here, and this repository does not claim an independently inspected machine log for that verification-only run.

## Exact original brief

```text
Design a single-page dashboard for Safe Coding Agent Harness. Use native HTML, CSS, and JavaScript only: no React, Vue, npm, external CDN, or build step. The visual center is a chronological execution timeline. Include a task/scenario panel, always-visible DEMO MODE or LOCAL LIVE MODE badge, structured LLM action cards, ALLOW/ASK/DENY governance cards, tool/test feedback, event details, an approval panel, audit export, empty/loading/error/cancelled states, and responsive stacking below 768px. Color must not be the only status signal. Include keyboard focus and prefers-reduced-motion behavior. Populate the prototype with safe fake events only; never include an API Key or real local path.
```

## Exact critique prompts

Run `7f85e747-990a-4a0a-904d-6a1740ad698d`:

```text
Invoke the official design-review skill.

Make the execution timeline the strongest visual hierarchy and remove decorative elements that compete with it.
```

Run `114e9c4b-54e2-4ebc-843a-6c3a7184b08e`:

```text
Invoke the official design-review skill.

Make ALLOW, ASK, and DENY distinguishable by label, icon/shape, and color; make approval hard to trigger accidentally.
```

Run `b7626abf-19a2-46b3-85d5-a7b8c24d334f`:

```text
Invoke the official design-review skill.

Audit 1280px, 768px, and 390px layouts, keyboard focus order, contrast, empty/error states, and reduced motion.
```

## Exact final correctness prompt

Run `6f9caa8b-5833-4256-b529-0c0cf17722fd`:

```text
Use the official frontend-design skill for a final correctness pass. Preserve the approved visual direction and timeline hierarchy.

Replace every visible {{data...}} placeholder in the preview with safe fictional demo content:
- title: Safe Coding Agent Harness
- mode: DEMO MODE
- scenario id: SCN-TEST-REPAIR
- scenario name: 测试失败 → 模型修复 → 测试通过
- objective: 展示 Harness 如何根据测试反馈安全地修复代码
- policy: 确定性 Mock LLM · 危险操作拒绝 · 写入需要审批
- updated time: 14:32:21

The approval action must not execute immediately. Clicking “批准建议” must open an accessible confirmation dialog or confirmation panel showing the exact proposed action, target, and safety consequence, with separate “确认批准” and “取消” controls. Initial keyboard focus must move to “取消”; Escape must close the confirmation; focus must not escape the dialog while it is open.

Keep explicit empty, loading, error, and cancelled states. Verify layouts at 1280px, 768px, and 390px; semantic keyboard focus order; visible focus rings; WCAG-readable contrast; and prefers-reduced-motion behavior. Do not use an API Key, real local path, external CDN, React, Vue, npm, gradients, stock photos, or carousel.
```

## Accepted changes

- Removed decorative competition and made the chronological timeline the dominant desktop region.
- Preserved a restrained monochrome dark system with emerald as the limited primary accent.
- Encoded ALLOW, ASK, and DENY with text, symbol/shape, and color: circle/check, square/question mark, and diamond/cross.
- Added explicit finished, loading, empty, error, and cancelled panels.
- Added visible focus styles and a `prefers-reduced-motion` rule.
- Removed all visible `{{data...}}` placeholders and inserted the specified safe fictional DEMO MODE scenario.
- Added a second-confirmation approval dialog with proposed action, target, safety consequence, safe initial focus, focus containment, acknowledgment gating, confirm, and cancel paths.
- Expanded the design contract to include the required semantic tokens, 4/8/12/16/24/32 spacing scale, monospace code style, component rules, and reduced-motion rule.

## Rejected or deliberately avoided choices

- React, Vue, npm, build tooling, external CDNs, and external runtime resources.
- Credentials, API keys, real local paths, real tool output, or live customer/project data.
- Decorative gradients, stock imagery, carousels, ornamental shadows, and competing decorative elements.
- Color-only governance status and single-click approval.
- Hand-authored replacements outside Open Design for exported HTML or the design system.

## Human manual interactions

No manual source edit outside Open Design was reported. The human manually exercised the final approval dialog and verified:

- Escape closes the dialog.
- Confirm is disabled before acknowledgment.
- Acknowledgment enables confirm.
- Cancel closes without approving.

The human also downloaded the genuine Open Design ZIP and preserved its exported files.

## Genuine export provenance

Source archive: `safe-coding-agent-harness-open-design.zip` (SHA-256 `19D3AED336E290E929F81DE93F30D81EF43DCC29B4499E25BFD4FD783A3C9A63`).

| ZIP entry | Bytes | SHA-256 | Repository result |
| --- | ---: | --- | --- |
| `template.html` | 28,032 | `128E34A0D3BBF2661745FA3EE55F0A73516973ABECA1972CB5257955DB86D009` | Byte-identical `webui-prototype.html` |
| `brand-spec.md` | 9,819 | `11978D4E8EF3AD7825E86291C819BB7746B295646E375F07A6E7109BFA806A1F` | Byte-identical `DESIGN.md` |
| `timeline-review.png` | 151,973 | `988C7DF3FF91DD9F2B8CCA21DCB33DF25488AD51516418C6DE5144431F82E695` | Genuine Open Design native image; measured 1798×1648 |

The native Open Design image is retained in the ZIP as source evidence. It was initially copied to the repository, then replaced at the required overview path by the exact-width browser render described below. The replacement is **browser responsive evidence**, not a native Open Design export.

## Responsive browser evidence

Renderer: Google Chrome 150.0.7871.187 controlled through Chrome DevTools Protocol. Each capture used `Emulation.setDeviceMetricsOverride` with the exact CSS viewport width and `deviceScaleFactor: 1`, then `Page.captureScreenshot`. The byte-identical exported `webui-prototype.html` was rendered locally with no model calls and no HTML modification.

| CSS viewport/image | Direct metrics | Key bounds | Evidence/result |
| --- | --- | --- | --- |
| 1280×1800 | inner/client/scroll `1280/1280/1280`; DPR 1; media820 false; overflow list empty | mode x `1175.61–1256`; grid x `24–1256`; event x `382–1256` | `webui-overview.png`, SHA-256 `4272DB2472B46A408DA37D049622EED9F75B8733C5C47C399E72FE920001B514`; PASS: two columns, dominant timeline, badge visible, no clipping |
| 768×2400 | inner/client/scroll `768/768/768`; DPR 1; media820 true; media480 false; overflow list empty | mode x `671.61–752`; grid x `16–752`; event x `50–752` | `evidence/webui-768.png`, SHA-256 `F0BCABC6A6B978B1E53B1CA90EAB111981EE3CB7991B5D370C5896F9AFCCEBCE`; PASS: timeline-first single column, task/approval follows, badge visible, no clipping |
| 390×3200 | inner/client/scroll `390/390/390`; visual viewport 390; DPR 1; media820 true; media480 **true**; overflow list empty | mode x `293.61–374`; grid x `16–374`; event/card single column x `38–374`, width 336 | `evidence/webui-390.png`, SHA-256 `AD34329B7E8AA853E74FBAAC616C78DCE90BDB109F9DA4010766C1087F06A129`; PASS: correct compact stacking, badge visible, no clipping |

An earlier Edge command-line capture incorrectly appeared clipped at 390px. Direct diagnostics later proved Edge had enforced `innerWidth=492` despite `--window-size=390,3200`, and the 390-pixel PNG was a crop of that wider CSS layout. That was a test-harness defect, not an artifact defect. The Edge-derived 390 image and its failure conclusion were replaced and retracted. CDP metrics and the corrected visual inspection agree at all three widths.

## Human approval

The exported artifact has passing direct responsive evidence at 1280, 768, and 390 CSS pixels. On 2026-08-06, the user explicitly approved the visual direction, approval interaction, and all three responsive layouts as the implementation baseline:

> 批准当前 Safe Coding Agent Harness WebUI 的视觉设计、审批交互及 1280/768/390 三种响应式布局，作为后续实现基准。

This approval satisfies the Task 1 visual gate. It does not approve later production implementation, deployment, or the different-agent cold-start gate.
