# 参与贡献 · 名书 DocBatch

欢迎提交 Issue 与 Pull Request，一起完善 Word XML 跨 Run 修复、语义字段映射、命名防撞与 HTTP 402 履约能力。

## 开发环境

- **Python** `>= 3.11`
- **Node.js** `>= 20` 与 **pnpm** `11.x`

```bash
python -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt   # Windows: .\.venv\Scripts\python.exe
cd frontend && pnpm install --frozen-lockfile
```

## 提交 PR 前的本地验证

```bash
# 后端单元测试与 HTTP 402 履约测试
PYTHONPATH=backend .venv/bin/python -m pytest backend/tests -v

# 前端类型检查与生产构建
cd frontend && pnpm build
```

## 编码与安全约定

- **严禁提交敏感材料**：不得提交 `.env`、真实支付宝私钥/公钥、LLM API Key、运行期 SQLite 数据库或包含真实个人隐私（姓名/手机号/身份证号）的测试样本。
- 涉及 DOCX 渲染、守恒账本或 402 验签逻辑的修改，请补充对应的 `pytest` 回归测试。
- 贡献到本项目的原创代码与文档适用 [MITNC-1.0](LICENSE)（`LicenseRef-MITNC-1.0`）许可协议。
