'use client';

import { useEffect, useRef, useState } from 'react';

export const STILL_LEVELS = [0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2];

export interface MicWaveFrame {
  heard: boolean;
  activeNow: boolean;
  levels: number[];
  nextHeardMs: number;
}

/**
 * Computes equalizer bar heights strictly from live Web Audio samples.
 * Applies a noise gate so background silence keeps all bars completely still.
 */
export function computeMicWaveFrame(
  freqData: Uint8Array,
  timeData: Uint8Array,
  lastHeardMs = 0,
  nowMs = 0
): MicWaveFrame {
  let sumSq = 0;
  let peak = 0;
  for (let i = 0; i < timeData.length; i++) {
    const sample = (timeData[i] - 128) / 128;
    const abs = Math.abs(sample);
    if (abs > peak) peak = abs;
    sumSq += sample * sample;
  }
  const rms = timeData.length > 0 ? Math.sqrt(sumSq / timeData.length) : 0;

  let freqPeak = 0;
  const maxBin = Math.min(freqData.length, 32);
  for (let i = 1; i < maxBin; i++) {
    const v = freqData[i] / 255;
    if (v > freqPeak) freqPeak = v;
  }

  const activeNow = rms >= 0.015 || peak >= 0.05 || freqPeak >= 0.16;
  const holdActive = !activeNow && lastHeardMs > 0 && nowMs - lastHeardMs < 160;
  const heard = activeNow || holdActive;
  const nextHeardMs = activeNow ? nowMs : holdActive ? lastHeardMs : 0;

  if (!heard) {
    return {
      heard: false,
      activeNow: false,
      levels: [...STILL_LEVELS],
      nextHeardMs: 0,
    };
  }

  const bars: number[] = [];
  const usableBins = Math.max(7, Math.min(freqData.length, 28));
  const step = Math.max(1, Math.floor(usableBins / 7));
  for (let i = 0; i < 7; i++) {
    const start = Math.min(freqData.length - 1, 1 + i * step);
    let bandMax = 0;
    for (let b = start; b < Math.min(freqData.length, start + step); b++) {
      const v = freqData[b] / 255;
      if (v > bandMax) bandMax = v;
    }
    const boosted = Math.max(0, bandMax - 0.06) * 1.45 + rms * 2.2;
    bars.push(Math.max(0.2, Math.min(1, 0.2 + boosted)));
  }

  return {
    heard: true,
    activeNow,
    levels: bars,
    nextHeardMs,
  };
}

export function downsampleAndEncodeWav(
  samples: Float32Array,
  inputRate: number,
  targetRate = 16000
): Blob {
  let outSamples = samples;
  if (inputRate !== targetRate && samples.length > 0) {
    const ratio = inputRate / targetRate;
    const newLen = Math.max(1, Math.round(samples.length / ratio));
    outSamples = new Float32Array(newLen);
    if (inputRate > targetRate) {
      for (let i = 0; i < newLen; i++) {
        const start = Math.floor(i * ratio);
        const end = Math.min(samples.length, Math.floor((i + 1) * ratio));
        let sum = 0;
        let count = 0;
        for (let j = start; j < end; j++) {
          sum += samples[j];
          count++;
        }
        outSamples[i] = count > 0 ? sum / count : 0;
      }
    } else {
      for (let i = 0; i < newLen; i++) {
        const pos = i * ratio;
        const idx = Math.floor(pos);
        const frac = pos - idx;
        const s0 = samples[Math.min(samples.length - 1, idx)];
        const s1 = samples[Math.min(samples.length - 1, idx + 1)];
        outSamples[i] = s0 + (s1 - s0) * frac;
      }
    }
  }

  const buffer = new ArrayBuffer(44 + outSamples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (offset: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(offset + i, s.charCodeAt(i));
  };

  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + outSamples.length * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, targetRate, true);
  view.setUint32(28, targetRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, outSamples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < outSamples.length; i++) {
    const clamped = Math.max(-1, Math.min(1, outSamples[i]));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }

  return new Blob([buffer], { type: 'audio/wav' });
}

export interface WavCaptureResult {
  blob: Blob;
  heardSound: boolean;
  durationMs: number;
}

export interface WavRecorderHandle {
  stop: () => WavCaptureResult;
  hasHeardSound: () => boolean;
}

export interface LiveMicOptions {
  onAutoSilence?: () => void;
  silenceStopMs?: number;
}

/**
 * Capture raw microphone audio directly into a 16 kHz mono PCM16 WAV Blob (no ffmpeg required)
 * while streaming real-time audio levels. Stays completely still until real sound is heard.
 */
