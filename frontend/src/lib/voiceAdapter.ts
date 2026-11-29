import { Language, SpeechSpeed } from '@/types/pillvision';
import { SUPPORTED_LANGUAGES } from '@/data/i18n';
import { API_ROOT, apiFetch } from '@/lib/api';

export const ALL_CHAT_LANGUAGES: { id: string; name: string; native: string; locale: string }[] = [
  { id: 'en', name: 'English', native: 'English', locale: 'en-IN' },
  { id: 'hi', name: 'Hindi', native: 'हिन्दी', locale: 'hi-IN' },
  { id: 'mr', name: 'Marathi', native: 'मराठी', locale: 'mr-IN' },
  { id: 'gu', name: 'Gujarati', native: 'ગુજરાતી', locale: 'gu-IN' },
  { id: 'bn', name: 'Bengali', native: 'বাংলা', locale: 'bn-IN' },
  { id: 'te', name: 'Telugu', native: 'తెలుగు', locale: 'te-IN' },
  { id: 'ml', name: 'Malayalam', native: 'മലയാളം', locale: 'ml-IN' },
  { id: 'kn', name: 'Kannada', native: 'ಕನ್ನಡ', locale: 'kn-IN' },
  { id: 'ta', name: 'Tamil', native: 'தமிழ்', locale: 'ta-IN' },
  { id: 'pa', name: 'Punjabi', native: 'ਪੰਜਾਬੀ', locale: 'pa-IN' },
];

export const MITHI_VOICE_OPTIONS = [
  { id: 'charvi', label: 'Charvi (Female)' },
  { id: 'satvik', label: 'Satvik (Male)' },
  { id: 'ahana', label: 'Ahana (Female)' },
  { id: 'anirban', label: 'Anirban (Male)' },
  { id: 'vaidehi', label: 'Vaidehi (Female)' },
  { id: 'nakul', label: 'Nakul (Male)' },
  { id: 'malini', label: 'Malini (Female)' },
  { id: 'vasant', label: 'Vasant (Male)' },
  { id: 'jahnavi', label: 'Jahnavi (Female)' },
  { id: 'siddhant', label: 'Siddhant (Male)' },
];

let activeAudioEl: HTMLAudioElement | null = null;
let playbackGeneration = 0;
const mithiUrlCache = new Map<string, string>();

export function getSpeechLocale(lang: string): string {
  return (
    ALL_CHAT_LANGUAGES.find((l) => l.id === lang)?.locale ||
    SUPPORTED_LANGUAGES.find((l) => l.id === lang)?.locale ||
    'en-IN'
  );
}

