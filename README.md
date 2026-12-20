# 名书 · DocBatch（PAYATHON 2026 · Skill Pay 主赛道作品）

> 对应方向：**A18 · 模板批量生成独立命名文档包**
> 参赛赛道：**Skill Pay 主赛道**（与 `d:\Alipay` 下的 Vibe Pay 作品「表合 · SchemaReplay」互补，独立争夺 Skill Pay 赛道奖项）

---

## 一、 为什么通用大模型和 Word 邮件合并替代不了

1. **Word 原生邮件合并不能按字段拆分成独立命名文件**：默认只能吐出整合并册的大文档，逐条拆份并按 `{部门}_{姓名}` 命名需要写 VBA 宏（Mac / WPS / 受限公司电脑普遍不可用）。
2. **XML 跨 Run 断字修复与样式保真**：Word 编辑后的 `{{姓名}}` 经常被拆散在多个 `<w:r><w:t>` XML 节点中（如 `{{` + `姓` + `名}}`），普通脚本 `paragraph.text = ...` 会直接抹除原有的加粗、字体颜色和下划线，或漏替页眉、页脚、嵌套表格与文本框。**名书 · DocBatch** 使用 Run 级 XML 精确缝合替换引擎，100% 保留原有排版格式并统计修复数。
3. **独立命名防撞与必填门禁**：自动清洗 `\/:*?"<>|` 等非法路径字符与 Windows 保留名；遇到重名员工（如两个 `张伟`）按策略自动追加 `_2` 防覆盖或严格拦截；缺失必填字段（如身份证号为空）的数据行绝不静默生成残缺合同，直接隔离至 `02_异常与拦截隔离表.xlsx`。
4. **100% 数据守恒账本**：严格满足 `输入数据总行 = 成功出件独立文档数 + 拦截隔离行数`，并为每份生成的 `.docx` 记录 SHA-256 指纹。

---

## 二、 Skill Pay 主赛道双态架构（核心引擎服务化 + HTTP 402 闭环）

为满足 Skill Pay 官方“**不泄露底层明文源码、订单与任务绑定、支付拦截（402 / 支付短链）+ 凭证校验重试履约**”规范，本作品采用双端统一架构：

1. **标准 Agent Skill 包（[`skill/docbatch-skill/`](skill/docbatch-skill/SKILL.md)）**：
   - 可直接安装至 Cursor、Codex、Claude Code、WorkBuddy、豆包工作、千问办公。
   - 客户端脚本 [`docbatch_client.py`](skill/docbatch-skill/scripts/docbatch_client.py) 仅负责调用云端接口与处理 HTTP 402 支付引导，不含核心 XML 渲染源码。
2. **云端确定性服务与 Web 验收工坊（`backend/` + `frontend/`）**：
   - 免费诊断：`POST /api/batches` / `POST /api/batches/demo/{pack_id}`（预览跨 Run 修复诊断、对齐矩阵、前 3 份文档渲染前后对照、全量文件名校验台账）。
   - 受保护履约端点：`POST /api/v1/skill/fulfill`：
     - 未携带有效 `X-Payment-Proof` → 返回 **`HTTP 402 Payment Required`** + `Payment-Needed` Base64 账单头 + 支付短链；
     - 完成支付或沙箱验签 → 携带 `X-Payment-Proof` 重试即解锁下载 5 件套交付 ZIP：
       - `docs/{唯一安全命名}.docx`
       - `01_批量出件守恒与命名清单.xlsx`
       - `02_异常与拦截隔离表.xlsx`
       - `03_模板映射与命名配方.json`
       - `04_批量出件验收报告.md`

---

## 三、 快速启动与测试（全程不写 C 盘）

```powershell
# 一键启动（默认 http://127.0.0.1:8010）
.\start.ps1

# 运行全部后端单元测试与 Skill Pay 402 接口测试
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m pytest backend\tests -o cache_dir=..\.cache\pytest -v
```

## 许可协议

本项目原创代码采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)（`LicenseRef-MITNC-1.0`）许可协议：向除 Anthropic, PBC 及其关联方外的所有人提供类 MIT 宽松授权。第三方依赖、模型与外部素材遵循各自原有许可协议。
