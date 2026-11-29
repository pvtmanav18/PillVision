'use client';

import React, { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Globe,
  History,
  Home,
  Loader2,
  Mic,
  MicOff,
  Pill,
  RotateCcw,
  Send,
  Settings,
  ShieldAlert,
  SkipForward,
  Sparkles,
  User,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { MedicineStockBottles } from '@/components/companion/MedicineStockBottles';
import { MicListeningWaves } from '@/components/companion/MicListeningWaves';
import { SettingsAndProfileModal } from '@/components/companion/SettingsAndProfileModal';
import { ShowAiModal } from '@/components/companion/ShowAiModal';
import { VisualRoutineSection } from '@/components/companion/VisualRoutineSection';
import { I18N, SUPPORTED_LANGUAGES, tr } from '@/data/i18n';
import { apiFetch } from '@/lib/api';
import { startLiveMicCapture, STILL_LEVELS, WavCaptureResult, WavRecorderHandle } from '@/lib/audioWaves';
import { describeSingleDoseQuantity } from '@/lib/doseDisplay';
import {
  ALL_CHAT_LANGUAGES,
  isWebSpeechSupported,
  MITHI_VOICE_OPTIONS,
  speakMessage,
  speakWithMithi,
  startVoiceRecognition,
  stopVoicePlayback,
} from '@/lib/voiceAdapter';
import { usePillVisionStore } from '@/store/usePillVisionStore';
import {
  CompanionResponse,
  ScheduledDose,
  SmartRemindersSummary,
} from '@/types/pillvision';

type OrbState = 'idle' | 'listening' | 'processing' | 'speaking';

interface ChatTurn {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  response?: CompanionResponse;
}

export const PillVisionApp: React.FC = () => {
  const {
    language,
    onboardingComplete,
    speechSpeed,
    elderlySimpleMode,
    highContrastMode,
    voiceResponsesEnabled,
    activeProfileId,
    activeConversationId,
    token,
    userName,
    setLanguage,
    setOnboardingComplete,
    setVoiceResponsesEnabled,
    setActiveConversationId,
  } = usePillVisionStore();

  const qc = useQueryClient();

  const [orbState, setOrbState] = useState<OrbState>('idle');
  const [interimText, setInterimText] = useState('');
  const [textQuery, setTextQuery] = useState('');
  const [chatTurns, setChatTurns] = useState<ChatTurn[]>([]);
  const [expandedTurnIds, setExpandedTurnIds] = useState<Record<string, boolean>>({});
  const [voiceBanner, setVoiceBanner] = useState<string | null>(null);
  const [showCameraModal, setShowCameraModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [settingsTab, setSettingsTab] = useState<'preferences' | 'history'>('preferences');
  const [showRadialMenu, setShowRadialMenu] = useState(false);
  const [activeReminderDose, setActiveReminderDose] = useState<ScheduledDose | null>(null);

  const stopRecRef = useRef<(() => void) | null>(null);
  const wavRecRef = useRef<WavRecorderHandle | null>(null);
  const pendingWavRef = useRef<WavCaptureResult | null>(null);
  const gotSpeechResultRef = useRef(false);
  const manualStopRef = useRef(false);
  const interimTextRef = useRef('');
  const stopFallbackTimerRef = useRef<number | null>(null);
  const [micLevels, setMicLevels] = useState<number[]>(STILL_LEVELS);
  const [isHearingSound, setIsHearingSound] = useState(false);
  const [chatSpeechLanguage, setChatSpeechLanguage] = useState<string>('auto');
  const [mithiVoice, setMithiVoice] = useState<string>('charvi');
  const [companionPersona, setCompanionPersona] = useState<'family' | 'friend' | 'relative'>('family');
  const effectiveChatLanguage = chatSpeechLanguage === 'sync' ? language : chatSpeechLanguage;
  const conversationRef = useRef<HTMLElement | null>(null);
  const radialMenuRef = useRef<HTMLDivElement | null>(null);
  const radialTriggerRef = useRef<HTMLButtonElement | null>(null);
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    if (!showRadialMenu) return;

    const handlePointerDown = (e: MouseEvent | TouchEvent) => {
      if (radialMenuRef.current && !radialMenuRef.current.contains(e.target as Node)) {
        setShowRadialMenu(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setShowRadialMenu(false);
        radialTriggerRef.current?.focus();
      }
    };

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('touchstart', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('touchstart', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [showRadialMenu]);

  const openSettingsSection = (section: 'preferences' | 'history') => {
    setSettingsTab(section);
    setShowRadialMenu(false);
    setShowSettingsModal(true);
  };

  const { data: doses = [] } = useQuery<ScheduledDose[]>({
    queryKey: ['today-doses', activeProfileId],
    queryFn: () => apiFetch(`/reminders/today?profile_id=${activeProfileId}`, {}, token),
  });

  const { data: smartSummary } = useQuery<SmartRemindersSummary>({
    queryKey: ['smart-summary', activeProfileId],
    queryFn: () => apiFetch(`/reminders/smart-summary?profile_id=${activeProfileId}`, {}, token),
  });

  const refreshRoutineData = () => {
    qc.invalidateQueries({ queryKey: ['today-doses', activeProfileId] });
    qc.invalidateQueries({ queryKey: ['smart-summary', activeProfileId] });
  };

  const askCompanion = async (
    message: string,
    isVoice: boolean,
    confidence = 0.92,
    medicineName?: string,
    languageOverride?: string
  ) => {
    if (!message.trim()) return;
    setVoiceBanner(null);
    const userTurn: ChatTurn = { id: `u-${Date.now()}`, role: 'user', text: message };
    setChatTurns((prev) => [...prev, userTurn]);
    setOrbState('processing');

    try {
      const resp = await apiFetch<CompanionResponse>(
        '/companion/ask',
        {
          method: 'POST',
          body: JSON.stringify({
            message,
            language: languageOverride || effectiveChatLanguage,
            profile_id: activeProfileId,
            conversation_id: activeConversationId,
            medicine_name: medicineName || null,
            companion_persona: companionPersona,
            is_voice_input: isVoice,
            speech_confidence: confidence,
          }),
        },
        token
      );
      setActiveConversationId(resp.conversation_id);
      const aiTurn: ChatTurn = {
        id: `a-${Date.now()}`,
        role: 'assistant',
        text: resp.concise_summary || resp.answer,
        response: resp,
      };
      setChatTurns((prev) => [...prev, aiTurn]);

      if (resp.suggested_action === 'open_scanner') {
        setShowCameraModal(true);
      }

      if (voiceResponsesEnabled) {
        setOrbState('speaking');
        void speakWithMithi({
          text: resp.concise_summary || resp.answer,
          language: resp.detected_language,
          voice: mithiVoice,
          speed: resp.speaking_speed,
          token,
          onEnd: () => setOrbState('idle'),
        });
      } else {
        setOrbState('idle');
      }
    } catch (err: any) {
      setOrbState('idle');
      setVoiceBanner(err.message || 'Could not reach PillVision backend.');
    }
  };

  const cleanupMicStream = () => {
    if (stopFallbackTimerRef.current !== null) {
      window.clearTimeout(stopFallbackTimerRef.current);
      stopFallbackTimerRef.current = null;
    }
    if (wavRecRef.current) {
      try {
        wavRecRef.current.stop();
      } catch {
        // ignore
      }
      wavRecRef.current = null;
    }
    setIsHearingSound(false);
    setMicLevels(STILL_LEVELS);
  };

  const transcribeCapturedWav = async (wavRes: WavCaptureResult | null) => {
    pendingWavRef.current = null;
    if (!wavRes || wavRes.blob.size <= 44 || (!wavRes.heardSound && wavRes.durationMs < 350)) {
      setOrbState('idle');
      setVoiceBanner('Did not catch any speech. Tap the Microphone button and speak clearly.');
      return;
    }
    setOrbState('processing');
    try {
      const fd = new FormData();
      fd.append('audio', wavRes.blob, 'voice_query.wav');
      fd.append('language', effectiveChatLanguage);
      const res = await apiFetch<{ transcript: string; detected_language?: string | null; use_browser?: boolean }>(
        '/companion/transcribe',
        { method: 'POST', body: fd },
        token
      );
      const heard = (res.transcript || '').trim();
      if (res.use_browser || !heard) {
        if (interimTextRef.current.trim()) {
          const fallbackText = interimTextRef.current.trim();
          interimTextRef.current = '';
          setInterimText('');
          await askCompanion(fallbackText, true, 0.85);
          return;
        }
      }
      if (heard) {
        const langHint =
          effectiveChatLanguage === 'auto' && res.detected_language
            ? res.detected_language
            : effectiveChatLanguage;
        await askCompanion(heard, true, 0.9, undefined, langHint);
      } else {
        setOrbState('idle');
        setVoiceBanner('Did not catch clear words. Tap the Microphone button and speak clearly.');
      }
    } catch (err: any) {
      setOrbState('idle');
      setVoiceBanner(
        err?.message ||
          'Local speech transcription is unavailable here. Type your question below — spoken replies and visual cards work normally.'
      );
    }
  };

  const stopListeningAndFinalize = () => {
    manualStopRef.current = true;
    const wavResult = wavRecRef.current ? wavRecRef.current.stop() : null;
    wavRecRef.current = null;
    setIsHearingSound(false);
    setMicLevels(STILL_LEVELS);

    if (stopRecRef.current && interimTextRef.current.trim()) {
      pendingWavRef.current = wavResult;
      const stopSpeech = stopRecRef.current;
      stopRecRef.current = null;
      stopSpeech();
      stopFallbackTimerRef.current = window.setTimeout(() => {
        stopFallbackTimerRef.current = null;
        if (!gotSpeechResultRef.current && pendingWavRef.current) {
          gotSpeechResultRef.current = true;
          void transcribeCapturedWav(pendingWavRef.current);
        }
      }, 250);
      return;
    }

    if (stopRecRef.current) {
      const stopSpeech = stopRecRef.current;
      stopRecRef.current = null;
      gotSpeechResultRef.current = true;
      stopSpeech();
    }
    setInterimText('');
    interimTextRef.current = '';
    void transcribeCapturedWav(wavResult);
  };

  const handleTalkTap = async () => {
    if (orbState === 'listening') {
      stopListeningAndFinalize();
      return;
    }
    if (orbState === 'speaking') {
      stopVoicePlayback();
      setOrbState('idle');
      return;
    }

    const webSpeechAvailable = isWebSpeechSupported();
    const getUserMediaAvailable =
      typeof navigator !== 'undefined' && typeof navigator.mediaDevices?.getUserMedia === 'function';

    if (!webSpeechAvailable && !getUserMediaAvailable) {
      setVoiceBanner(
        'Microphone capture is unavailable in this browser. Type your question below — spoken replies and visual cards work normally.'
      );
      conversationRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    gotSpeechResultRef.current = false;
    manualStopRef.current = false;
    pendingWavRef.current = null;
    interimTextRef.current = '';
    setVoiceBanner(null);
    setInterimText('');
    setMicLevels(STILL_LEVELS);
    setIsHearingSound(false);
    setOrbState('listening');

    const runWebSpeechInAuto = true;

    if (getUserMediaAvailable) {
      try {
        wavRecRef.current = await startLiveMicCapture(
          (lvls, heard) => {
            setMicLevels(lvls);
            setIsHearingSound(heard);
          },
          {
            // Auto-submit smoothly ~1.7s after user pauses following spoken words
            silenceStopMs: 1700,
            onAutoSilence: () => {
              if (!gotSpeechResultRef.current && !interimTextRef.current.trim()) {
                stopListeningAndFinalize();
              }
            },
          }
        );
      } catch {
        wavRecRef.current = null;
        if (!webSpeechAvailable) {
          setOrbState('idle');
          setVoiceBanner(
            'Microphone access was denied or unavailable. Type your question below — spoken replies and visual cards work normally.'
          );
          conversationRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
          return;
        }
      }
    }

    if (webSpeechAvailable && (runWebSpeechInAuto || !wavRecRef.current)) {
      stopRecRef.current = startVoiceRecognition({
        language: effectiveChatLanguage === 'auto' ? language : effectiveChatLanguage,
        onInterim: (t) => {
          interimTextRef.current = t;
          setInterimText(t);
        },
        onResult: (finalTxt, conf) => {
          if (gotSpeechResultRef.current) return;
          gotSpeechResultRef.current = true;
          stopRecRef.current = null;
          pendingWavRef.current = null;
          interimTextRef.current = '';
          setInterimText('');
          cleanupMicStream();
          void askCompanion(finalTxt, true, conf);
        },
        onError: (reason) => {
          if (gotSpeechResultRef.current) return;
          stopRecRef.current = null;
          if (wavRecRef.current) {
            if (reason === 'no-speech' && wavRecRef.current.hasHeardSound()) {
              stopListeningAndFinalize();
            }
            return;
          }
          setOrbState('idle');
          if (reason !== 'aborted') {
            setVoiceBanner(
              `Could not hear clearly (${reason}). Tap the Microphone button to repeat, or type below.`
            );
          }
        },
        onEnd: () => {
          stopRecRef.current = null;
          if (gotSpeechResultRef.current) return;
          if (manualStopRef.current && pendingWavRef.current) {
            gotSpeechResultRef.current = true;
            if (stopFallbackTimerRef.current !== null) {
              window.clearTimeout(stopFallbackTimerRef.current);
              stopFallbackTimerRef.current = null;
            }
            void transcribeCapturedWav(pendingWavRef.current);
            return;
          }
          if (!wavRecRef.current) {
            setOrbState((prev) => (prev === 'listening' ? 'idle' : prev));
          }
        },
      });
    }
  };

  const handleHomeTap = () => {
    setShowCameraModal(false);
    setShowSettingsModal(false);
    setShowRadialMenu(false);
    if (typeof window !== 'undefined') {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  };

  const handleDoseResponse = async (doseId: string, action: 'taken' | 'skipped' | 'remind_later') => {
    await apiFetch(
      `/reminders/doses/${doseId}/respond`,
      { method: 'POST', body: JSON.stringify({ action }) },
      token
    );
    setActiveReminderDose(null);
    refreshRoutineData();
  };

  return (
    <div
      className={`min-h-screen flex flex-col ${highContrastMode ? 'high-contrast-mode' : ''} ${elderlySimpleMode ? 'elderly-large' : ''
        }`}
    >
      {/* Top Navigation Bar + Upper-Right Radial Settings Menu */}
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-stone-200 px-4 py-3">
        <div className="max-w-4xl mx-auto flex items-center justify-between gap-2.5 sm:gap-3 flex-wrap">
          <div className="flex items-center gap-3 order-1">
            <div className="w-11 h-11 rounded-xl royal-gradient gold-ring flex items-center justify-center text-amber-300 shadow shrink-0">
              <Pill size={24} />
            </div>
            <div>
              <div className="font-extrabold text-lg leading-tight text-slate-900">
                {tr(I18N.brand.name, language)}
              </div>
              <div className="text-xs text-slate-500">{tr(I18N.brand.tagline, language)}</div>
            </div>
          </div>

          {/* Language Switcher */}
          <div className="flex items-center gap-2 flex-wrap order-3 sm:order-2 sm:ml-auto">
            <div className="inline-flex rounded-full border border-stone-300 bg-stone-100 p-0.5">
              {SUPPORTED_LANGUAGES.map((l) => (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => setLanguage(l.id)}
                  className={`px-2.5 py-1 rounded-full text-xs font-bold cursor-pointer ${language === l.id ? 'royal-gradient text-white' : 'text-slate-600'
                    }`}
                >
                  {l.id.toUpperCase()}
                </button>
              ))}
            </div>
          </div>

          {/* Compact Animated Radial Settings Menu Trigger (Upper-Right Corner) */}
          <div ref={radialMenuRef} className="relative order-2 sm:order-3 ml-auto sm:ml-0 shrink-0">
            <motion.button
              ref={radialTriggerRef}
              type="button"
              whileHover={prefersReducedMotion ? undefined : { scale: 1.05 }}
              whileTap={prefersReducedMotion ? undefined : { scale: 0.94 }}
              onClick={() => setShowRadialMenu((prev) => !prev)}
              aria-haspopup="menu"
              aria-expanded={showRadialMenu}
              aria-controls="radial-settings-menu"
              aria-label={showRadialMenu ? 'Close settings menu' : 'Open settings radial menu'}
              title={`${userName} — Menu`}
              className="relative z-50 w-11 h-11 rounded-full royal-gradient border-2 border-[#c8a24e] text-[#fcfbf7] shadow-md flex items-center justify-center cursor-pointer transition-shadow hover:shadow-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-700 focus-visible:ring-offset-2"
            >
              <motion.span
                animate={
                  prefersReducedMotion
                    ? undefined
                    : { rotate: showRadialMenu ? 90 : 0 }
                }
                transition={{ duration: 0.2, ease: 'easeOut' }}
                className="flex items-center justify-center"
              >
                {showRadialMenu ? <X size={20} /> : <Settings size={20} />}
              </motion.span>
            </motion.button>

            <AnimatePresence>
              {showRadialMenu && (
                <div
                  id="radial-settings-menu"
                  role="menu"
                  aria-label="Account and history options"
                  className="absolute top-0 right-0 z-50 pointer-events-none"
                >
                  {/* Subtle radial halo linking trigger to the two floating options */}
                  <motion.div
                    initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, scale: 0.6 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, scale: 0.7 }}
                    transition={{ duration: prefersReducedMotion ? 0.05 : 0.2 }}
                    className="absolute -top-2 -right-2 w-28 h-28 rounded-bl-full bg-emerald-950/5 border-b border-l border-emerald-900/15 backdrop-blur-[2px]"
                  />

                  {/* Option 1: History (upper-left arc position inward from upper-right) */}
                  <motion.button
                    type="button"
                    role="menuitem"
                    aria-label="History"
                    onClick={() => openSettingsSection('history')}
                    initial={
                      prefersReducedMotion
                        ? { opacity: 1, x: -72, y: 14, scale: 1 }
                        : { opacity: 0, x: 0, y: 0, scale: 0.4 }
                    }
                    animate={{ opacity: 1, x: -72, y: 14, scale: 1 }}
                    exit={
                      prefersReducedMotion
                        ? { opacity: 0, x: -72, y: 14, scale: 1 }
                        : { opacity: 0, x: 0, y: 0, scale: 0.4 }
                    }
                    whileHover={prefersReducedMotion ? undefined : { scale: 1.08 }}
                    whileTap={prefersReducedMotion ? undefined : { scale: 0.94 }}
                    transition={{ type: 'spring', stiffness: 420, damping: 26 }}
                    className="pointer-events-auto absolute top-0 right-0 w-11 h-11 rounded-full bg-emerald-800 hover:bg-emerald-900 border border-[#c8a24e]/75 text-[#fcfbf7] shadow-lg flex items-center justify-center cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-700"
                  >
                    <History size={18} />
                    <span className="absolute top-full mt-1 px-2 py-0.5 rounded-full bg-slate-900/90 text-[#fcfbf7] text-[10px] font-bold tracking-wide shadow whitespace-nowrap">
                      History
                    </span>
                  </motion.button>

                  {/* Option 2: Profile (diagonal down-left arc position inward from upper-right) */}
                  <motion.button
                    type="button"
                    role="menuitem"
                    aria-label="Profile"
                    onClick={() => openSettingsSection('preferences')}
                    initial={
                      prefersReducedMotion
                        ? { opacity: 1, x: -16, y: 70, scale: 1 }
                        : { opacity: 0, x: 0, y: 0, scale: 0.4 }
                    }
                    animate={{ opacity: 1, x: -16, y: 70, scale: 1 }}
                    exit={
                      prefersReducedMotion
                        ? { opacity: 0, x: -16, y: 70, scale: 1 }
                        : { opacity: 0, x: 0, y: 0, scale: 0.4 }
                    }
                    whileHover={prefersReducedMotion ? undefined : { scale: 1.08 }}
                    whileTap={prefersReducedMotion ? undefined : { scale: 0.94 }}
                    transition={{ type: 'spring', stiffness: 420, damping: 26, delay: prefersReducedMotion ? 0 : 0.04 }}
                    className="pointer-events-auto absolute top-0 right-0 w-11 h-11 rounded-full bg-emerald-800 hover:bg-emerald-900 border border-[#c8a24e]/75 text-[#fcfbf7] shadow-lg flex items-center justify-center cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-700"
                  >
                    <User size={18} />
                    <span className="absolute top-full mt-1 px-2 py-0.5 rounded-full bg-slate-900/90 text-[#fcfbf7] text-[10px] font-bold tracking-wide shadow whitespace-nowrap">
                      Profile
                    </span>
                  </motion.button>
                </div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </header>

      {/* Main Content Hierarchy (with safe padding above fixed bottom nav) */}
      <main className="flex-1 max-w-4xl w-full mx-auto px-4 pt-5 pb-36 space-y-5">
        {/* Compact Medical Safety Disclaimer */}
        <div className="p-3.5 rounded-2xl bg-emerald-950/5 border border-emerald-900/15 flex items-start gap-2.5 text-sm sm:text-base text-emerald-950 font-medium">
          <ShieldAlert size={20} className="shrink-0 mt-0.5 text-emerald-800" />
          <span>{tr(I18N.brand.safetyBanner, language)}</span>
        </div>

        {/* 1. Medicine Stock Represented by Bottles */}
        <MedicineStockBottles
          inventory={smartSummary?.inventory ?? []}
          onSelectMedicineForInfo={(medName) =>
            askCompanion(`What is ${medName} used for?`, false, 0.95, medName)
          }
          onShowAiClick={() => setShowCameraModal(true)}
        />

        {/* 2. Medicine Routine (1 Row x 3 Columns) & 3. Compact Reminders */}
        <VisualRoutineSection
          doses={doses}
          smartSummary={smartSummary}
          onRespondDose={handleDoseResponse}
          onTriggerReminderModal={(d) => {
            setActiveReminderDose(d);
            if (voiceResponsesEnabled) {
              void speakWithMithi({
                text: `${tr(I18N.reminder.morningPrompt, language)} ${d.medicine_name}. ${describeSingleDoseQuantity(d, language).label}`,
                language,
                voice: mithiVoice,
                speed: speechSpeed,
                token,
              });
            }
          }}
          onShowAiClick={() => setShowCameraModal(true)}
        />

        {/* 4. AI Conversation */}
        <section
          ref={conversationRef}
          className="royal-card p-5 sm:p-6 space-y-4"
          aria-label="AI Conversation"
        >
          <div className="space-y-3">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <h1 className="text-2xl sm:text-[1.65rem] font-extrabold text-slate-900 leading-snug">
                  {tr(I18N.home.greeting, language)}
                </h1>
                <p className="text-sm text-slate-500 mt-1">
                  Tap the Microphone below to talk, or type your question here.
                </p>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={() => {
                    setOrbState('speaking');
                    void speakWithMithi({
                      text: tr(I18N.home.greeting, language),
                      language,
                      voice: mithiVoice,
                      speed: speechSpeed,
                      token,
                      onEnd: () => setOrbState('idle'),
                    });
                  }}
                  className="p-2.5 rounded-full bg-amber-50 border border-amber-400/50 text-emerald-950 cursor-pointer"
                  aria-label="Hear greeting"
                >
                  <Volume2 size={18} />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (voiceResponsesEnabled) {
                      stopVoicePlayback();
                      if (orbState === 'speaking') setOrbState('idle');
                    }
                    setVoiceResponsesEnabled(!voiceResponsesEnabled);
                  }}
                  className="p-2.5 rounded-full border border-stone-300 bg-white text-slate-700 cursor-pointer"
                  aria-label="Toggle spoken responses"
                >
                  {voiceResponsesEnabled ? <Volume2 size={18} /> : <VolumeX size={18} />}
                </button>
              </div>
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              <select
                aria-label="AI Chat & Voice Language"
                value={chatSpeechLanguage}
                onChange={(e) => setChatSpeechLanguage(e.target.value)}
                className="px-2.5 py-1.5 rounded-full border border-stone-300 bg-white text-xs font-bold text-slate-800 cursor-pointer"
                title="AI Voice & Answer Language (supports all 10 languages)"
              >
                <option value="auto">Auto (Match Question Language)</option>
                <option value="sync">Match App ({language.toUpperCase()})</option>
                {ALL_CHAT_LANGUAGES.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} ({l.native})
                  </option>
                ))}
              </select>
              <select
                aria-label="Companion Tone"
                value={companionPersona}
                onChange={(e) => setCompanionPersona(e.target.value as 'family' | 'friend' | 'relative')}
                className="px-2.5 py-1.5 rounded-full border border-stone-300 bg-emerald-50 text-xs font-bold text-emerald-950 cursor-pointer"
                title="AI Companion Persona (Family, Friend, or Caring Relative)"
              >
                <option value="family">Tone · Family Member</option>
                <option value="friend">Tone · Close Friend</option>
                <option value="relative">Tone · Caring Relative</option>
              </select>
              <select
                aria-label="Mithi Voice Speaker"
                value={mithiVoice}
                onChange={(e) => setMithiVoice(e.target.value)}
                className="px-2.5 py-1.5 rounded-full border border-stone-300 bg-amber-50 text-xs font-bold text-emerald-950 cursor-pointer"
                title="Mithi v2 Flash Voice"
              >
                {MITHI_VOICE_OPTIONS.map((v) => (
                  <option key={v.id} value={v.id}>
                    Mithi · {v.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Live Voice State Indicator */}
          {(orbState !== 'idle' || interimText || voiceBanner) && (
            <div className="space-y-2">
              {orbState !== 'idle' && (
                <div className="p-3.5 rounded-xl bg-emerald-950/5 border border-emerald-800/20 text-sm sm:text-base font-bold text-emerald-950 flex items-center justify-between gap-3 flex-wrap">
                  {orbState === 'listening' && (
                    <>
                      <div className="flex items-center gap-2.5">
                        <span
                          className={`w-2.5 h-2.5 rounded-full bg-rose-600 ${isHearingSound ? 'animate-ping' : ''
                            }`}
                        />
                        <span>
                          {isHearingSound
                            ? 'Hearing your voice... tap Mic or Done when finished'
                            : 'Mic is on — speak naturally, waves move when you speak'}
                        </span>
                      </div>
                      <MicListeningWaves active levels={micLevels} />
                    </>
                  )}
                  {orbState === 'processing' && (
                    <div className="flex items-center gap-2">
                      <Loader2 size={18} className="animate-spin text-emerald-800" />
                      <span>Thinking with verified references...</span>
                    </div>
                  )}
                  {orbState === 'speaking' && (
                    <div className="flex items-center gap-2">
                      <Volume2 size={18} className="text-emerald-800" />
                      <span>Speaking with Mithi ({mithiVoice})... tap Mic to stop</span>
                    </div>
                  )}
                </div>
              )}

              {interimText && (
                <div className="p-3 rounded-xl bg-stone-100 text-sm sm:text-base font-semibold text-slate-800">
                  Heard: “{interimText}”
                </div>
              )}

              {voiceBanner && (
                <div className="p-3 rounded-xl bg-amber-50 border border-amber-300 text-sm text-amber-950">
                  {voiceBanner}
                </div>
              )}
            </div>
          )}

          {/* Everyday Quick Chips */}
          <div className="flex flex-wrap gap-2">
            {[
              'Which medicine did I take today?',
              'How many medicines do I have left?',
              'What medicine should I take after lunch?',
              'What is Glycomet used for?',
              'Mujhe meri BP ki medicine kab leni hai?',
            ].map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => askCompanion(q, false)}
                className="px-3.5 py-2 rounded-xl bg-stone-50 border border-stone-300 text-xs sm:text-sm font-semibold hover:border-emerald-700 cursor-pointer"
              >
                {q}
              </button>
            ))}
          </div>

          {/* Text Input Fallback */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const q = textQuery;
              setTextQuery('');
              askCompanion(q, false);
            }}
            className="flex gap-2"
          >
            <input
              type="text"
              value={textQuery}
              onChange={(e) => setTextQuery(e.target.value)}
              placeholder="Ask in any language (Hindi, English, Gujarati, Marathi, Tamil, Telugu, Bengali, Kannada, Malayalam, Punjabi)..."
              className="flex-1 px-4 py-3 rounded-xl border border-stone-300 bg-white text-sm"
            />
            <button
              type="submit"
              className="px-5 py-3 rounded-xl royal-gradient text-white font-bold inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Send size={16} /> Ask
            </button>
          </form>

          {/* Conversation Messages */}
          {chatTurns.length > 0 && (
            <div className="space-y-3 pt-2 border-t border-stone-200">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase text-slate-500">Recent Replies</span>
                <button
                  type="button"
                  onClick={() => setChatTurns([])}
                  className="text-xs font-bold text-slate-500 underline cursor-pointer"
                >
                  Clear
                </button>
              </div>

              {chatTurns.map((turn) => {
                const resp = turn.response;
                const isExpanded = Boolean(expandedTurnIds[turn.id]);
                return (
                  <div
                    key={turn.id}
                    className={`p-4 rounded-2xl ${turn.role === 'user'
                      ? 'bg-stone-100 border border-stone-200 ml-6'
                      : resp?.is_emergency
                        ? 'bg-rose-50 border-2 border-rose-500 text-rose-950 mr-4'
                        : 'bg-emerald-50/70 border border-emerald-800/25 mr-4'
                      }`}
                  >
                    <div className="text-xs font-bold uppercase text-slate-500 mb-1">
                      {turn.role === 'user' ? userName : 'PillVision'}
                    </div>
                    <p className="text-sm sm:text-base text-slate-900 whitespace-pre-line">
                      {isExpanded && resp ? resp.answer : turn.text}
                    </p>

                    {resp && (
                      <div className="mt-3 space-y-2">
                        {resp.medicine_card && (
                          <div className="p-3.5 rounded-xl bg-white border border-emerald-800/20 space-y-1.5">
                            <div className="font-extrabold text-emerald-950 flex items-center gap-1.5">
                              <Pill size={16} />
                              <span>
                                {resp.medicine_card.brand_name} ({resp.medicine_card.generic_name}{' '}
                                {resp.medicine_card.strength})
                              </span>
                            </div>
                            <div className="text-xs text-slate-700">
                              <strong>Common Uses:</strong> {resp.medicine_card.common_uses.join(' ')}
                            </div>
                            {isExpanded && (
                              <div className="text-xs text-amber-950 bg-amber-50 p-2 rounded-lg">
                                <strong>Precautions:</strong> {resp.medicine_card.precautions.join(' ')}
                              </div>
                            )}
                          </div>
                        )}

                        <div className="flex items-center gap-2 flex-wrap">
                          <button
                            type="button"
                            onClick={() => {
                              setOrbState('speaking');
                              void speakWithMithi({
                                text: resp.answer,
                                language: resp.detected_language,
                                voice: mithiVoice,
                                speed: speechSpeed,
                                token,
                                onEnd: () => setOrbState('idle'),
                              });
                            }}
                            className="px-3 py-1.5 rounded-lg bg-white border border-stone-300 text-xs font-bold inline-flex items-center gap-1 cursor-pointer"
                          >
                            <RotateCcw size={13} /> Speak Again (Mithi)
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedTurnIds((prev) => ({ ...prev, [turn.id]: !isExpanded }))
                            }
                            className="px-3 py-1.5 rounded-lg bg-white border border-stone-300 text-xs font-bold inline-flex items-center gap-1 cursor-pointer"
                          >
                            {isExpanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                            {isExpanded ? 'Less Detail' : 'More Detail'}
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </main>

      {/* Floating Live Listening Waves Banner above bottom dock while Microphone is active */}
      <AnimatePresence>
        {orbState === 'listening' && (
          <motion.div
            initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, y: 12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8, scale: 0.96 }}
            className="fixed bottom-[98px] inset-x-0 z-40 flex justify-center px-4 pointer-events-none"
          >
            <div className="pointer-events-auto max-w-md w-full px-4 py-2.5 rounded-2xl bg-white/95 backdrop-blur-md border-2 border-rose-500/60 shadow-xl flex items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <MicListeningWaves active levels={micLevels} compact />
                <div className="min-w-0">
                  <div className="text-xs font-extrabold uppercase tracking-wide text-rose-700">
                    {isHearingSound ? 'Listening to you...' : 'Mic Ready (Silent)'}
                  </div>
                  <div className="text-sm font-semibold text-slate-900 truncate">
                    {interimText
                      ? `“${interimText}”`
                      : isHearingSound
                        ? 'Capturing speech — tap Done to send'
                        : 'Speak naturally — waves stay still until sound'}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={handleTalkTap}
                className="px-3 py-1.5 rounded-xl bg-rose-700 text-white text-xs font-bold shrink-0 cursor-pointer"
              >
                Done
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 5. Floating Horizontal Dock Navigation: Microphone (62px) — Raised Home (56px) — Camera (62px) */}
      <nav
        aria-label="Primary Voice and Camera Navigation"
        className="fixed bottom-0 inset-x-0 z-40 pointer-events-none flex justify-center px-4"
        style={{ paddingBottom: 'max(0.75rem, env(safe-area-inset-bottom))' }}
      >
        <div className="pointer-events-auto relative flex items-center justify-between gap-4 w-full max-w-[300px] h-[72px] px-2 rounded-full bg-[#fcfbf7]/95 backdrop-blur-md border border-stone-200/90 shadow-[0_12px_32px_rgba(15,23,42,0.16)]">
          {/* Left: Microphone (62px) inside left end of horizontal dock */}
          <div className="relative flex items-center justify-center shrink-0">
            {orbState === 'listening' && isHearingSound && !prefersReducedMotion && (
              <>
                <motion.div
                  className="absolute w-[62px] h-[62px] rounded-full border-2 border-rose-500/70 bg-rose-500/15 pointer-events-none"
                  animate={{ scale: [1, 1.38, 1], opacity: [0.85, 0.08, 0.85] }}
                  transition={{ duration: 1.3, repeat: Infinity, ease: 'easeInOut' }}
                />
                <motion.div
                  className="absolute w-[62px] h-[62px] rounded-full border-2 border-amber-400/80 pointer-events-none"
                  animate={{ scale: [1.08, 1.56, 1.08], opacity: [0.7, 0.05, 0.7] }}
                  transition={{ duration: 1.6, delay: 0.25, repeat: Infinity, ease: 'easeInOut' }}
                />
              </>
            )}
            <motion.button
              type="button"
              whileHover={prefersReducedMotion ? undefined : { scale: 1.05 }}
              whileTap={prefersReducedMotion ? undefined : { scale: 0.94 }}
              onClick={handleTalkTap}
              aria-label={tr(I18N.home.talkToAiTitle, language)}
              aria-pressed={orbState === 'listening' || orbState === 'speaking'}
              title={tr(I18N.home.talkToAiTitle, language)}
              className="relative w-[62px] h-[62px] rounded-full flex items-center justify-center text-[#fcfbf7] shadow-lg cursor-pointer border-2 border-[#c8a24e] focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-700 focus-visible:ring-offset-2"
              style={{
                background:
                  orbState === 'listening'
                    ? 'linear-gradient(135deg, #be123c 0%, #881337 100%)'
                    : 'linear-gradient(135deg, #064e3b 0%, #0f172a 100%)',
              }}
            >
              {orbState === 'listening' ? (
                <MicOff size={26} />
              ) : orbState === 'processing' ? (
                <Loader2 size={26} className="animate-spin" />
              ) : orbState === 'speaking' ? (
                <Volume2 size={26} />
              ) : (
                <Mic size={26} />
              )}
            </motion.button>
          </div>

          {/* Center: Raised Home (56px) — circular centerpiece emerging above the dock */}
          <div className="relative flex items-center justify-center shrink-0">
            <motion.button
              type="button"
              whileHover={prefersReducedMotion ? undefined : { scale: 1.06, y: -2 }}
              whileTap={prefersReducedMotion ? undefined : { scale: 0.95 }}
              onClick={handleHomeTap}
              aria-label="Home"
              title="Home"
              className="-translate-y-4 w-[56px] h-[56px] rounded-full bg-white border-2 border-stone-200 ring-4 ring-[#fcfbf7] text-[#0f172a] shadow-[0_8px_20px_rgba(15,23,42,0.16)] flex items-center justify-center cursor-pointer hover:bg-stone-50 transition-colors focus:outline-none focus-visible:ring-emerald-700"
            >
              <Home size={23} />
            </motion.button>
          </div>

          {/* Right: Camera (62px) inside right end of horizontal dock */}
          <div className="relative flex items-center justify-center shrink-0">
            <motion.button
              type="button"
              whileHover={prefersReducedMotion ? undefined : { scale: 1.05 }}
              whileTap={prefersReducedMotion ? undefined : { scale: 0.94 }}
              onClick={() => setShowCameraModal(true)}
              aria-label={tr(I18N.home.showAiTitle, language)}
              title={tr(I18N.home.showAiTitle, language)}
              className="relative w-[62px] h-[62px] rounded-full royal-gradient border-2 border-[#c8a24e] flex items-center justify-center text-amber-200 shadow-lg cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-700 focus-visible:ring-offset-2"
            >
              <Camera size={26} />
            </motion.button>
          </div>
        </div>
      </nav>

      {/* Modals */}
      {showCameraModal && (
        <ShowAiModal
          onClose={() => setShowCameraModal(false)}
          onAskAboutMedicine={(medName, q) => askCompanion(q, false, 0.95, medName)}
          onRoutineCreated={refreshRoutineData}
        />
      )}

      {showSettingsModal && (
        <SettingsAndProfileModal
          key={settingsTab}
          initialTab={settingsTab}
          onClose={() => setShowSettingsModal(false)}
        />
      )}

      {/* Spoken Reminder Alert Modal */}
      {activeReminderDose && (
        <div className="fixed inset-0 z-50 bg-slate-950/65 flex items-center justify-center p-4">
          <div className="royal-card max-w-md w-full p-6 space-y-4 text-center">
            <div className="mx-auto w-14 h-14 rounded-2xl royal-gradient gold-ring flex items-center justify-center text-amber-300">
              <Sparkles size={26} />
            </div>
            <h2 className="text-xl sm:text-2xl font-extrabold text-slate-900">
              {tr(I18N.reminder.morningPrompt, language)}
            </h2>
            <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 font-extrabold text-emerald-950 space-y-1">
              <div className="text-base sm:text-lg">
                {activeReminderDose.scheduled_time} — {activeReminderDose.medicine_name}{' '}
                {activeReminderDose.strength}
              </div>
              <div className="text-sm sm:text-base text-emerald-900">
                {describeSingleDoseQuantity(activeReminderDose, language).label}
              </div>
            </div>
            <div className="space-y-2.5">
              <button
                type="button"
                onClick={() => handleDoseResponse(activeReminderDose.id, 'taken')}
                className="w-full py-3.5 rounded-xl bg-emerald-800 text-white font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                <CheckCircle2 size={20} /> {tr(I18N.reminder.taken, language)}
              </button>
              <button
                type="button"
                onClick={() => handleDoseResponse(activeReminderDose.id, 'skipped')}
                className="w-full py-3 rounded-xl bg-rose-100 text-rose-900 font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                <SkipForward size={18} /> {tr(I18N.reminder.skipped, language)}
              </button>
              <button
                type="button"
                onClick={() => handleDoseResponse(activeReminderDose.id, 'remind_later')}
                className="w-full py-3 rounded-xl bg-amber-100 text-amber-950 font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                <Clock size={18} /> {tr(I18N.reminder.later, language)}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* First-Time Language Onboarding Modal */}
      {!onboardingComplete && (
        <div className="fixed inset-0 z-50 bg-slate-950/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="royal-card max-w-lg w-full p-6 space-y-5">
            <div className="flex items-center gap-3">
              <Globe size={26} className="text-emerald-800" />
              <div>
                <h2 className="text-xl font-extrabold">Welcome to PillVision</h2>
                <p className="text-xs text-slate-600">Select your preferred language / भाषा चुनें</p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {SUPPORTED_LANGUAGES.map((l) => (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => {
                    setLanguage(l.id);
                    speakMessage(tr(I18N.home.greeting, l.id), l.id, speechSpeed);
                  }}
                  className={`p-3.5 rounded-2xl border-2 text-left cursor-pointer ${language === l.id ? 'border-emerald-800 bg-emerald-50' : 'border-stone-200 bg-white'
                    }`}
                >
                  <div className="font-extrabold text-slate-900">{l.native}</div>
                  <div className="text-xs text-slate-500">{l.label}</div>
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setOnboardingComplete(true)}
              className="w-full py-3.5 rounded-xl royal-gradient gold-ring text-white font-bold cursor-pointer"
            >
              Start Using PillVision
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
