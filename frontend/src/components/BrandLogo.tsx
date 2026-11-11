import { useId } from "react";

interface BrandLogoProps {
  compact?: boolean;
}

export function BrandLogo({ compact = false }: BrandLogoProps) {
  const uid = useId().replace(/:/g, "");
  const bgId = `db-bg-${uid}`;
  const accentId = `db-acc-${uid}`;

  return (
    <span className="brand-lockup">
      <svg
        width={compact ? 34 : 40}
        height={compact ? 34 : 40}
        viewBox="0 0 40 40"
        fill="none"
        aria-hidden="true"
        className="brand-mark"
      >
        <defs>
          <linearGradient id={bgId} x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#0f172a" />
            <stop offset="100%" stopColor="#1e3a8a" />
          </linearGradient>
          <linearGradient id={accentId} x1="12" y1="12" x2="34" y2="34" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#38bdf8" />
            <stop offset="100%" stopColor="#10b981" />
          </linearGradient>
        </defs>
        <rect
          x="1.5"
          y="1.5"
          width="37"
          height="37"
          rx="10"
          fill={`url(#${bgId})`}
          stroke={`url(#${accentId})`}
          strokeWidth="1.5"
        />
        <rect
          x="9"
          y="8"
          width="14"
          height="17"
          rx="2.5"
          fill="#38bdf8"
          fillOpacity="0.25"
          stroke="#7dd3fc"
          strokeWidth="1.2"
        />
        <rect x="13" y="12" width="14" height="18" rx="2.5" fill="#f8fafc" />
        <line
          x1="16"
          y1="17"
          x2="24"
          y2="17"
          stroke="#0f172a"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
        <line
          x1="16"
          y1="21"
          x2="22"
          y2="21"
          stroke="#64748b"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
        <circle cx="28" cy="27" r="6" fill={`url(#${accentId})`} />
        <path
          d="M25.5 27.1l1.7 1.7 3.4-3.6"
          stroke="#ffffff"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span className="brand-words">
        <span className="brand-zh">名书</span>
        <span className="brand-sep" aria-hidden="true" />
        <span className="brand-en">DocBatch</span>
      </span>
    </span>
  );
}
