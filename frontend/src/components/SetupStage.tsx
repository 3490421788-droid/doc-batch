import { DragEvent, FormEvent, useState } from "react";
import type { DemoPackInfo } from "../types";

interface SetupStageProps {
  demoPacks: DemoPackInfo[];
  loading: boolean;
  onLoadDemo: (packId: string) => Promise<void>;
  onUploadFiles: (params: {
    templateFile: File;
    tableFile: File;
    filenamePattern?: string;
    collisionPolicy: "auto_suffix" | "block";
  }) => Promise<void>;
  onOpenSkillGuide: () => void;
}

const SHOWCASE_SCENARIOS = [
  {
    id: "campus_offers",
    tab: "HR 校招 Offer 批量出件",
    templateName: "2026校招录用通知书_模板.docx",
    rosterName: "校招录用花名册_第二批.xlsx（6人）",
    pattern: "{部门}_{姓名}_录用通知书",
    healedCount: 3,
    outputs: [
      {
        file: "产品研发中心_林晓晴_录用通知书.docx",
        tag: "正常出件",
        tone: "ok",
        note: "跨 Run 断字 {{候选人}} 已缝合 · 粗体绿字保留",
      },
      {
        file: "AI 商业化部_张伟_录用通知书.docx",
        tag: "正常出件",
        tone: "ok",
        note: "页眉编号 HR-OFFER-OFF-2026-002 已同步填充",
      },
      {
        file: "AI 商业化部_张伟_录用通知书_2.docx",
        tag: "防撞重命名",
        tone: "warn",
        note: "同名员工自动加 _2 后缀，防止静默覆盖前者",
      },
      {
        file: "设计_体验组_陈思远_录用通知书.docx",
        tag: "路径清洗",
        tone: "warn",
        note: "部门含非法斜杠 / 已清洗为安全下划线",
      },
      {
        file: "周子涵 · 缺必填「身份证号」",
        tag: "已拦截隔离",
        tone: "err",
        note: "进入 02_异常与拦截隔离表.xlsx，绝不发出残缺 Offer",
      },
    ],
  },
  {
    id: "franchise_auth",
    tab: "连锁门店授权书（GBK CSV）",
    templateName: "门店特许授权书_模板.docx",
    rosterName: "全国门店授权清单_GBK编码.csv（4家）",
    pattern: "{授权编号}_{门店名称}_授权书",
    healedCount: 1,
    outputs: [
      {
        file: "FR-SH-01_静安寺旗舰店_授权书.docx",
        tag: "正常出件",
        tone: "ok",
        note: "自动识别 GBK 中文 CSV 编码，零乱码",
      },
      {
        file: "FR-BJ-02_朝阳_三里屯概念店_授权书.docx",
        tag: "路径清洗",
        tone: "warn",
        note: "店名含 / 符号已自动转义并保真填充加粗店名",
      },
      {
        file: "FR-HZ-03_西湖银泰店_授权书.docx",
        tag: "正常出件",
        tone: "ok",
        note: "页眉 {{授权编号}} 与正文日期区间一致",
      },
      {
        file: "FR-CD-04 · 缺必填「负责人」",
        tag: "已拦截隔离",
        tone: "err",
        note: "缺法人签章字段已拦截，守恒核对 4 = 3 + 1",
      },
    ],
  },
];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

