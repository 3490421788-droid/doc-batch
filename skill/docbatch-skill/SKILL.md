---
name: docbatch-skill
description: 模板批量生成独立命名文档包（Skill Pay 官方 402 收费技能）。当用户需要将 Word (.docx) 模板与 Excel/CSV 花名册按字段拆分成多份独立命名的 .docx 文件，并要求修复 Word 跨 Run 断字、防重名覆盖和守恒核对时调用。
---

# 名书 · DocBatch Skill（Skill Pay 主赛道）

本技能通过云端确定性 DOCX 引擎完成**模板跨 Run 修复、语义对齐、独立命名防覆盖门禁与批量出件交付**。核心渲染引擎部署在云端服务侧，Skill 端仅负责发起诊断与携带支付凭证拉取交付结果，遵循 **HTTP 402 Skill Pay 协议**。

## 使用前置配置

- 服务端地址环境变量：`DOCBATCH_API_URL`（默认 `http://127.0.0.1:8010`）
- 严禁在客户端明文硬编码商户私钥或篡改支付短链。

## 标准执行工作流（Agent 必循）

### 第一步：免费诊断与命名预检

使用客户端脚本上传 `.docx` 模板与 `.xlsx` / `.csv` 数据表（或加载演示包），获取免费诊断结果：

```bash
python scripts/docbatch_client.py inspect --template "<模板.docx>" --table "<花名册.xlsx>"
```

向用户汇报关键诊断摘要：
1. 识别出的 `{{占位符}}` 列表及**自动修复的 XML 跨 Run 断字数**（`split_runs_repaired`）。
2. 自动映射置信度与需要确认的未映射字段。
3. **守恒预检**：`总行数 = 预计出件数 + 隔离拦截数`（包含重名碰撞防覆盖提醒、非法路径字符清洗与缺项拦截）。

### 第二步：发起 Skill Pay 履约（处理 HTTP 402 拦截）

确认命名表达式无误后，调用履约指令：

```bash
python scripts/docbatch_client.py fulfill --batch-id "<batch_id>" --plan single_batch --out "./docbatch_output"
```

- **若服务端返回 `HTTP 402 Payment Required`**：
  1. 解析响应中的 `order_no`、`amount_yuan`、`payment_short_link` 与 `cashier_url`（以及响应头 `Payment-Needed`）。
  2. **原样向用户呈递支付短链与收银台链接（严禁截断、改写或省略参数）**，说明应付金额与交付范围。
  3. 引导用户完成付款后，轮询订单状态获取 `payment_proof`：
     ```bash
     python scripts/docbatch_client.py poll --order-no "<order_no>"
     ```
- **携带凭证重试履约**：
  获取到 `payment_proof` 后，在请求头 `X-Payment-Proof` 中携带凭证重新调用：
  ```bash
  python scripts/docbatch_client.py fulfill --batch-id "<batch_id>" --proof "<payment_proof>" --out "./docbatch_output"
  ```

### 第三步：交付核验

履约成功后，脚本将自动保存完整交付 ZIP，包含：
- `docs/*.docx`（每条记录独立命名且保真排版）
- `01_批量出件守恒与命名清单.xlsx`（含每份文档 SHA-256 指纹）
- `02_异常与拦截隔离表.xlsx`
- `03_模板映射与命名配方.json`
- `04_批量出件验收报告.md`
