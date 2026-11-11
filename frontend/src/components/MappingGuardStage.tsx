import { FormEvent, useMemo, useState } from "react";
import type { BatchPreviewResponse, MappingEntry } from "../types";

interface MappingGuardStageProps {
  batch: BatchPreviewResponse;
  saving: boolean;
  onApplyConfig: (payload: {
    mappings: MappingEntry[];
    filename_pattern: string;
    collision_policy: "auto_suffix" | "block";
  }) => Promise<void>;
}

const LOCATION_LABELS: Record<string, string> = {
  body_paragraph: "正文段落",
  table_cell: "表格单元格",
  nested_table_cell: "嵌套表格",
  header: "页眉",
  footer: "页脚",
  textbox: "文本框",
};

const METHOD_BADGES: Record<string, { text: string; cls: string }> = {
  exact: { text: "100% 精确", cls: "badge-ok" },
  normalized: { text: "96% 归一化", cls: "badge-ok" },
  synonym: { text: "90% 词库对齐", cls: "badge-ok" },
  type_hint: { text: "80% 类型推断", cls: "badge-warn" },
  fuzzy: { text: "相似匹配", cls: "badge-warn" },
  llm: { text: "AI 语义", cls: "badge-info" },
  manual: { text: "人工指定", cls: "badge-info" },
  unmapped: { text: "未映射", cls: "badge-err" },
};

