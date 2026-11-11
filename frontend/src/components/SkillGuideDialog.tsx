import { useEffect, useRef } from "react";

interface SkillGuideDialogProps {
  open: boolean;
  onClose: () => void;
}

export function SkillGuideDialog({ open, onClose }: SkillGuideDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) dlg.showModal();
    else if (!open && dlg.open) dlg.close();
  }, [open]);

  const handleClose = () => {
    const dlg = dialogRef.current;
    if (dlg) dlg.returnValue = "";
    onClose();
  };

  return (
    <dialog
      ref={dialogRef}
      closedby="any"
      aria-labelledby="skill-guide-title"
      className="modal-dialog modal-wide"
      onClose={handleClose}
    >
      <div className="dialog-body">
        <div className="dialog-header">
          <div>
            <span className="protocol-badge">Skill Pay 架构说明</span>
            <h2 id="skill-guide-title">如何作为 Agent Skill 接入并收费履约</h2>
          </div>
          <form method="dialog">
            <button
              type="submit"
              value="close"
              className="dialog-close-btn"
              aria-label="关闭 Skill 说明弹窗"
            >
              ✕
            </button>
          </form>
        </div>

        <p className="guide-lead">
          「名书 · DocBatch」将 <code>skill/docbatch-skill/</code> 作为标准客户端技能分发给 Cursor、Codex、Claude Code、WorkBuddy、豆包工作或千问办公；核心 DOCX XML 跨节点修复与命名防撞引擎保留在云端服务端，通过 HTTP 402 实现按次/按期商业化闭环。
        </p>

        <div className="guide-grid">
          <section className="guide-card">
            <h3>1. 免费诊断（Agent 调用）</h3>
            <pre tabIndex={0}>
              <code>{`python skill/docbatch-skill/scripts/docbatch_client.py inspect \\
  --template "./合同模板.docx" \\
  --table "./花名册.xlsx"`}</code>
            </pre>
          </section>

          <section className="guide-card">
            <h3>2. 触发 402 拦截与凭证重试</h3>
            <pre tabIndex={0}>
              <code>{`# 首次请求返回 HTTP 402 + Payment-Needed + 支付短链
python skill/docbatch-skill/scripts/docbatch_client.py fulfill --batch-id db_xxx

# 用户付款取得 Payment-Proof 后携凭证重试下载 ZIP
python skill/docbatch-skill/scripts/docbatch_client.py fulfill --batch-id db_xxx --proof "<TOKEN>"`}</code>
            </pre>
          </section>
        </div>

        <div className="dialog-footer">
          <form method="dialog">
            <button type="submit" value="ok" className="btn-primary" autoFocus>
              明白了，回到工作台
            </button>
          </form>
        </div>
      </div>
    </dialog>
  );
}
