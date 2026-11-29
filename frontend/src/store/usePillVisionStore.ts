import { create } from 'zustand';
import {
  ExplanationStyle,
  Language,
  SpeechSpeed,
} from '@/types/pillvision';

interface PillVisionState {
  language: Language;
  onboardingComplete: boolean;
  speechSpeed: SpeechSpeed;
  explanationStyle: ExplanationStyle;
  elderlySimpleMode: boolean;
  highContrastMode: boolean;
  largeTextMode: boolean;
  voiceResponsesEnabled: boolean;

  token: string | null;
  userEmail: string;
  userName: string;
  activeProfileId: string;
  activeConversationId: string | null;

  setLanguage: (l: Language) => void;
  setOnboardingComplete: (v: boolean) => void;
  setSpeechSpeed: (sp: SpeechSpeed) => void;
  setExplanationStyle: (st: ExplanationStyle) => void;
  setElderlySimpleMode: (v: boolean) => void;
  setHighContrastMode: (v: boolean) => void;
  setLargeTextMode: (v: boolean) => void;
  setVoiceResponsesEnabled: (v: boolean) => void;
  setAuth: (token: string | null, email: string, name: string) => void;
  setActiveProfileId: (id: string) => void;
  setActiveConversationId: (id: string | null) => void;
}

export const usePillVisionStore = create<PillVisionState>((set) => ({
  language: 'en',
  onboardingComplete: false,
  speechSpeed: 'slow',
  explanationStyle: 'concise',
  elderlySimpleMode: true,
  highContrastMode: false,
  largeTextMode: false,
  voiceResponsesEnabled: true,

  token: null,
  userEmail: 'demo@pillvision.in',
  userName: 'Ramesh Ji',
  activeProfileId: 'profile-demo-self',
  activeConversationId: null,

  setLanguage: (language) => set({ language }),
  setOnboardingComplete: (onboardingComplete) => set({ onboardingComplete }),
  setSpeechSpeed: (speechSpeed) => set({ speechSpeed }),
  setExplanationStyle: (explanationStyle) => set({ explanationStyle }),
  setElderlySimpleMode: (elderlySimpleMode) => set({ elderlySimpleMode }),
  setHighContrastMode: (highContrastMode) => set({ highContrastMode }),
  setLargeTextMode: (largeTextMode) => set({ largeTextMode }),
  setVoiceResponsesEnabled: (voiceResponsesEnabled) => set({ voiceResponsesEnabled }),
  setAuth: (token, userEmail, userName) => set({ token, userEmail, userName }),
  setActiveProfileId: (activeProfileId) => set({ activeProfileId }),
  setActiveConversationId: (activeConversationId) => set({ activeConversationId }),
}));
