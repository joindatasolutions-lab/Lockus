export function RouteTrace() {
  return (
    <svg className="auth-route" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true" focusable="false">
      <g stroke="currentColor" strokeLinecap="round" strokeLinejoin="round">
        <path d="M-40 760C120 700 180 560 320 540s220 90 330 20 150-210 230-250" strokeWidth="2" opacity="0.5" strokeDasharray="2 10" />
        <path d="M-40 420C80 380 150 250 300 260s200 130 320 80 120-190 260-230" strokeWidth="1.5" opacity="0.28" />
        <path d="M120 940C150 800 280 760 330 640s-10-230 120-330 240-60 380-180" strokeWidth="1.5" opacity="0.2" />
      </g>
      <g fill="currentColor">
        <circle cx="320" cy="540" r="5" /><circle cx="320" cy="540" r="16" opacity="0.2" /><circle cx="320" cy="540" r="34" opacity="0.08" />
        <circle cx="620" cy="340" r="5" /><circle cx="620" cy="340" r="16" opacity="0.2" /><circle cx="620" cy="340" r="34" opacity="0.08" />
        <circle cx="300" cy="260" r="3.5" opacity="0.6" /><circle cx="650" cy="560" r="3.5" opacity="0.6" />
      </g>
    </svg>
  );
}
