import { useEffect, useRef, useState } from "react";
import type { SkillPay402Payload } from "../types";

interface SkillPayDialogProps {
  open: boolean;
  bill: SkillPay402Payload | null;
  onClose: () => void;
  onConfirmSandboxPay: (orderNo: string) => Promise<void>;
}

function decodeBase64Json(b64: string): string {
  try {
    const pad = "=".repeat((4 - (b64.length % 4)) % 4);
    const normalized = (b64 + pad).replace(/-/g, "+").replace(/_/g, "/");
    const bin = atob(normalized);
    const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
    return JSON.stringify(JSON.parse(new TextDecoder().decode(bytes)), null, 2);
  } catch {
    return b64;
  }
}

export function SkillPayDialog({
  open,
  bill,
  onClose,
  onConfirmSandboxPay,
}: SkillPayDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [paying, setPaying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && bill && !dlg.open) {
      setError(null);
      dlg.showModal();
    } else if ((!open || !bill) && dlg.open) {
      dlg.close();
    }
  }, [open, bill]);

  // Fallback light-dismiss when browser lacks native closedBy support
  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg || "closedBy" in HTMLDialogElement.prototype) return;

    const outside = (e: PointerEvent) => {
      const r = dlg.getBoundingClientRect();
      return (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      );
    };
    let pressedOutside = false;
    const onDown = (e: PointerEvent) => {
      pressedOutside = outside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOutside && outside(e)) dlg.close("dismiss");
    };
    dlg.addEventListener("pointerdown", onDown);
    dlg.addEventListener("pointerup", onUp);
    return () => {
      dlg.removeEventListener("pointerdown", onDown);
      dlg.removeEventListener("pointerup", onUp);
    };
  }, []);

  const handleClose = () => {
    const dlg = dialogRef.current;
    if (dlg) dlg.returnValue = "";
    onClose();
  };

  const handleSandboxPay = async () => {
    if (!bill) return;
    setPaying(true);
    setError(null);
    try {
      await onConfirmSandboxPay(bill.order_no);
    } catch (err) {
      setError(err instanceof Error ? err.message : "沙箱验签确认失败");
    } finally {
      setPaying(false);
    }
  };

  return (
    <dialog
      ref={dialogRef}
      closedby="any"
      aria-labelledby="skillpay-dialog-title"
      className="modal-dialog"
      onClose={handleClose}
    >
      {bill && (
        <div className="dialog-body">
          <div className="dialog-header">
            <div>
              <span className="protocol-badge">HTTP 402 · Payment Required</span>
              <h2 id="skillpay-dialog-title">支付宝 Skill Pay 授权收银台</h2>
            </div>
            <form method="dialog">
              <button
                type="submit"
                value="close"
                className="dialog-close-btn"
                aria-label="关闭收银弹窗"
              >
                ✕
              </button>
            </form>
          </div>

          <div className="bill-amount-box">
            <div>
              <span className="muted-label">应付金额（{bill.plan_type === "monthly_pass" ? "月度通行证" : "单批次履约"}）</span>
              <div className="bill-price">¥ {bill.amount_yuan}</div>
            </div>
            <div className="bill-meta-right">
              <span>订单号：<code>{bill.order_no}</code></span>
              <span>配置指纹：<code>{bill.config_hash}</code></span>
            </div>
          </div>

          <ol className="protocol-steps">
            <li>
              <strong>1. 402 支付拦截</strong>：服务端检测到请求未携带有效 <code>X-Payment-Proof</code>，已签发受保护账单与支付短链。
            </li>
            <li>
              <strong>2. 支付短链（严禁截断）</strong>：
              <div className="shortlink-row">
                <code>{bill.payment_short_link}</code>
                <a
                  href={bill.cashier_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-link"
                >
                  独立收银页 ↗
                </a>
              </div>
            </li>
            <li>
              <strong>3. 携凭证重试交付</strong>：付款验签后自动签发 HMAC 令牌，重试 <code>POST /api/v1/skill/fulfill</code> 即可下载 5 件套 ZIP。
            </li>
          </ol>

          <details className="raw-protocol-details">
            <summary>查看 HTTP 402 原始响应头（Payment-Needed）</summary>
            <pre tabIndex={0}>
              <code>{`Payment-Needed: ${bill.payment_needed_header}\n\n${decodeBase64Json(bill.payment_needed_header)}`}</code>
            </pre>
          </details>

          {error && (
            <div className="alert-error" role="alert">
              {error}
            </div>
          )}

          <div className="dialog-footer">
            <form method="dialog">
              <button type="submit" value="cancel" className="btn-secondary">
                暂不付款
              </button>
            </form>
            <button
              type="button"
              className="btn-primary"
              disabled={paying}
              onClick={handleSandboxPay}
              autoFocus
            >
              {paying ? "正在模拟支付宝验签..." : `确认付款 ¥${bill.amount_yuan} 并签发 Payment-Proof`}
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
