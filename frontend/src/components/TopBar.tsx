import { BrandLogo } from "./BrandLogo";

interface TopBarProps {
  isLanding: boolean;
  loading?: boolean;
  onReset: () => void;
  onQuickDemo?: () => void;
  onOpenSkillGuide: () => void;
}

export function TopBar({
  isLanding,
  loading = false,
  onReset,
  onQuickDemo,
  onOpenSkillGuide,
}: TopBarProps) {
  return (
    <header className={`topbar ${isLanding ? "topbar-dark" : "topbar-light"}`}>
      <div className="container topbar-inner">
        <button
          type="button"
          className="brand-button"
          onClick={onReset}
          aria-label="返回名书 DocBatch 首页"
        >
          <BrandLogo compact={!isLanding} />
        </button>

        <nav aria-label="主导航" className="topbar-actions">
          {isLanding && (
            <div className="nav-links">
              <a href="#why-docbatch" className="nav-anchor">核心差异</a>
              <a href="#upload-studio" className="nav-anchor">上传制作</a>
              <a href="#pricing" className="nav-anchor">套餐与交付</a>
            </div>
          )}
          <span className="track-pill">Skill Pay 主赛道 · HTTP 402</span>
          <button
            type="button"
            className="btn-ghost"
            onClick={onOpenSkillGuide}
          >
            Agent Skill 接入
          </button>
          {isLanding && onQuickDemo ? (
            <button
              type="button"
              className="btn-nav-cta"
              disabled={loading}
              onClick={onQuickDemo}
            >
              {loading ? "载入中..." : "免费体验演示"}
            </button>
          ) : (
            <button type="button" className="btn-secondary" onClick={onReset}>
              返回首页 / 新建任务
            </button>
          )}
        </nav>
      </div>
    </header>
  );
}
