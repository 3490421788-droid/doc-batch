import { useMemo, useState } from "react";
import type { BatchPreviewResponse } from "../types";

interface PreviewFulfillStageProps {
  batch: BatchPreviewResponse;
  fulfilling: boolean;
  paymentProof: string | null;
  onBackToMapping: () => void;
  onTriggerFulfill: (planType: "single_batch" | "monthly_pass") => Promise<void>;
}

const LOC_CN: Record<string, string> = {
  body_paragraph: "正文段落",
  table_cell: "表格行",
  nested_table_cell: "嵌套表格",
  header: "页眉",
  footer: "页脚",
  textbox: "文本框",
};

export function PreviewFulfillStage({
  batch,
  fulfilling,
  paymentProof,
  onBackToMapping,
  onTriggerFulfill,
}: PreviewFulfillStageProps) {
  const [filter, setFilter] = useState<"all" | "ok" | "warning" | "blocked">("all");
  const [query, setQuery] = useState("");
  const [planType, setPlanType] = useState<"single_batch" | "monthly_pass">("single_batch");

  const filteredRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return batch.rows.filter((r) => {
      if (filter !== "all" && r.status !== filter) return false;
      if (!q) return true;
      return (
        r.resolved_filename.toLowerCase().includes(q) ||
        r.issues.some((i) => i.toLowerCase().includes(q))
      );
    });
  }, [batch.rows, filter, query]);

  const { conservation } = batch;
  const singleYuan = (batch.price_single_batch_fen / 100).toFixed(2);
  const monthlyYuan = (batch.price_monthly_pass_fen / 100).toFixed(2);

  return (
    <div className="container stage-stack">
      <section className="card-surface" aria-labelledby="conservation-heading">
        <div className="section-head">
          <div>
            <span className="section-eyebrow">100% 数量守恒证明</span>
            <h1 id="conservation-heading" className="stage-h1">免费诊断预览与数据守恒台账</h1>
            <p>
              守恒核对公式：<code>{conservation.total_input_rows} 输入行 = {conservation.deliverable_count} 预计出件 + {conservation.blocked_count} 拦截隔离</code>
            </p>
          </div>
          <span className={`status-badge ${conservation.balanced ? "badge-ok" : "badge-err"}`}>
            {conservation.balanced ? "数学守恒校验通过 ✓" : "守恒异常"}
          </span>
        </div>

        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="kpi-label">名册总记录</span>
            <strong className="kpi-val">{conservation.total_input_rows}</strong>
          </div>
          <div className="kpi-card kpi-emerald">
            <span className="kpi-label">预计独立出件（.docx）</span>
            <strong className="kpi-val">{conservation.deliverable_count}</strong>
          </div>
          <div className="kpi-card kpi-amber">
            <span className="kpi-label">防撞重命名/字符清洗</span>
            <strong className="kpi-val">{conservation.warning_count}</strong>
          </div>
          <div className="kpi-card kpi-red">
            <span className="kpi-label">缺失字段/碰撞拦截隔离</span>
            <strong className="kpi-val">{conservation.blocked_count}</strong>
          </div>
        </div>
      </section>

      <section className="card-surface" aria-labelledby="doc-preview-heading">
        <div className="section-head">
          <div>
            <h2 id="doc-preview-heading">前 {batch.preview_docs.length} 份保真文档纸张预览（免费）</h2>
            <p>真实调用后端 Run 级 XML 引擎渲染生成，可核对页眉、正文与表格替换效果。</p>
          </div>
          <button type="button" className="btn-secondary" onClick={onBackToMapping}>
            ← 返回调整映射与命名
          </button>
        </div>

        <div className="a4-preview-grid">
          {batch.preview_docs.map((doc) => (
            <article key={doc.row_index} className="a4-sheet-card">
              <header className="a4-sheet-head">
                <div className="a4-title-wrap">
                  <span className="a4-index">DOC #{String(doc.row_index).padStart(3, "0")}</span>
                  <strong className="a4-filename">{doc.resolved_filename}</strong>
                </div>
                <span className={`status-badge ${doc.status === "warning" ? "badge-warn" : "badge-ok"}`}>
                  {doc.status === "warning" ? "防撞/清洗后出件" : "校验通过"}
                </span>
              </header>
              <div className="a4-sheet-body">
                {doc.rendered_snippets.slice(0, 4).map((sn, i) => (
                  <div key={i} className="a4-line">
                    <span className="a4-loc-tag">{LOC_CN[sn.location_type] || sn.location_type}</span>
                    <div className="a4-diff">
                      <span className="a4-before">{sn.before}</span>
                      <span className="a4-after">→ {sn.after}</span>
                    </div>
                  </div>
                ))}
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="card-surface" aria-labelledby="ledger-heading">
        <div className="section-head">
          <div>
            <h2 id="ledger-heading">全量文件名校验与拦截隔离台账</h2>
            <p>所有路径非法字符清洗、重名碰撞后缀与必填缺项拦截均明文可溯。</p>
          </div>
          <search aria-label="筛选与检索台账" className="ledger-toolbar">
            <label htmlFor="ledger-search-input" className="visually-hidden">
              搜索文件名或异常原因
            </label>
            <input
              id="ledger-search-input"
              type="search"
              placeholder="搜索姓名、文件名或拦截原因..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="ledger-search"
            />
            <div className="filter-pills">
              {(
                [
                  ["all", `全部 (${batch.rows.length})`],
                  ["ok", "正常"],
                  ["warning", `防重/清洗 (${conservation.warning_count})`],
                  ["blocked", `拦截隔离 (${conservation.blocked_count})`],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  className={`filter-btn ${filter === key ? "is-active" : ""}`}
                  onClick={() => setFilter(key)}
                >
                  {label}
                </button>
              ))}
            </div>
          </search>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">序号</th>
                <th scope="col">最终独立文件名</th>
                <th scope="col">门禁状态</th>
                <th scope="col">校验与处理说明</th>
              </tr>
            </thead>
            <tbody>
              {filteredRows.map((row) => (
                <tr key={row.row_index}>
                  <td>{row.row_index}</td>
                  <td>
                    <code>{row.resolved_filename}</code>
                  </td>
                  <td>
                    {row.status === "ok" && <span className="status-badge badge-ok">通过</span>}
                    {row.status === "warning" && <span className="status-badge badge-warn">告警处理</span>}
                    {row.status === "blocked" && <span className="status-badge badge-err">已拦截隔离</span>}
                  </td>
                  <td>
                    {row.issues.length ? row.issues.join("；") : "完整校验通过，无冲突"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card-surface fulfill-panel" aria-labelledby="fulfill-heading">
        <div className="section-head">
          <div>
            <span className="section-eyebrow">Skill Pay HTTP 402 · 验签解锁完整交付物</span>
            <h2 id="fulfill-heading">获取完整 5 件套审计级交付 ZIP</h2>
            <p>
              包含全部 <strong>{conservation.deliverable_count}</strong> 份独立命名 <code>.docx</code>、
              <code>01_批量出件守恒与命名清单.xlsx</code>（含 SHA-256 指纹）、
              <code>02_异常与拦截隔离表.xlsx</code>、<code>03_模板映射与命名配方.json</code> 及验收报告。
            </p>
          </div>
        </div>

        {batch.is_unlocked ? (
          <div className="unlocked-banner" role="status">
            <div>
              <strong>已通过 Skill Pay 验签解锁 ✓</strong>
              <p>
                履约订单：<code>{batch.unlocked_order_no}</code> · 当前配置指纹：<code>{batch.config_hash}</code>
                {paymentProof ? " · 已签发 X-Payment-Proof 令牌" : ""}
              </p>
            </div>
            <a
              href={`/api/batches/${encodeURIComponent(batch.batch_id)}/download`}
              className="btn-primary btn-large download-btn"
              download
            >
              下载完整 5 件套交付 ZIP ↓
            </a>
          </div>
        ) : (
          <div className="paywall-box">
            <fieldset className="plan-fieldset">
              <legend>选择 Skill Pay 履约授权档位</legend>
              <div className="plan-grid">
                <label className={`plan-card ${planType === "single_batch" ? "is-selected" : ""}`}>
                  <input
                    type="radio"
                    name="skill_plan"
                    value="single_batch"
                    checked={planType === "single_batch"}
                    onChange={() => setPlanType("single_batch")}
                  />
                  <div>
                    <strong>单批次独立命名交付</strong>
                    <span className="plan-price">¥ {singleYuan}</span>
                    <small>解锁当前批次（配置指纹 {batch.config_hash}）完整 5 件套 ZIP</small>
                  </div>
                </label>

                <label className={`plan-card ${planType === "monthly_pass" ? "is-selected" : ""}`}>
                  <input
                    type="radio"
                    name="skill_plan"
                    value="monthly_pass"
                    checked={planType === "monthly_pass"}
                    onChange={() => setPlanType("monthly_pass")}
                  />
                  <div>
                    <strong>月度 Skill 履约通行证</strong>
                    <span className="plan-price">¥ {monthlyYuan}</span>
                    <small>支持修改映射与碰撞策略后无限次重算导出当前批次</small>
                  </div>
                </label>
              </div>
            </fieldset>

            <div className="form-actions">
              <button
                type="button"
                className="btn-primary btn-large"
                disabled={fulfilling}
                onClick={() => onTriggerFulfill(planType)}
              >
                {fulfilling
                  ? "正在向 /api/v1/skill/fulfill 发起请求..."
                  : `发起 Skill Pay 履约（触发 402 · ¥${planType === "monthly_pass" ? monthlyYuan : singleYuan}）`}
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