export function SetupStage({
  demoPacks,
  loading,
  onLoadDemo,
  onUploadFiles,
  onOpenSkillGuide,
}: SetupStageProps) {
  const [activeShowcaseIdx, setActiveShowcaseIdx] = useState(0);
  const [templateFile, setTemplateFile] = useState<File | null>(null);
  const [tableFile, setTableFile] = useState<File | null>(null);
  const [dragTarget, setDragTarget] = useState<"tpl" | "tbl" | null>(null);
  const [filenamePattern, setFilenamePattern] = useState("");
  const [collisionPolicy, setCollisionPolicy] = useState<"auto_suffix" | "block">(
    "auto_suffix"
  );
  const [formError, setFormError] = useState<string | null>(null);

  const activeScenario = SHOWCASE_SCENARIOS[activeShowcaseIdx] || SHOWCASE_SCENARIOS[0];
  const primaryPackId = demoPacks[0]?.id || "campus_offers";

  const handleDrop = (kind: "tpl" | "tbl", e: DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setDragTarget(null);
    const file = e.dataTransfer.files?.[0];
    if (!file) return;
    setFormError(null);
    if (kind === "tpl") setTemplateFile(file);
    else setTableFile(file);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!templateFile || !tableFile) {
      setFormError("请先上传 1 份 .docx 模板文件与 1 份 Excel/CSV 花名册文件");
      return;
    }
    setFormError(null);
    await onUploadFiles({
      templateFile,
      tableFile,
      filenamePattern,
      collisionPolicy,
    });
  };

  return (
    <div className="landing-page">
      {/* 1. Flagship Commercial Hero + Interactive Live Transformation Showcase */}
      <section className="hero-section">
        <div className="hero-glow" aria-hidden="true" />
        <div className="container hero-layout">
          <div className="hero-left">
            <div className="hero-badges">
              <span className="pill-spotlight">Word 邮件合并终结者</span>
              <span className="pill-outline">支持 Web 工坊 + Agent Skill Pay</span>
            </div>

            <h1>
              1 份 Word 模板 + 1 张花名册
              <span className="hero-gradient-text">
                30 秒批量生成独立命名文档包
              </span>
            </h1>

            <p className="hero-lead">
              不再忍受 Word 邮件合并吐出单个大文档、手写 VBA 宏被禁用、或 AI 脚本破坏加粗字体与重名覆盖。
              <strong>上传即可免费诊断与预览</strong>，按需通过支付宝 Skill Pay 一键解锁完整审计交付包。
            </p>

            <div className="hero-cta-row">
              <button
                type="button"
                className="btn-hero-primary"
                disabled={loading}
                onClick={() => onLoadDemo(primaryPackId)}
              >
                {loading ? "正在解析演示包..." : "⚡ 15 秒体验真实校招发证包"}
              </button>
              <a href="#upload-studio" className="btn-hero-secondary">
                上传自有模板开始 →
              </a>
            </div>

            <dl className="hero-trust-strip">
              <div>
                <dt>模板版式保真</dt>
                <dd>Run 级 XML 无损缝合</dd>
              </div>
              <div>
                <dt>零重名覆盖</dt>
                <dd>自动后缀或严格拦截</dd>
              </div>
              <div>
                <dt>100% 数量守恒</dt>
                <dd>SHA-256 逐份可溯</dd>
              </div>
            </dl>
          </div>

          {/* Interactive Live Product Output Stage */}
          <aside className="showcase-card" aria-label="实时产品输出演示">
            <div className="showcase-top">
              <div className="showcase-dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <div className="showcase-tabs" role="tablist" aria-label="切换场景预览">
                {SHOWCASE_SCENARIOS.map((sc, idx) => (
                  <button
                    key={sc.id}
                    type="button"
                    role="tab"
                    aria-selected={activeShowcaseIdx === idx}
                    className={`showcase-tab ${activeShowcaseIdx === idx ? "is-active" : ""}`}
                    onClick={() => setActiveShowcaseIdx(idx)}
                  >
                    {sc.tab}
                  </button>
                ))}
              </div>
            </div>

            <div className="showcase-inputs">
              <div className="mini-source-pill">
                <span className="file-ext ext-docx">DOCX</span>
                <div>
                  <strong>{activeScenario.templateName}</strong>
                  <small>已识别跨 Run 断字 {activeScenario.healedCount} 处</small>
                </div>
              </div>
              <span className="flow-plus" aria-hidden="true">+</span>
              <div className="mini-source-pill">
                <span className="file-ext ext-xlsx">DATA</span>
                <div>
                  <strong>{activeScenario.rosterName}</strong>
                  <small>命名规则：<code>{activeScenario.pattern}</code></small>
                </div>
              </div>
            </div>

            <div className="showcase-outputs">
              <div className="outputs-header">
                <span>自动拆分独立文件 &amp; 异常门禁结果</span>
                <span className="outputs-badge">免费诊断预览</span>
              </div>
              <ul className="output-stack">
                {activeScenario.outputs.map((item) => (
                  <li key={item.file} className={`output-item tone-${item.tone}`}>
                    <div className="output-main">
                      <span className="output-file">{item.file}</span>
                      <span className={`output-tag tag-${item.tone}`}>{item.tag}</span>
                    </div>
                    <p className="output-note">{item.note}</p>
                  </li>
                ))}
              </ul>
            </div>

            <div className="showcase-footer">
              <button
                type="button"
                className="btn-showcase-launch"
                disabled={loading}
                onClick={() => onLoadDemo(activeScenario.id)}
              >
                {loading ? "正在载入工作台..." : `将「${activeScenario.tab}」载入工作台实操 →`}
              </button>
            </div>
          </aside>
        </div>
      </section>

      {/* 2. Commercial Pain-Point Contrast Strip */}
      <section id="why-docbatch" className="container section-block" aria-labelledby="contrast-heading">
        <div className="section-center-head">
          <span className="section-eyebrow">为什么团队愿意为确定性出件付费？</span>
          <h2 id="contrast-heading">告别半成品合并与隐形错漏，每份文档都经得起审计</h2>
        </div>

        <div className="contrast-grid">
          <article className="contrast-card">
            <div className="contrast-icon icon-muted" aria-hidden="true">W</div>
            <h3>传统 Word 邮件合并</h3>
            <p className="contrast-verdict verdict-bad">只能吐出 1 个大文件</p>
            <ul>
              <li>无法直接按 <code>{"{部门}_{姓名}"}</code> 拆分独立命名文件</li>
              <li>依赖 VBA 宏拆分，Mac / WPS / 企业受限环境直接失效</li>
              <li>遇到缺少身份证号的行依然硬填空白生成错件</li>
            </ul>
          </article>

          <article className="contrast-card">
            <div className="contrast-icon icon-amber" aria-hidden="true">AI</div>
            <h3>通用大模型 / 临时脚本</h3>
            <p className="contrast-verdict verdict-warn">样式破坏 + 静默丢行</p>
            <ul>
              <li>直接赋值 <code>paragraph.text</code> 抹除加粗、颜色与下划线</li>
              <li>Word 拆散的 <code>{"{{姓}}{{名}}"}</code> 跨节点占位符静默漏替换</li>
              <li>重名员工（如两个“张伟”）直接覆盖前一份文件不报错</li>
            </ul>
          </article>

          <article className="contrast-card contrast-card-featured">
            <div className="contrast-icon icon-brand" aria-hidden="true">名</div>
            <h3>名书 · DocBatch</h3>
            <p className="contrast-verdict verdict-good">确定性引擎 · 守恒可溯</p>
            <ul>
              <li>穿透正文、嵌套表格、页眉页脚与文本框，Run 级缝合零毁版</li>
              <li>清洗 <code>/ : * ?</code> 等非法路径符，重名防撞自动后缀或拦截</li>
              <li>交付独立 <code>.docx</code> + SHA-256 清单 + 拦截表 + 复用配方</li>
            </ul>
          </article>
        </div>
      </section>

      {/* 3. Tactile Dual-Dropzone Upload Studio */}
      <section id="upload-studio" className="container section-block" aria-labelledby="studio-heading">
        <div className="studio-shell">
          <div className="studio-header">
            <div>
              <span className="section-eyebrow">即传即检 · 前 3 份渲染结果免费预览</span>
              <h2 id="studio-heading">上传你的模板与花名册，立即开始</h2>
            </div>
            <div className="studio-demo-shortcuts">
              <span>或直接体验内置演示：</span>
              {demoPacks.map((pack) => (
                <button
                  key={pack.id}
                  type="button"
                  className="shortcut-pill"
                  disabled={loading}
                  onClick={() => onLoadDemo(pack.id)}
                >
                  {pack.id === "campus_offers" ? "校招 Offer 包" : "门店授权 GBK 包"}
                </button>
              ))}
            </div>
          </div>

          <form onSubmit={handleSubmit} className="studio-form" noValidate>
            <div className="dropzone-grid">
              <label
                htmlFor="template-input"
                className={`dropzone-box ${dragTarget === "tpl" ? "is-dragging" : ""} ${templateFile ? "has-file" : ""}`}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragTarget("tpl");
                }}
                onDragLeave={() => setDragTarget(null)}
                onDrop={(e) => handleDrop("tpl", e)}
              >
                <input
                  id="template-input"
                  name="template"
                  type="file"
                  accept=".docx"
                  className="visually-hidden"
                  onChange={(e) => {
                    setTemplateFile(e.target.files?.[0] || null);
                    setFormError(null);
                  }}
                />
                <span className="dropzone-badge">第 1 步 · Word 模板</span>
                {templateFile ? (
                  <div className="selected-file-info">
                    <strong>{templateFile.name}</strong>
                    <span>{formatBytes(templateFile.size)} · 点击或拖拽替换</span>
                  </div>
                ) : (
                  <div className="dropzone-prompt">
                    <strong>点击选择或拖入 .docx 模板</strong>
                    <span>需含 <code>{"{{字段名}}"}</code> 占位符，保留原排版样式</span>
                  </div>
                )}
              </label>

              <label
                htmlFor="table-input"
                className={`dropzone-box ${dragTarget === "tbl" ? "is-dragging" : ""} ${tableFile ? "has-file" : ""}`}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragTarget("tbl");
                }}
                onDragLeave={() => setDragTarget(null)}
                onDrop={(e) => handleDrop("tbl", e)}
              >
                <input
                  id="table-input"
                  name="table"
                  type="file"
                  accept=".xlsx,.xlsm,.xls,.csv,.tsv"
                  className="visually-hidden"
                  onChange={(e) => {
                    setTableFile(e.target.files?.[0] || null);
                    setFormError(null);
                  }}
                />
                <span className="dropzone-badge">第 2 步 · 数据花名册</span>
                {tableFile ? (
                  <div className="selected-file-info">
                    <strong>{tableFile.name}</strong>
                    <span>{formatBytes(tableFile.size)} · 点击或拖拽替换</span>
                  </div>
                ) : (
                  <div className="dropzone-prompt">
                    <strong>点击选择或拖入 Excel / CSV 名单</strong>
                    <span>支持 .xlsx/.xls/.csv/.tsv · 自动识别 GBK 与长编号保护</span>
                  </div>
                )}
              </label>
            </div>

            <div className="studio-config-bar">
              <div className="field-group">
                <label htmlFor="init-pattern">独立文件名表达式（可选，默认自动推荐）</label>
                <input
                  id="init-pattern"
                  name="filename_pattern"
                  type="text"
                  placeholder="例如：{序号:03d}_{部门}_{姓名}_合同"
                  value={filenamePattern}
                  onChange={(e) => setFilenamePattern(e.target.value)}
                />
              </div>

              <fieldset className="policy-fieldset">
                <legend>重名防覆盖策略</legend>
                <div className="radio-row">
                  <label className="radio-option">
                    <input
                      type="radio"
                      name="init_collision_policy"
                      value="auto_suffix"
                      checked={collisionPolicy === "auto_suffix"}
                      onChange={() => setCollisionPolicy("auto_suffix")}
                    />
                    <span>自动追加序号（_2、_3）</span>
                  </label>
                  <label className="radio-option">
                    <input
                      type="radio"
                      name="init_collision_policy"
                      value="block"
                      checked={collisionPolicy === "block"}
                      onChange={() => setCollisionPolicy("block")}
                    />
                    <span>严格拦截重名记录</span>
                  </label>
                </div>
              </fieldset>
            </div>

            {formError && (
              <div className="alert-error" role="alert">
                {formError}
              </div>
            )}

            <div className="studio-submit-row">
              <span className="privacy-note">
                全程在本地/独立工作区处理 · 不会覆盖您的原始模板与花名册
              </span>
              <button type="submit" className="btn-primary btn-large" disabled={loading}>
                {loading ? "正在穿透解析 XML 与编码..." : "免费诊断模板与命名冲突 →"}
              </button>
            </div>
          </form>
        </div>
      </section>

      {/* 4. Commercial Pricing, 5-File ZIP Showcase & Agent Skill Pay */}
      <section id="pricing" className="container section-block" aria-labelledby="pricing-heading">
        <div className="section-center-head">
          <span className="section-eyebrow">先免费核对，满意后再付费解锁完整交付</span>
          <h2 id="pricing-heading">透明定价与完整 5 件套审计交付包</h2>
        </div>

        <div className="pricing-grid">
          <article className="tier-card">
            <span className="tier-tag">免费体验层</span>
            <h3>诊断与前 3 份预览</h3>
            <div className="tier-price">¥ 0</div>
            <ul>
              <li>扫描全模板占位符与跨 Run 断字修复统计</li>
              <li>智能列映射 + 必填字段与重名碰撞预警</li>
              <li>免费查看前 3 份文档保真渲染前后对照</li>
            </ul>
            <button
              type="button"
              className="btn-secondary tier-btn"
              disabled={loading}
              onClick={() => onLoadDemo(primaryPackId)}
            >
              立即免费试用
            </button>
          </article>

          <article className="tier-card tier-card-popular">
            <span className="tier-tag tag-popular">按批按需 · 最受欢迎</span>
            <h3>单批次独立命名交付包</h3>
            <div className="tier-price">¥ 9.90 <span>/ 批</span></div>
            <ul>
              <li>导出全量独立命名 <code>.docx</code>（最高 2,000 份/批）</li>
              <li>附带逐行 SHA-256 出件清单与异常拦截隔离表</li>
              <li>附带可复用配方 JSON，下次收齐新名单一键重跑</li>
            </ul>
            <a href="#upload-studio" className="btn-primary tier-btn">
              上传文件生成并解锁
            </a>
          </article>

          <article className="tier-card">
            <span className="tier-tag">Agent / 高频团队</span>
            <h3>月度 Skill 履约通行证</h3>
            <div className="tier-price">¥ 29.90 <span>/ 月</span></div>
            <ul>
              <li>支持改名重算、切换碰撞策略反复导出不限次</li>
              <li>原生适配 Cursor / Codex / Claude Code / WorkBuddy Skill</li>
              <li>支持 HTTP 402 <code>Payment-Needed</code> 自动唤起支付</li>
            </ul>
            <button
              type="button"
              className="btn-secondary tier-btn"
              onClick={onOpenSkillGuide}
            >
              查看 Agent Skill 接入命令
            </button>
          </article>
        </div>

        <div className="bundle-strip">
          <strong>每次付费解锁，您将收到标准 5 件套 ZIP：</strong>
          <div className="bundle-pills">
            <span><code>docs/*.docx</code> 独立保真文档</span>
            <span><code>01_批量出件守恒与命名清单.xlsx</code></span>
            <span><code>02_异常与拦截隔离表.xlsx</code></span>
            <span><code>03_模板映射与命名配方.json</code></span>
            <span><code>04_批量出件验收报告.md</code></span>
          </div>
        </div>
      </section>
    </div>
  );
}