export function isWebSpeechSupported(): boolean {
  if (typeof window === 'undefined') return false;
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function stopVoicePlayback(): void {
  playbackGeneration += 1;
  if (activeAudioEl) {
    try {
      activeAudioEl.onended = null;
      activeAudioEl.onerror = null;
      activeAudioEl.pause();
      activeAudioEl.src = '';
    } catch {
      // ignore
    }
    activeAudioEl = null;
  }
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  try {
    window.speechSynthesis.cancel();
  } catch {
    // ignore
  }
}

export function speakMessage(
  text: string,
  lang: string,
  speed: SpeechSpeed,
  onEnd?: () => void
): boolean {
  if (typeof window === 'undefined' || !('speechSynthesis' in window) || !text.trim()) {
    onEnd?.();
    return false;
  }
  try {
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    const locale = getSpeechLocale(lang);
    utt.lang = locale;
    utt.rate = speed === 'slow' ? 0.78 : speed === 'fast' ? 1.14 : 0.94;
    const voices = window.speechSynthesis.getVoices();
    const match =
      voices.find((v) => v.lang.toLowerCase() === locale.toLowerCase()) ||
      voices.find((v) => v.lang.toLowerCase().startsWith(lang));
    if (match) utt.voice = match;
    utt.onend = () => onEnd?.();
    utt.onerror = () => onEnd?.();
    window.speechSynthesis.speak(utt);
    return true;
  } catch {
    onEnd?.();
    return false;
  }
}

/**
 * Synthesize and play spoken AI chat replies using local Oomni Mithi v2 Flash across all 10 languages,
 * with clean interrupt handling and browser SpeechSynthesis fallback if the backend TTS is offline.
 */
export async function speakWithMithi(params: {
  text: string;
  language: string;
  voice?: string;
  speed?: SpeechSpeed;
  token?: string | null;
  onStart?: () => void;
  onEnd?: () => void;
}): Promise<boolean> {
  const clean = (params.text || '').trim();
  if (!clean || typeof window === 'undefined') {
    params.onEnd?.();
    return false;
  }

  stopVoicePlayback();
  const reqId = playbackGeneration;
  const voiceId = params.voice || 'charvi';
  const lang = params.language || 'en';
  const speed = params.speed || 'normal';
  const cacheKey = `${clean}::${lang}::${voiceId}`;

  try {
    let audioUrl = mithiUrlCache.get(cacheKey);
    if (!audioUrl) {
      const res = await apiFetch<{ audio_url?: string; use_browser_tts?: boolean }>(
        '/companion/speak',
        {
          method: 'POST',
          body: JSON.stringify({
            text: clean,
            language: lang,
            voice: voiceId,
          }),
        },
        params.token
      );
      if (reqId !== playbackGeneration) return false;

      if (res.use_browser_tts || !res.audio_url) {
        return speakMessage(clean, lang, speed, params.onEnd);
      }

      audioUrl = `${API_ROOT}${res.audio_url}`;
      mithiUrlCache.set(cacheKey, audioUrl);
    }

    const audio = new Audio(audioUrl);
    audio.playbackRate = speed === 'slow' ? 0.85 : speed === 'fast' ? 1.15 : 1.0;
    activeAudioEl = audio;

    audio.onended = () => {
      if (activeAudioEl === audio) activeAudioEl = null;
      if (reqId === playbackGeneration) params.onEnd?.();
    };
    audio.onerror = () => {
      if (activeAudioEl === audio) activeAudioEl = null;
      if (reqId === playbackGeneration) {
        speakMessage(clean, lang, speed, params.onEnd);
      }
    };

    params.onStart?.();
    await audio.play();
    return true;
  } catch {
    if (reqId !== playbackGeneration) return false;
    return speakMessage(clean, lang, speed, params.onEnd);
  }
}

export function startVoiceRecognition(params: {
  language: Language | string;
  onInterim: (txt: string) => void;
  onResult: (txt: string, confidence: number) => void;
  onError: (reason: string) => void;
  onEnd: () => void;
}): () => void {
  if (typeof window === 'undefined') {
    params.onError('unsupported');
    params.onEnd();
    return () => {};
  }
  const w = window as unknown as {
    SpeechRecognition?: new () => any;
    webkitSpeechRecognition?: new () => any;
  };
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Ctor) {
    params.onError('unsupported');
    params.onEnd();
    return () => {};
  }

  const rec = new Ctor();
  rec.lang = getSpeechLocale(params.language === 'auto' ? 'en' : params.language);
  rec.interimResults = true;
  rec.maxAlternatives = 1;
  rec.continuous = true;

  let lastTranscript = '';
  let emittedFinal = false;
  let ended = false;

  const finishEnd = () => {
    if (ended) return;
    ended = true;
    params.onEnd();
  };

  rec.onresult = (ev: any) => {
    let finalChunk = '';
    let interimChunk = '';
    for (let i = 0; i < ev.results.length; i++) {
      const r = ev.results[i];
      const alt = r?.[0];
      if (!alt) continue;
      const text = (alt.transcript || '').trim();
      if (!text) continue;
      if (r.isFinal) {
        finalChunk = `${finalChunk} ${text}`.trim();
      } else {
        interimChunk = `${interimChunk} ${text}`.trim();
      }
    }

    const combined = `${finalChunk} ${interimChunk}`.trim();
    if (combined) {
      lastTranscript = combined;
      params.onInterim(combined);
    }

    const latest = ev.results[ev.results.length - 1];
    if (latest?.isFinal && finalChunk && !emittedFinal) {
      const conf =
        typeof latest[0]?.confidence === 'number' && latest[0].confidence > 0
          ? latest[0].confidence
          : 0.88;
      emittedFinal = true;
      params.onResult(finalChunk, conf);
      try {
        rec.stop();
      } catch {
        // ignore
      }
    }
  };

  rec.onerror = (ev: any) => {
    params.onError(ev?.error || 'unknown');
  };

  rec.onend = () => {
    if (!emittedFinal && lastTranscript) {
      emittedFinal = true;
      params.onResult(lastTranscript, 0.82);
    }
    finishEnd();
  };

  try {
    rec.start();
  } catch {
    params.onError('start-failed');
    finishEnd();
  }

  return () => {
    try {
      rec.stop();
    } catch {
      // ignore
    }
  };
}
