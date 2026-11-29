'use client';

import React from 'react';
import { Package } from 'lucide-react';
import { SmartRemindersSummary } from '@/types/pillvision';

interface MedicineStockBottlesProps {
  inventory: SmartRemindersSummary['inventory'];
  onSelectMedicineForInfo?: (medicineName: string) => void;
  onShowAiClick: () => void;
}

const ACCENT_PALETTE = [
  { fill: '#065f46', light: '#d1fae5', border: '#064e3b' },
  { fill: '#1e3a8a', light: '#dbeafe', border: '#172554' },
  { fill: '#b45309', light: '#fef3c7', border: '#78350f' },
  { fill: '#0f766e', light: '#ccfbf1', border: '#115e59' },
  { fill: '#6b21a8', light: '#f3e8ff', border: '#581c87' },
];

function getUnit(item: SmartRemindersSummary['inventory'][0]): 'tablets' | 'capsules' | 'bottles' {
  if (item.unit) return item.unit;
  const text = `${item.medicine_name} ${item.dosage_instruction || ''}`.toLowerCase();
  if (/(syrup|liquid|ml|bottle|drops|suspension)/.test(text)) return 'bottles';
  if (/(cap|capsule)/.test(text)) return 'capsules';
  return 'tablets';
}

function getStockStatus(item: SmartRemindersSummary['inventory'][0]): {
  label: 'Available' | 'Low Stock' | 'Almost Empty';
  badgeClass: string;
} {
  if (item.estimated_remaining_quantity <= 2 || item.estimated_days_remaining <= 1) {
    return { label: 'Almost Empty', badgeClass: 'bg-rose-100 text-rose-900 border-rose-300' };
  }
  if (item.estimated_remaining_quantity <= 5 || item.estimated_days_remaining <= 3) {
    return { label: 'Low Stock', badgeClass: 'bg-amber-100 text-amber-950 border-amber-300' };
  }
  return { label: 'Available', badgeClass: 'bg-emerald-100 text-emerald-950 border-emerald-300' };
}

const BottleIllustration: React.FC<{
  ratio: number;
  unit: 'tablets' | 'capsules' | 'bottles';
  accent: (typeof ACCENT_PALETTE)[0];
  uid: string;
}> = ({ ratio, unit, accent, uid }) => {
  const clamped = Math.max(0.08, Math.min(1, ratio));
  // Interior body area: y from 34 to 108 (height = 74)
  const fillHeight = Math.round(68 * clamped);
  const fillTopY = 106 - fillHeight;
  const tabletCount = unit === 'bottles' ? 0 : Math.max(1, Math.round(8 * clamped));

  const tabletPositions = [
    { cx: 29, cy: 99 },
    { cx: 45, cy: 99 },
    { cx: 37, cy: 89 },
    { cx: 27, cy: 83 },
    { cx: 47, cy: 82 },
    { cx: 36, cy: 73 },
    { cx: 28, cy: 64 },
    { cx: 46, cy: 64 },
  ];

  return (
    <svg
      viewBox="0 0 74 118"
      className="w-16 h-24 mx-auto drop-shadow-sm"
      role="img"
      aria-label={`${unit} bottle`}
    >
      <defs>
        <clipPath id={`clip-${uid}`}>
          <rect x="15" y="34" width="44" height="76" rx="10" />
        </clipPath>
      </defs>

      {/* Ribbed Bottle Cap */}
      <rect x="21" y="6" width="32" height="14" rx="4" fill="#0f172a" stroke="#c8a24e" strokeWidth="1.5" />
      <line x1="27" y1="8" x2="27" y2="18" stroke="#c8a24e" strokeOpacity="0.45" strokeWidth="1.2" />
      <line x1="33" y1="8" x2="33" y2="18" stroke="#c8a24e" strokeOpacity="0.45" strokeWidth="1.2" />
      <line x1="39" y1="8" x2="39" y2="18" stroke="#c8a24e" strokeOpacity="0.45" strokeWidth="1.2" />
      <line x1="45" y1="8" x2="45" y2="18" stroke="#c8a24e" strokeOpacity="0.45" strokeWidth="1.2" />

      {/* Bottle Neck */}
      <rect x="24" y="20" width="26" height="8" rx="2" fill="#e2e8f0" stroke="#94a3b8" strokeWidth="1.2" />

      {/* Translucent Bottle Body */}
      <path
        d="M24 28 L50 28 L59 37 L59 102 Q59 112 49 112 L25 112 Q15 112 15 102 L15 37 Z"
        fill="#f8fafc"
        fillOpacity="0.88"
        stroke={accent.border}
        strokeWidth="1.8"
      />

      {/* Bottle Interior Contents */}
      <g clipPath={`url(#clip-${uid})`}>
        {unit === 'bottles' ? (
          <>
            <rect
              x="15"
              y={fillTopY}
              width="44"
              height={fillHeight + 6}
              fill={accent.fill}
              fillOpacity="0.32"
            />
            <path
              d={`M15 ${fillTopY} Q37 ${fillTopY - 4} 59 ${fillTopY} L59 ${fillTopY + 5} L15 ${fillTopY + 5} Z`}
              fill={accent.fill}
              fillOpacity="0.48"
            />
          </>
        ) : (
          <>
            <rect
              x="15"
              y="40"
              width="44"
              height="70"
              fill={accent.light}
              fillOpacity="0.35"
            />
            {tabletPositions.slice(0, tabletCount).map((pos, idx) =>
              unit === 'capsules' ? (
                <g key={idx} transform={`translate(${pos.cx}, ${pos.cy}) rotate(${idx % 2 === 0 ? -25 : 22})`}>
                  <rect x="-7" y="-3.5" width="7" height="7" rx="3.5" fill={accent.fill} />
                  <rect x="0" y="-3.5" width="7" height="7" rx="3.5" fill="#f8fafc" stroke={accent.border} strokeWidth="0.9" />
                </g>
              ) : (
                <g key={idx}>
                  <ellipse
                    cx={pos.cx}
                    cy={pos.cy}
                    rx="6.2"
                    ry="4.2"
                    fill="#ffffff"
                    stroke={accent.fill}
                    strokeWidth="1.5"
                  />
                  <line
                    x1={pos.cx - 3.2}
                    y1={pos.cy}
                    x2={pos.cx + 3.2}
                    y2={pos.cy}
                    stroke={accent.fill}
                    strokeOpacity="0.55"
                    strokeWidth="1"
                  />
                </g>
              )
            )}
          </>
        )}
      </g>

      {/* Subtle Label Band & Glass Reflection */}
      <rect x="19" y="50" width="36" height="16" rx="3" fill={accent.fill} fillOpacity="0.14" stroke={accent.fill} strokeOpacity="0.35" strokeWidth="0.8" />
      <line x1="21" y1="40" x2="21" y2="100" stroke="#ffffff" strokeOpacity="0.8" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  );
};