export async function startLiveMicCapture(
  onLevels: (levels: number[], heard: boolean) => void,
  options?: LiveMicOptions
): Promise<WavRecorderHandle> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    },
  });

  const AudioCtx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  const ctx = new AudioCtx();
  if (ctx.state === 'suspended') {
    await ctx.resume();
  }
  const sampleRate = ctx.sampleRate || 48000;
  const source = ctx.createMediaStreamSource(stream);
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 256;
  analyser.smoothingTimeConstant = 0.6;
  source.connect(analyser);

  const processor = ctx.createScriptProcessor(4096, 1, 1);
  const silentGain = ctx.createGain();
  silentGain.gain.value = 0;

  const chunks: Float32Array[] = [];
  let heardAnySound = false;
  let activeFrames = 0;
  let silenceTriggered = false;
  const startedAt = Date.now();
  const silenceStopMs = options?.silenceStopMs ?? 1700;

  processor.onaudioprocess = (ev) => {
    const input = ev.inputBuffer.getChannelData(0);
    chunks.push(new Float32Array(input));
    // Zero output buffer so mic never feeds back through speakers
    const out = ev.outputBuffer.getChannelData(0);
    out.fill(0);
  };
  source.connect(processor);
  processor.connect(silentGain);
  silentGain.connect(ctx.destination);

  const freqData = new Uint8Array(analyser.frequencyBinCount);
  const timeData = new Uint8Array(analyser.fftSize);
  let rafId = 0;
  let stopped = false;
  let lastHeardMs = 0;
  let lastSpeechAt = 0;
  let prevWasHeard = false;

  onLevels([...STILL_LEVELS], false);

  const tick = (nowMs: number) => {
    if (stopped) return;
    analyser.getByteFrequencyData(freqData);
    analyser.getByteTimeDomainData(timeData);

    const frame = computeMicWaveFrame(freqData, timeData, lastHeardMs, nowMs);
    lastHeardMs = frame.nextHeardMs;
    if (frame.activeNow) {
      activeFrames += 1;
      if (activeFrames >= 4) {
        heardAnySound = true;
      }
      lastSpeechAt = nowMs;
    }

    if (frame.heard || prevWasHeard) {
      onLevels(frame.levels, frame.heard);
      prevWasHeard = frame.heard;
    }

    if (
      options?.onAutoSilence &&
      !silenceTriggered &&
      heardAnySound &&
      lastSpeechAt > 0 &&
      nowMs - lastSpeechAt >= silenceStopMs
    ) {
      silenceTriggered = true;
      options.onAutoSilence();
      return;
    }

    rafId = window.requestAnimationFrame(tick);
  };
  rafId = window.requestAnimationFrame(tick);

  return {
    hasHeardSound: () => heardAnySound,
    stop: () => {
      stopped = true;
      window.cancelAnimationFrame(rafId);
      try {
        processor.disconnect();
        silentGain.disconnect();
        source.disconnect();
        stream.getTracks().forEach((t) => t.stop());
        void ctx.close();
      } catch {
        // ignore cleanup errors
      }
      const totalLen = chunks.reduce((acc, c) => acc + c.length, 0);
      const merged = new Float32Array(totalLen);
      let offset = 0;
      for (const c of chunks) {
        merged.set(c, offset);
        offset += c.length;
      }
      return {
        blob: downsampleAndEncodeWav(merged, sampleRate, 16000),
        heardSound: heardAnySound,
        durationMs: Date.now() - startedAt,
      };
    },
  };
}

/**
 * Sample live microphone levels while active=true.
 * Never fakes animation in silence: stays completely still unless sound exceeds noise gate.
 */
export function useMicLevels(active: boolean): { levels: number[]; isHearingSound: boolean } {
  const [levels, setLevels] = useState<number[]>(STILL_LEVELS);
  const [isHearingSound, setIsHearingSound] = useState(false);
  const cleanupRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    if (!active) {
      cleanupRef.current?.();
      cleanupRef.current = null;
      setLevels(STILL_LEVELS);
      setIsHearingSound(false);
      return;
    }

    if (typeof navigator === 'undefined' || typeof navigator.mediaDevices?.getUserMedia !== 'function') {
      setLevels(STILL_LEVELS);
      setIsHearingSound(false);
      return;
    }

    let cancelled = false;

    navigator.mediaDevices
      .getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      })
      .then(async (stream) => {
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        const AudioCtx =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const ctx = new AudioCtx();
        if (ctx.state === 'suspended') {
          await ctx.resume();
        }
        const src = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        analyser.smoothingTimeConstant = 0.6;
        src.connect(analyser);

        const freq = new Uint8Array(analyser.frequencyBinCount);
        const time = new Uint8Array(analyser.fftSize);
        let rafId = 0;
        let lastHeardMs = 0;
        let prevHeard = false;

        const loop = (nowMs: number) => {
          if (cancelled) return;
          analyser.getByteFrequencyData(freq);
          analyser.getByteTimeDomainData(time);
          const frame = computeMicWaveFrame(freq, time, lastHeardMs, nowMs);
          lastHeardMs = frame.nextHeardMs;

          if (frame.heard || prevHeard) {
            setLevels(frame.levels);
            setIsHearingSound(frame.heard);
            prevHeard = frame.heard;
          }
          rafId = window.requestAnimationFrame(loop);
        };
        rafId = window.requestAnimationFrame(loop);

        cleanupRef.current = () => {
          window.cancelAnimationFrame(rafId);
          try {
            src.disconnect();
            stream.getTracks().forEach((t) => t.stop());
            void ctx.close();
          } catch {
            // ignore
          }
        };
      })
      .catch(() => {
        if (!cancelled) {
          setLevels(STILL_LEVELS);
          setIsHearingSound(false);
        }
      });

    return () => {
      cancelled = true;
      cleanupRef.current?.();
      cleanupRef.current = null;
    };
  }, [active]);

  return { levels, isHearingSound };
}
