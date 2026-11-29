import { describe, expect, it } from 'vitest';
import { I18N, SUPPORTED_LANGUAGES, tr } from '../../data/i18n';
import { computeMicWaveFrame, downsampleAndEncodeWav, STILL_LEVELS } from '../audioWaves';
import { describeSingleDoseQuantity } from '../doseDisplay';
import { getSpeechLocale } from '../voiceAdapter';
import { TimeSlot } from '../../types/pillvision';

describe('PillVision Simplified Companion Multilingual Integrity', () => {
  it('supports all 5 required Indian languages with localized greetings and primary actions', () => {
    expect(SUPPORTED_LANGUAGES.map((l) => l.id)).toEqual(['en', 'hi', 'gu', 'mr', 'kn']);
    for (const lang of SUPPORTED_LANGUAGES) {
      expect(tr(I18N.home.greeting, lang.id).length).toBeGreaterThan(5);
      expect(tr(I18N.home.talkToAiTitle, lang.id).length).toBeGreaterThan(2);
      expect(tr(I18N.home.showAiTitle, lang.id).length).toBeGreaterThan(2);
      expect(tr(I18N.reminder.morningPrompt, lang.id).length).toBeGreaterThan(5);
      expect(getSpeechLocale(lang.id)).toBe(lang.locale);
    }
  });

  it('provides localized labels for all daily time slots', () => {
    const slots: TimeSlot[] = ['morning', 'afternoon', 'evening', 'night'];
    for (const slot of slots) {
      for (const l of SUPPORTED_LANGUAGES) {
        expect(tr(I18N.timeSlots[slot], l.id).length).toBeGreaterThan(0);
      }
    }
  });

  it('describes whole pill, half pill, and syrup ml quantities clearly per dose', () => {
    expect(
      describeSingleDoseQuantity({
        medicine_name: 'Glycomet',
        strength: '500mg',
        dosage_instruction: '1-0-1 After food',
        frequency_code: '1-0-1',
        time_slot: 'morning',
      })
    ).toMatchObject({ kind: 'whole', label: 'Take 1 whole pill', isLiquid: false });

    expect(
      describeSingleDoseQuantity({
        medicine_name: 'Thyronorm',
        strength: '50mcg',
        dosage_instruction: '1/2 tablet before breakfast',
        frequency_code: '0.5-0-0',
        time_slot: 'morning',
      })
    ).toMatchObject({ kind: 'half', label: 'Take ½ (half) pill', isLiquid: false });

    expect(
      describeSingleDoseQuantity({
        medicine_name: 'Metoprolol',
        strength: '25mg',
        dosage_instruction: 'As prescribed',
        frequency_code: '1-0-0.5',
        time_slot: 'night',
      })
    ).toMatchObject({ kind: 'half', label: 'Take ½ (half) pill', isLiquid: false });

    expect(
      describeSingleDoseQuantity({
        medicine_name: 'Benadryl Cough Syrup',
        strength: '100ml',
        dosage_instruction: '5 ml twice daily after food',
        frequency_code: '1-0-1',
        time_slot: 'morning',
      })
    ).toMatchObject({ kind: 'liquid', label: 'Take 5 ml syrup', isLiquid: true });

    expect(
      describeSingleDoseQuantity({
        medicine_name: 'Cremaffin Syrup',
        strength: '200ml',
        dosage_instruction: '2 tsp at bedtime',
        frequency_code: '0-0-1',
        time_slot: 'night',
      })
    ).toMatchObject({ kind: 'liquid', label: 'Take 2 tsp (10 ml) syrup', isLiquid: true });

    expect(
      describeSingleDoseQuantity({
        medicine_name: 'Digene Syrup',
        strength: '200ml',
        dosage_instruction: 'As prescribed',
        frequency_code: '1-0-1',
        time_slot: 'morning',
      })
    ).toMatchObject({ kind: 'liquid_unspecified', label: 'Syrup: as prescribed', isLiquid: true });
  });

  it('keeps mic wave animation still during silence and animates only when speech/sound is heard', () => {
    const silentFreq = new Uint8Array(64).fill(2);
    const silentTime = new Uint8Array(256).fill(128);
    const silentFrame = computeMicWaveFrame(silentFreq, silentTime, 0, 500);
    expect(silentFrame.heard).toBe(false);
    expect(silentFrame.levels).toEqual(STILL_LEVELS);

    const activeFreq = new Uint8Array(64).fill(12);
    activeFreq[4] = 180;
    activeFreq[8] = 140;
    const activeTime = new Uint8Array(256).fill(128);
    activeTime[10] = 180;
    activeTime[11] = 80;
    const activeFrame = computeMicWaveFrame(activeFreq, activeTime, 0, 500);
    expect(activeFrame.heard).toBe(true);
    expect(activeFrame.levels.some((v, idx) => v > STILL_LEVELS[idx])).toBe(true);

    // After silence exceeds hold window, bars return completely to STILL_LEVELS
    const afterSilence = computeMicWaveFrame(silentFreq, silentTime, activeFrame.nextHeardMs, 800);
    expect(afterSilence.heard).toBe(false);
    expect(afterSilence.levels).toEqual(STILL_LEVELS);

    // Encodes 16kHz PCM16 RIFF WAV header
    const wav = downsampleAndEncodeWav(new Float32Array(4800), 48000, 16000);
    expect(wav.type).toBe('audio/wav');
    expect(wav.size).toBe(44 + 1600 * 2);
  });
});