export const MedicineStockBottles: React.FC<MedicineStockBottlesProps> = ({
  inventory,
  onSelectMedicineForInfo,
  onShowAiClick,
}) => {
  return (
    <section className="royal-card p-5 space-y-3.5" aria-label="Medicine Stock">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <h2 className="text-xl sm:text-2xl font-extrabold text-slate-900 flex items-center gap-2">
          <Package size={22} className="text-emerald-800" />
          <span>Medicine Stock</span>
        </h2>
        <span className="text-xs sm:text-sm text-slate-500 font-medium">
          Estimated from confirmed taken doses
        </span>
      </div>

      {inventory.length === 0 ? (
        <div className="p-4 rounded-2xl bg-stone-50 border border-stone-200 flex items-center justify-between gap-3 flex-wrap">
          <span className="text-sm sm:text-base text-slate-600">
            No confirmed medicine bottles yet. Show AI a prescription to track stock automatically.
          </span>
          <button
            type="button"
            onClick={onShowAiClick}
            className="px-4 py-2 rounded-xl royal-gradient text-white text-xs sm:text-sm font-bold cursor-pointer"
          >
            Show Prescription
          </button>
        </div>
      ) : (
        <div className="flex flex-row gap-3.5 overflow-x-auto pb-2 snap-x">
          {inventory.map((item, idx) => {
            const unit = getUnit(item);
            const accent = ACCENT_PALETTE[idx % ACCENT_PALETTE.length];
            const ratio =
              item.initial_quantity > 0
                ? item.estimated_remaining_quantity / item.initial_quantity
                : 0.5;
            const status = getStockStatus(item);

            return (
              <button
                key={item.schedule_id}
                type="button"
                onClick={() => onSelectMedicineForInfo?.(item.medicine_name)}
                className="min-w-[154px] sm:min-w-[168px] shrink-0 snap-start p-3.5 rounded-2xl bg-stone-50 border border-stone-200 hover:border-emerald-700 text-center space-y-2 transition cursor-pointer"
              >
                <BottleIllustration
                  ratio={ratio}
                  unit={unit}
                  accent={accent}
                  uid={item.schedule_id.replace(/[^a-zA-Z0-9]/g, '')}
                />

                <div>
                  <div className="font-extrabold text-base text-slate-900 leading-tight truncate">
                    {item.medicine_name}
                  </div>
                  {item.strength && (
                    <div className="text-xs sm:text-sm text-slate-500 font-semibold">{item.strength}</div>
                  )}
                </div>

                <div className="text-sm sm:text-base font-extrabold text-emerald-950">
                  {unit === 'bottles'
                    ? `${item.estimated_remaining_quantity} dose${item.estimated_remaining_quantity === 1 ? '' : 's'} left`
                    : `${item.estimated_remaining_quantity} ${unit}`}
                </div>

                <span
                  className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-bold border ${status.badgeClass}`}
                >
                  {status.label}
                </span>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
};
