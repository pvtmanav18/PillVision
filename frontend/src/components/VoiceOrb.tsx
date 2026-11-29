'use client';

import React from 'react';
import { motion } from 'framer-motion';
import { Loader2, Mic, MicOff, Volume2 } from 'lucide-react';

export type OrbState = 'idle' | 'listening' | 'processing' | 'speaking';

interface VoiceOrbProps {
  state: OrbState;
  size?: 'md' | 'lg';
  onClick: () => void;
  ariaLabel: string;
}

export const VoiceOrb: React.FC<VoiceOrbProps> = ({
  state,
  size = 'lg',
  onClick,
  ariaLabel,
}) => {
  const dim = size === 'lg' ? 'w-28 h-28' : 'w-20 h-20';
  const iconSize = size === 'lg' ? 40 : 28;

  return (
    <div className="relative inline-flex items-center justify-center">
      {(state === 'listening' || state === 'speaking') && (
        <motion.div
          className={`absolute ${dim} rounded-full`}
          style={{
            border: '3px solid #c8a24e',
            backgroundColor: state === 'listening' ? 'rgba(190,18,60,0.14)' : 'rgba(6,78,59,0.16)',
          }}
          animate={{ scale: [1, 1.32, 1], opacity: [0.85, 0.15, 0.85] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
        />
      )}

      <motion.button
        type="button"
        whileHover={{ scale: 1.04 }}
        whileTap={{ scale: 0.96 }}
        onClick={onClick}
        aria-label={ariaLabel}
        className={`relative ${dim} rounded-full flex items-center justify-center text-white shadow-xl cursor-pointer transition-colors`}
        style={{
          background:
            state === 'listening'
              ? 'linear-gradient(135deg, #be123c 0%, #881337 100%)'
              : 'linear-gradient(135deg, #064e3b 0%, #0f172a 100%)',
          border: '3px solid #c8a24e',
        }}
      >
        {state === 'listening' && <MicOff size={iconSize} />}
        {state === 'processing' && <Loader2 size={iconSize} className="animate-spin" />}
        {state === 'speaking' && <Volume2 size={iconSize} />}
        {state === 'idle' && <Mic size={iconSize} />}
      </motion.button>
    </div>
  );
};
