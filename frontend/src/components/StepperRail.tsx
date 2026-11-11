interface StepperRailProps {
  currentStep: 1 | 2 | 3;
  canVisitStep2: boolean;
  canVisitStep3: boolean;
  onSelectStep: (step: 1 | 2 | 3) => void;
}

export function StepperRail({
  currentStep,
  canVisitStep2,
  canVisitStep3,
  onSelectStep,
}: StepperRailProps) {
  const steps: Array<{ id: 1 | 2 | 3; label: string; desc: string; enabled: boolean }> = [
    { id: 1, label: "1. 模板与花名册", desc: "上传 DOCX 模板与名单", enabled: true },
    { id: 2, label: "2. 映射与命名门禁", desc: "跨 Run 修复与防撞命名", enabled: canVisitStep2 },
    { id: 3, label: "3. 预览与 402 履约", desc: "免费核验与 Skill Pay 交付", enabled: canVisitStep3 },
  ];

  return (
    <nav aria-label="批处理流程" className="stepper-rail">
      <ol className="stepper-list">
        {steps.map((s) => {
          const isActive = currentStep === s.id;
          const isDone = currentStep > s.id;
          return (
            <li
              key={s.id}
              className={`stepper-item ${isActive ? "is-active" : ""} ${isDone ? "is-done" : ""}`}
            >
              <button
                type="button"
                className="stepper-btn"
                disabled={!s.enabled}
                aria-current={isActive ? "step" : undefined}
                onClick={() => onSelectStep(s.id)}
              >
                <span className="stepper-badge">{isDone ? "✓" : s.id}</span>
                <span className="stepper-text">
                  <strong>{s.label}</strong>
                  <small>{s.desc}</small>
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
