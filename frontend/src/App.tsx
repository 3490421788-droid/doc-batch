import { useEffect, useState } from "react";
import {
  fetchBatch,
  fetchDemoPacks,
  loadDemoPack,
  requestSkillFulfill,
  sandboxConfirmOrder,
  updateBatchConfig,
  uploadBatchFiles,
} from "./api";
import { MappingGuardStage } from "./components/MappingGuardStage";
import { PreviewFulfillStage } from "./components/PreviewFulfillStage";
import { SetupStage } from "./components/SetupStage";
import { SkillGuideDialog } from "./components/SkillGuideDialog";
import { SkillPayDialog } from "./components/SkillPayDialog";
import { StepperRail } from "./components/StepperRail";
import { TopBar } from "./components/TopBar";
import type {
  BatchPreviewResponse,
  DemoPackInfo,
  MappingEntry,
  SkillPay402Payload,
} from "./types";

export default function App() {
  const [demoPacks, setDemoPacks] = useState<DemoPackInfo[]>([]);
  const [batch, setBatch] = useState<BatchPreviewResponse | null>(null);
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [loading, setLoading] = useState(false);
  const [fulfilling, setFulfilling] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusNote, setStatusNote] = useState<string>("");
  const [bill402, setBill402] = useState<SkillPay402Payload | null>(null);
  const [paymentProof, setPaymentProof] = useState<string | null>(null);
  const [pendingPlan, setPendingPlan] = useState<"single_batch" | "monthly_pass">(
    "single_batch"
  );
  const [guideOpen, setGuideOpen] = useState(false);

  useEffect(() => {
    fetchDemoPacks()
      .then(setDemoPacks)
      .catch(() => {
        // ignore silent startup demo fetch failures
      });
  }, []);

  const handleLoadDemo = async (packId: string) => {
    setLoading(true);
    setErrorMsg(null);
    setPaymentProof(null);
    try {
      const data = await loadDemoPack(packId);
      setBatch(data);
      setStep(2);
      setStatusNote(`已载入演示数据包，识别 ${data.template.placeholders.length} 个占位符`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "载入演示包失败");
    } finally {
      setLoading(false);
    }
  };

  const handleUploadFiles = async (params: {
    templateFile: File;
    tableFile: File;
    filenamePattern?: string;
    collisionPolicy: "auto_suffix" | "block";
  }) => {
    setLoading(true);
    setErrorMsg(null);
    setPaymentProof(null);
    try {
      const data = await uploadBatchFiles(params);
      setBatch(data);
      setStep(2);
      setStatusNote(`已完成解析，识别 ${data.template.placeholders.length} 个占位符`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "文件解析失败");
    } finally {
      setLoading(false);
    }
  };

  const handleApplyConfig = async (payload: {
    mappings: MappingEntry[];
    filename_pattern: string;
    collision_policy: "auto_suffix" | "block";
  }) => {
    if (!batch) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const updated = await updateBatchConfig(batch.batch_id, payload);
      setBatch(updated);
      setStep(3);
      setStatusNote("已更新字段映射与命名规则，免费预检台账就绪");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "更新命名规则失败");
    } finally {
      setLoading(false);
    }
  };

  const handleTriggerFulfill = async (
    planType: "single_batch" | "monthly_pass"
  ) => {
    if (!batch) return;
    setFulfilling(true);
    setErrorMsg(null);
    setPendingPlan(planType);
    try {
      const res = await requestSkillFulfill({
        batchId: batch.batch_id,
        planType,
        paymentProof,
      });
      if (res.kind === "402") {
        setBill402(res.payload);
        setStatusNote(`服务端返回 HTTP 402，已创建订单 ${res.payload.order_no}`);
      } else {
        const refreshed = await fetchBatch(batch.batch_id);
        setBatch(refreshed);
        setStatusNote(`订单 ${res.payload.order_no} 履约成功，可下载交付 ZIP`);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "发起 Skill Pay 履约失败");
    } finally {
      setFulfilling(false);
    }
  };

  const handleConfirmSandboxPay = async (orderNo: string) => {
    if (!batch) return;
    const confirmRes = await sandboxConfirmOrder(orderNo);
    setPaymentProof(confirmRes.payment_proof);
    const retryRes = await requestSkillFulfill({
      batchId: batch.batch_id,
      planType: pendingPlan,
      paymentProof: confirmRes.payment_proof,
    });
    if (retryRes.kind === "200") {
      const refreshed = await fetchBatch(batch.batch_id);
      setBatch(refreshed);
      setBill402(null);
      setStatusNote(`已携带 X-Payment-Proof 重试成功，解锁交付 ZIP`);
    }
  };

  const handleReset = () => {
    setBatch(null);
    setStep(1);
    setBill402(null);
    setPaymentProof(null);
    setErrorMsg(null);
    setStatusNote("");
  };

  return (
    <div className="app-shell">
      <TopBar
        isLanding={step === 1}
        loading={loading}
        onReset={handleReset}
        onQuickDemo={() => handleLoadDemo(demoPacks[0]?.id || "campus_offers")}
        onOpenSkillGuide={() => setGuideOpen(true)}
      />

      {batch && (
        <div className="stepper-host">
          <div className="container">
            <StepperRail
              currentStep={step}
              canVisitStep2={Boolean(batch)}
              canVisitStep3={Boolean(batch)}
              onSelectStep={setStep}
            />
          </div>
        </div>
      )}

      <main className="main-content">
        <div className="visually-hidden" role="status" aria-live="polite">
          {statusNote}
        </div>

        {errorMsg && (
          <div className="container">
            <div className="alert-error banner-error" role="alert">
              {errorMsg}
            </div>
          </div>
        )}

        {step === 1 && (
          <SetupStage
            demoPacks={demoPacks}
            loading={loading}
            onLoadDemo={handleLoadDemo}
            onUploadFiles={handleUploadFiles}
            onOpenSkillGuide={() => setGuideOpen(true)}
          />
        )}

        {step === 2 && batch && (
          <MappingGuardStage
            batch={batch}
            saving={loading}
            onApplyConfig={handleApplyConfig}
          />
        )}

        {step === 3 && batch && (
          <PreviewFulfillStage
            batch={batch}
            fulfilling={fulfilling}
            paymentProof={paymentProof}
            onBackToMapping={() => setStep(2)}
            onTriggerFulfill={handleTriggerFulfill}
          />
        )}
      </main>

      <footer className="site-footer">
        <div className="container footer-inner">
          <span>名书 · DocBatch — PAYATHON 2026 Skill Pay 主赛道作品</span>
          <span>核心 XML 修复与命名防撞引擎运行于受保护服务侧 · 支持 HTTP 402 与支付宝 Skill Pay</span>
        </div>
      </footer>

      <SkillPayDialog
        open={Boolean(bill402)}
        bill={bill402}
        onClose={() => setBill402(null)}
        onConfirmSandboxPay={handleConfirmSandboxPay}
      />

      <SkillGuideDialog open={guideOpen} onClose={() => setGuideOpen(false)} />
    </div>
  );
}