export function MappingGuardStage({
  batch,
  saving,
  onApplyConfig,
}: MappingGuardStageProps) {
  const [mappings, setMappings] = useState<MappingEntry[]>(batch.mappings);
  const [pattern, setPattern] = useState<string>(batch.filename_pattern);
  const [collisionPolicy, setCollisionPolicy] = useState<"auto_suffix" | "block">(
    batch.collision_policy
  );

  const columnNames = useMemo(() => batch.table.columns.map((c) => c.name), [batch.table.columns]);

  // Live simulated filename using sample values from the first row
  const simulatedSampleFilename = useMemo(() => {
    const raw = (pattern || "{序号:03d}_文档").replace(/\.docx$/i, "");
    const resolved = raw.replace(/\{([^{}]+)\}/g, (_, token: string) => {
      const expr = token.trim();
      if (expr === "序号") return "1";
      const padMatch = expr.match(/^序号:0(\d+)d$/);
      if (padMatch) return "1".padStart(Number(padMatch[1]), "0");
      const mapEntry = mappings.find((m) => m.placeholder === expr);
      const colName = mapEntry?.source_column || expr;
      const col = batch.table.columns.find((c) => c.name === colName);
      const sample = col?.sample_values?.[0];
      return sample ? sample.replace(/[\\/:*?"<>|]+/g, "_") : expr;
    });
    return `${resolved.replace(/[\\/:*?"<>|]+/g, "_") || "doc_001"}.docx`;
  }, [pattern, mappings, batch.table.columns]);

  const handleColumnChange = (placeholder: string, sourceCol: string) => {
    setMappings((prev) =>
      prev.map((m) =>
        m.placeholder === placeholder
          ? {
              ...m,
              source_column: sourceCol || null,
              confidence: sourceCol ? 1.0 : 0.0,
              method: sourceCol ? "manual" : "unmapped",
            }
          : m
      )
    );
  };

  const handleRequiredToggle = (placeholder: string, required: boolean) => {
    setMappings((prev) =>
      prev.map((m) => (m.placeholder === placeholder ? { ...m, required } : m))
    );
  };

  const appendToken = (token: string) => {
    setPattern((prev) => {
      const trimmed = prev.trim();
      if (!trimmed) return token;
      return `${trimmed}_${token}`;
    });
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!pattern.trim()) return;
    await onApplyConfig({
      mappings,
      filename_pattern: pattern.trim(),
      collision_policy: collisionPolicy,
    });
  };

  return (
    <div className="container stage-stack">
      <section className="card-surface diag-banner" aria-labelledby="diag-heading">
        <div className="section-head">
          <div>
            <span className="section-eyebrow">XML 结构透视 · 已自动定位表头与编码</span>
            <h1 id="diag-heading" className="stage-h1">模板 XML 诊断与占位符对齐</h1>
            <p>
              模板：<code>{batch.template.template_filename}</code> · 花名册：
              <code>{batch.table.table_filename}</code>（编码：<strong>{batch.table.encoding}</strong>，表头第{" "}
              {batch.table.header_row_index} 行，共 {batch.table.data_row_count} 条待出件记录）
            </p>
          </div>
          <div className="kpi-pills">
            <span className="kpi-pill pill-blue">
              占位符：{batch.template.placeholders.length} 个（共 {batch.template.occurrences_total} 处）
            </span>
            <span className="kpi-pill pill-emerald">
              自动缝合跨 Run 断字：{batch.template.split_runs_repaired} 处
            </span>
          </div>
        </div>

        <div className="location-strip">
          {Object.entries(batch.template.locations_summary).map(([loc, count]) => (
            <span key={loc} className="loc-chip">
              {LOCATION_LABELS[loc] || loc}：<strong>{count}</strong> 处
            </span>
          ))}
        </div>
      </section>

      <form onSubmit={handleSubmit} className="stage-stack">
        <section className="card-surface" aria-labelledby="mapping-heading">
          <div className="section-head">
            <div>
              <h2 id="mapping-heading">1. 占位符字段对齐与必填门禁</h2>
              <p>勾选「必填门禁」的字段若为空，该记录将被隔离而不静默输出残缺文档。</p>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">模板占位符</th>
                  <th scope="col">对齐来源列</th>
                  <th scope="col">匹配方式</th>
                  <th scope="col">名册样例预览</th>
                  <th scope="col">必填门禁</th>
                </tr>
              </thead>
              <tbody>
                {mappings.map((m) => {
                  const colInfo = batch.table.columns.find((c) => c.name === m.source_column);
                  const badge = METHOD_BADGES[m.method] || METHOD_BADGES.unmapped;
                  const selectId = `map-col-${m.placeholder}`;
                  const reqId = `map-req-${m.placeholder}`;
                  return (
                    <tr key={m.placeholder}>
                      <td>
                        <code className="ph-code">{`{{${m.placeholder}}}`}</code>
                      </td>
                      <td>
                        <label htmlFor={selectId} className="visually-hidden">
                          选择 {m.placeholder} 对应的表格列
                        </label>
                        <select
                          id={selectId}
                          value={m.source_column || ""}
                          onChange={(e) => handleColumnChange(m.placeholder, e.target.value)}
                          className={!m.source_column && m.required ? "select-warn" : ""}
                        >
                          <option value="">-- 未映射（留空） --</option>
                          {columnNames.map((cn) => (
                            <option key={cn} value={cn}>
                              {cn}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td>
                        <span className={`status-badge ${badge.cls}`}>{badge.text}</span>
                      </td>
                      <td className="sample-cell">
                        {colInfo?.sample_values.length
                          ? colInfo.sample_values.join(" / ")
                          : "—"}
                      </td>
                      <td>
                        <input
                          id={reqId}
                          type="checkbox"
                          checked={m.required}
                          onChange={(e) => handleRequiredToggle(m.placeholder, e.target.checked)}
                          aria-label={`${m.placeholder} 必填门禁`}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card-surface" aria-labelledby="naming-heading">
          <div className="section-head">
            <div>
              <h2 id="naming-heading">2. 独立文件名规则与防碰撞门禁</h2>
              <p>实时预览首行数据生成的文件名，非法路径符将自动安全转换。</p>
            </div>
          </div>

          <div className="naming-builder">
            <div className="field-group">
              <label htmlFor="filename-pattern-input">
                输出文件名表达式（自动追加 <code>.docx</code>） <span aria-hidden="true">*</span>
              </label>
              <input
                id="filename-pattern-input"
                type="text"
                required
                value={pattern}
                onChange={(e) => setPattern(e.target.value)}
                aria-describedby="pattern-live-preview"
                placeholder="{序号:03d}_{部门}_{姓名}"
              />
              <div id="pattern-live-preview" className="live-filename-preview">
                <span>首行实测命名预览：</span>
                <code>{simulatedSampleFilename}</code>
              </div>
            </div>

            <div className="token-chips">
              <button
                type="button"
                className="chip-btn"
                onClick={() => appendToken("{序号:03d}")}
              >
                + {"{序号:03d}"}
              </button>
              {mappings.map((m) => (
                <button
                  key={m.placeholder}
                  type="button"
                  className="chip-btn"
                  onClick={() => appendToken(`{${m.placeholder}}`)}
                >
                  + {`{${m.placeholder}}`}
                </button>
              ))}
            </div>

            <fieldset className="policy-fieldset">
              <legend>出现重复文件名时的处理策略</legend>
              <div className="radio-row">
                <label className="radio-option">
                  <input
                    type="radio"
                    name="collision_policy"
                    value="auto_suffix"
                    checked={collisionPolicy === "auto_suffix"}
                    onChange={() => setCollisionPolicy("auto_suffix")}
                  />
                  <span>自动追加序号（如 <code>张伟_2.docx</code>）防覆盖</span>
                </label>
                <label className="radio-option">
                  <input
                    type="radio"
                    name="collision_policy"
                    value="block"
                    checked={collisionPolicy === "block"}
                    onChange={() => setCollisionPolicy("block")}
                  />
                  <span>严格拦截重名记录进入隔离表，绝不出件</span>
                </label>
              </div>
            </fieldset>
          </div>

          <div className="form-actions">
            <button type="submit" className="btn-primary btn-large" disabled={saving}>
              {saving ? "正在生成保真预览与守恒校验..." : "应用规则并生成免费预检台账 →"}
            </button>
          </div>
        </section>
      </form>
    </div>
  );
}
