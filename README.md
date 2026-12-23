# 名书 · DocBatch

**Word 模板 XML 跨节点缝合、独立命名防撞门禁与 HTTP 402 Agent Skill 批处理交付台。**

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![React 18 + Vite](https://img.shields.io/badge/React_18_%2B_Vite-646CFF.svg)](https://vitejs.dev/)

**名书 · DocBatch** 将 Word（`.docx`）模板与 Excel / CSV 花名册按字段批量拆分为多份**独立命名、样式保真**的 `.docx` 文档包，支持 Web 验收工坊与标准 Agent Skill 双端调用，并内置基于 HTTP 402 的按次/按期履约闭环（源自 PAYATHON 2026 Skill Pay 赛道作品）。

---

## 核心能力

1. **XML 跨 Run 断字缝合与样式保真**：Word 编辑后的 `{{姓名}}` 常被拆散到多个 `<w:r><w:t>` XML 节点中（例如 `{{` + `姓` + `名}}`），普通文本替换会抹除粗体、颜色与下划线或漏替页眉、页脚、嵌套表格与文本框。DocBatch 在 Run 级精确缝合占位符并统计修复数，完整保留原始排版格式。
2. **智能语义映射与多编码读取**：自动识别 UTF-8 / GBK 等编码的 CSV 与 Excel（`.xlsx` / `.xls`），基于内置多信号词典与列类型推断自动匹配占位符与表头（可选接入 OpenAI-Compatible LLM 增强语义映射）。
3. **独立命名防撞与必填门禁**：自动清洗 `\/:*?"<>|` 等非法路径字符及 Windows 保留名；重名记录可按策略自动追加 `_2` 防覆盖或严格拦截；缺失必填字段的数据行不静默产出残缺文档，直接隔离至 `02_异常与拦截隔离表.xlsx`。
4. **100% 数据守恒账本与 SHA-256 指纹**：严格满足 `输入数据总行 = 成功出件独立文档数 + 拦截隔离行数`，每份交付 `.docx` 均记录 SHA-256 哈希指纹。
5. **双端架构与 HTTP 402 履约闭环**：
   - **Web 验收工坊（`frontend/` + `backend/`）**：免费诊断预览（跨 Run 修复诊断、映射矩阵、前 3 份渲染预览、全量命名校验台账）+ 402 支付解锁下载。
   - **标准 Agent Skill 包（[`skill/docbatch-skill/`](skill/docbatch-skill/SKILL.md)）**：客户端脚本 [`docbatch_client.py`](skill/docbatch-skill/scripts/docbatch_client.py) 仅调用云端 API 与处理 HTTP 402 支付引导，支持本地沙箱闭环与正式支付宝 Skill Pay（RSA2 验签）。

---

## 交付 ZIP 结构

完成 HTTP 402 验签解锁后，下载的交付压缩包包含 5 件套：

- `docs/{唯一安全命名}.docx`：按规则拆分、样式保真的独立文档
- `01_批量出件守恒与命名清单.xlsx`：全量出件清单与每份文档 SHA-256 指纹
- `02_异常与拦截隔离表.xlsx`：缺失必填项或碰撞拦截明细与原因
- `03_模板映射与命名配方.json`：字段映射、命名模板与冲突策略快照
- `04_批量出件验收报告.md`：可读的批次守恒与修复摘要报告

---

## 仓库结构

```text
doc-batch/
├── backend/
│   ├── app/
│   │   ├── engine/          # DOCX XML 诊断缝合、表格读取、映射、命名防撞与渲染打包
│   │   ├── payment/         # HTTP 402 协议基类、本地沙箱与支付宝 Skill Pay 适配器
│   │   ├── config.py        # 环境变量与运行配置加载
│   │   ├── db.py            # SQLite 批次与订单状态存储
│   │   ├── main.py          # FastAPI 服务入口与静态前端托管
│   │   └── models.py        # Pydantic 请求/响应模型
│   ├── tests/               # 引擎单测与 HTTP 402 履约接口测试
│   └── requirements.txt
├── frontend/                # React 18 + TypeScript + Vite 前端验收工坊
├── skill/docbatch-skill/    # 标准 Agent Skill 说明与零第三方依赖 Python 客户端
├── .env.example             # 环境变量模板（默认沙箱模式，无真实凭据）
└── start.ps1                # Windows PowerShell 一键启动脚本
```

---

## 快速上手

### 环境要求

- **Python** `>= 3.11`
- **Node.js** `>= 20` 与 **pnpm** `11.x`（仅构建或开发前端时需要）

### 1. 配置环境变量（可选）

默认即可以本地 `sandbox` 模式运行完整演示与 402 沙箱闭环；如需自定义端口、定价或接入正式支付宝 / LLM：

```bash
cp .env.example .env
```

> **安全提示**：正式环境部署前请务必修改 `SKILL_PAY_HMAC_SECRET`，切勿在公网生产环境保留 `PAYMENT_PROVIDER=sandbox` 或示例默认密钥。

### 2. 安装后端依赖并构建前端

**Windows (PowerShell)：**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

cd frontend
pnpm install --frozen-lockfile
pnpm build
cd ..
```

**macOS / Linux：**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt

cd frontend
pnpm install --frozen-lockfile
pnpm build
cd ..
```

### 3. 启动服务

**Windows (PowerShell)：**

```powershell
.\start.ps1
```

**跨平台手动启动：**

```bash
# macOS / Linux
PYTHONPATH=backend .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010

# Windows PowerShell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

启动后访问 `http://127.0.0.1:8010`（OpenAPI 文档见 `http://127.0.0.1:8010/docs`）。前端热更新开发模式可在 `frontend/` 下运行 `pnpm dev`（自动代理 `/api` 与 `/pay` 至 `8010`）。

### 4. Agent Skill 客户端调用示例

详见 [`skill/docbatch-skill/SKILL.md`](skill/docbatch-skill/SKILL.md)：

```bash
# 免费诊断模板与花名册
python skill/docbatch-skill/scripts/docbatch_client.py inspect --template "./template.docx" --table "./roster.xlsx"

# 发起履约（未付款返回 HTTP 402 + 支付短链；付款取得 proof 后重试下载 ZIP）
python skill/docbatch-skill/scripts/docbatch_client.py fulfill --batch-id "<batch_id>" --plan single_batch --out "./output"
python skill/docbatch-skill/scripts/docbatch_client.py fulfill --batch-id "<batch_id>" --proof "<payment_proof>" --out "./output"
```

---

## 本地测试与验证

```bash
# 后端单元测试与 HTTP 402 履约测试（macOS / Linux）
PYTHONPATH=backend .venv/bin/python -m pytest backend/tests -v

# 前端类型检查与生产构建
cd frontend && pnpm build
```

Windows PowerShell 下将第一行替换为：

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

---

## 核心 API 概览

| 端点 | 说明 |
| :--- | :--- |
| `GET /api/health` | 服务健康检查与当前支付模式 |
| `GET /api/demos` / `POST /api/batches/demo/{pack_id}` | 获取并加载内置演示数据包 |
| `POST /api/batches` | 上传 `.docx` 模板与 `.xlsx`/`.csv` 名册进行免费诊断 |
| `PUT /api/batches/{batch_id}/config` | 更新字段映射、命名表达式与重名防撞策略 |
| `POST /api/v1/skill/fulfill` | HTTP 402 履约端点（无有效 `X-Payment-Proof` 返回 `402` + `Payment-Needed`） |
| `GET /api/batches/{batch_id}/download` | 凭已解锁配置或有效 `X-Payment-Proof` 下载交付 ZIP |
| `POST /api/payments/alipay/notify` | 支付宝异步通知验签回调 |

---

## 参与贡献、安全政策与许可协议

- 参与贡献请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 发现安全漏洞请通过 [SECURITY.md](SECURITY.md) 说明的私密渠道报告。
- 本项目原创代码采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)（`LicenseRef-MITNC-1.0`）许可协议：向除 Anthropic, PBC 及其关联方外的所有人提供类 MIT 宽松授权。第三方依赖、模型与外部素材遵循各自原有许可协议。
