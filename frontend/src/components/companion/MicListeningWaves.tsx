'use client';

import React from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { STILL_LEVELS } from '@/lib/audioWaves';

interface MicListeningWavesProps {
  active: boolean;
  levels?: number[];
  compact?: boolean;
  colorClass?: string;
}

export const MicListeningWaves: React.FC<MicListeningWavesProps> = ({
  active,
  levels,
  compact = false,
  colorClass = 'bg-rose-600',
}) => {
  const prefersReducedMotion = useReducedMotion();
  if (!active) return null;

  const bars = levels && levels.length > 0 ? levels : STILL_LEVELS;
  const maxPx = compact ? 22 : 34;
  const minPx = compact ? 6 : 7;

  return (
    <div
      className="inline-flex items-center gap-1"
      role="status"
      aria-label="Microphone listening waves"
    >
      {bars.map((lvl, idx) => {
        const clamped = Math.max(0.2, Math.min(1, lvl));
        const targetH = Math.round(minPx + ((clamped - 0.2) / 0.8) * (maxPx - minPx));
        return (
          <motion.span
            key={idx}
            initial={false}
            className={`w-1.5 rounded-full ${colorClass}`}
            animate={prefersReducedMotion ? { height: minPx } : { height: targetH }}
            transition={{ duration: 0.07, ease: 'easeOut' }}
            style={{ height: targetH }}
          />
        );
      })}
    </div>
  );
};
