# R6-F 三项 UI 最小修复

[阶段导航](README.md) · [真实验收](acceptance-report.md)

## 问题与修复

| 原始问题 | 修复前证据 | 最小修改及结果 |
| --- | --- | --- |
| R6-UI-001，P2 | 长精度均值越过相邻卡片；768px 页面宽 1072px，390px 页面宽 642px | 仅在显示层格式化数值；金额两位小数，计数取整，其他数值最多两位；完整原值保留 title；卡片自适应、数值宽度受限 |
| R6-UI-002，P2 | 390px 趋势区块 SQL 按钮右边界约 507.64px | 标题内容可收缩/换行，操作按钮可另起一行且不被挤压；保留原 SQL 抽屉逻辑 |
| R6-UX-003，P3 | 历史 GET 时按钮显示“正在提交” | 显式提交显示“正在提交”，历史读取显示“正在加载报告”，原请求恢复显示“正在恢复报告” |

`formatMetricValue` 对十进制字符串使用整数缩放与舍入，避免先转为浮点再处理长金额。格式化不改后端值、报告数据或统计精度；展示层根据现有单位/指标标签识别金额、计数及比率。非数值内容保留原展示方式。

自适应网格采用 `auto-fit`；卡片和数值允许收缩，长摘要可换行。没有增加全局 `overflow-x: hidden`。极长展示数值可在卡片内省略，完整原值仍保存在 title；不保证任意未知指标类型都能自动识别，见[验证边界](known-issues.md)。

加载文案读取现有 pending 状态，不改变 GET/POST、幂等或恢复行为。未修改后端、SQL 安全层、LangGraph、模型提示词、数据库或前端路由。

## 12 个文件

| 文件 | 本次职责 |
| --- | --- |
| [format.ts](../../../frontend/src/utils/format.ts) | 指标展示格式化 |
| [format.test.ts](../../../frontend/src/utils/format.test.ts) | 精度、舍入、计数、单位及原值保留 |
| [AnalysisSectionView.vue](../../../frontend/src/components/AnalysisSectionView.vue) | 多区块指标格式与原值 title |
| [AnalysisView.vue](../../../frontend/src/views/AnalysisView.vue) | 原平铺报告兼容及加载状态文案 |
| [style.css](../../../frontend/src/assets/style.css) | 指标网格、标题/按钮及长文字的局部响应式规则 |
| [QuestionInput.vue](../../../frontend/src/components/QuestionInput.vue) | 传入加载文案，保留默认提交标签 |
| [QuestionInput.test.ts](../../../frontend/src/components/QuestionInput.test.ts) | 三种文案、禁用状态及默认标签 |
| [analysis.ts](../../../frontend/src/services/analysis.ts) | 区分显式 pending 提交和 GET 恢复 |
| [analysis.test.ts](../../../frontend/src/services/analysis.test.ts) | 文案判断无额外请求副作用 |
| [vitest.config.ts](../../../frontend/vitest.config.ts) | 复用已安装 Vue 插件支持组件离线验证 |
| [report-layout.spec.ts](../../../frontend/e2e-r6-f/report-layout.spec.ts) | Mock 报告的布局、抽屉、刷新及加载回归用例 |
| [playwright.r6-f.config.ts](../../../frontend/playwright.r6-f.config.ts) | 独立 Mock 浏览器配置，不自动启动服务 |

## 已有验证结果

| 验证 | 结果 |
| --- | --- |
| 数值格式化 | 12 项 PASS |
| QuestionInput 服务端渲染 | 4 项 PASS |
| analysis 服务相关用例 | 6 项 PASS，其中保留原有用例 |
| 本轮相关离线合计 | 22 项 PASS，非全部新增用例 |
| 前端构建 | vue-tsc 与 Vite 构建 PASS，既有分包警告仍在 |
| Mock 浏览器 | 8 项 PASS，见[响应式记录](responsive-validation.md) |
| R6-G 真实浏览器 | 三项 UI 修复真实复验 PASS，见[完整报告](acceptance-report.md) |

源码浏览器用例还包含旧式单区块示例兼容场景；8 项已执行证据仅对应六个视口和两项文案，不把额外未执行场景计为 PASS。历史执行使用带审计的独立验收副本；运行文件不迁入项目代码。本次归档不重复运行任何测试或构建，也不新增依赖。
