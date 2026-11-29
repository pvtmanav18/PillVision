import { Language, ScheduledDose } from '@/types/pillvision';

export type DoseQuantityKind = 'whole' | 'half' | 'quarter' | 'multi' | 'liquid' | 'liquid_unspecified';

export interface SingleDoseDisplay {
  kind: DoseQuantityKind;
  isLiquid: boolean;
  label: string;
}

const WHOLE_WORD: Record<Language, string> = {
  en: '1 whole',
  hi: '1 पूरी',
  gu: '1 આખી',
  mr: '1 पूर्ण',
  kn: '1 ಸಂಪೂರ್ಣ',
};

const HALF_WORD: Record<Language, string> = {
  en: '½ (half)',
  hi: '½ (आधी)',
  gu: '½ (અડધી)',
  mr: '½ (अर्धी)',
  kn: '½ (ಅರ್ಧ)',
};

const QUARTER_WORD: Record<Language, string> = {
  en: '¼ (quarter)',
  hi: '¼ (चौथाई)',
  gu: '¼ (પા)',
  mr: '¼ (पाव)',
  kn: '¼ (ಕಾಲು)',
};

const TAKE_PREFIX: Record<Language, string> = {
  en: 'Take',
  hi: 'लें:',
  gu: 'લો:',
  mr: 'घ्या:',
  kn: 'ತೆಗೆದುಕೊಳ್ಳಿ:',
};

const PILL_WORD: Record<Language, { singular: string; plural: string }> = {
  en: { singular: 'pill', plural: 'pills' },
  hi: { singular: 'गोली', plural: 'गोलियाँ' },
  gu: { singular: 'ગોળી', plural: 'ગોળીઓ' },
  mr: { singular: 'गोळी', plural: 'गोळ्या' },
  kn: { singular: 'ಮಾತ್ರೆ', plural: 'ಮಾತ್ರೆಗಳು' },
};

const CAPSULE_WORD: Record<Language, { singular: string; plural: string }> = {
  en: { singular: 'capsule', plural: 'capsules' },
  hi: { singular: 'कैप्सूल', plural: 'कैप्सूल' },
  gu: { singular: 'કેપ્સ્યુલ', plural: 'કેપ્સ્યુલ' },
  mr: { singular: 'कॅप्सूल', plural: 'कॅप्सूल' },
  kn: { singular: 'ಕ್ಯಾಪ್ಸೂಲ್', plural: 'ಕ್ಯಾಪ್ಸೂಲ್' },
};

const SYRUP_CHECK_CUP: Record<Language, string> = {
  en: 'Syrup: as prescribed',
  hi: 'सिरप: डॉक्टर के अनुसार लें',
  gu: 'સિરપ: ડોક્ટર મુજબ લો',
  mr: 'सिरप: डॉक्टरांच्या सूचनेनुसार घ्या',
  kn: 'ಸಿರಪ್: ವೈದ್ಯರ ಸಲಹೆಯಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ',
};

function parseNumericToken(token: string): number {
  const clean = token.trim();
  if (clean === '½' || clean === '1/2') return 0.5;
  if (clean === '¼' || clean === '1/4') return 0.25;
  if (clean === '1½' || clean === '1 1/2') return 1.5;
  const parsed = Number(clean);
  return Number.isFinite(parsed) ? parsed : 1;
}

function getSlotDoseAmount(
  dose: Pick<ScheduledDose, 'time_slot' | 'dosage_instruction' | 'frequency_code'>
): number | null {
  const sources = [dose.dosage_instruction || '', dose.frequency_code || ''];
  const tripletRe =
    /(\d+(?:\.\d+)?|½|1\/2|¼|1\/4|1½)\s*-\s*(\d+(?:\.\d+)?|½|1\/2|¼|1\/4|1½)\s*-\s*(\d+(?:\.\d+)?|½|1\/2|¼|1\/4|1½)/;

  for (const src of sources) {
    const match = src.match(tripletRe);
    if (!match) continue;
    const slot = dose.time_slot || 'morning';
    const rawVal =
      slot === 'morning'
        ? match[1]
        : slot === 'afternoon'
        ? match[2]
        : match[3];
    const num = parseNumericToken(rawVal);
    if (num > 0) return num;
  }

  const instr = `${dose.dosage_instruction || ''} ${dose.frequency_code || ''}`.toLowerCase();
  if (/\b(1\s*1\/2|1½|1\.5)\b/.test(instr)) return 1.5;
  if (/(?:^|\s)(1\/2|½|0\.5|half)(?:\s|$)/i.test(instr)) return 0.5;
  if (/(?:^|\s)(1\/4|¼|0\.25|quarter)(?:\s|$)/i.test(instr)) return 0.25;

  const explicitCount = instr.match(/\b(\d+(?:\.\d+)?)\s*(tab|tablet|tablets|pill|pills|cap|capsule|capsules)\b/i);
  if (explicitCount) {
    const n = Number(explicitCount[1]);
    if (Number.isFinite(n) && n > 0) return n;
  }

  return null;
}

export function describeSingleDoseQuantity(
  dose: Pick<ScheduledDose, 'medicine_name' | 'strength' | 'dosage_instruction' | 'frequency_code' | 'time_slot'>,
  language: Language = 'en'
): SingleDoseDisplay {
  const combined = `${dose.medicine_name} ${dose.dosage_instruction || ''} ${dose.strength || ''}`.toLowerCase();
  const isLiquid = /(syrup|syr\.?|liquid|suspension|drops?|elixir|solution|\bml\b|\btsp\b|teaspoon|spoon)/i.test(
    combined
  );

  if (isLiquid) {
    // Prefer dose quantity written in dosage_instruction / frequency_code over bottle volume in medicine_name/strength
    const instrText = `${dose.dosage_instruction || ''} ${dose.frequency_code || ''}`.trim();
    const volRe = /(\d+(?:\.\d+)?)\s*(ml|drops?|tsp|teaspoons?|spoons?)\b/i;
    const match = instrText.match(volRe) || dose.medicine_name.match(/(\d+(?:\.\d+)?)\s*(drops?|tsp|teaspoons?|spoons?)\b/i);

    if (match) {
      const amount = match[1];
      const rawUnit = match[2].toLowerCase();
      let formatted = `${amount} ${rawUnit}`;
      if (rawUnit === 'ml') {
        formatted = `${amount} ml syrup`;
      } else if (rawUnit.startsWith('tsp') || rawUnit.startsWith('teaspoon') || rawUnit.startsWith('spoon')) {
        const mlApprox = Math.round(Number(amount) * 5 * 10) / 10;
        formatted = `${amount} tsp (${mlApprox} ml) syrup`;
      } else if (rawUnit.startsWith('drop')) {
        formatted = `${amount} ${Number(amount) === 1 ? 'drop' : 'drops'}`;
      }
      return {
        kind: 'liquid',
        isLiquid: true,
        label: `${TAKE_PREFIX[language]} ${formatted}`,
      };
    }

    return {
      kind: 'liquid_unspecified',
      isLiquid: true,
      label: SYRUP_CHECK_CUP[language],
    };
  }

  const isCapsule = /(cap|capsule|capsules)/i.test(combined);
  const unitSet = isCapsule ? CAPSULE_WORD[language] : PILL_WORD[language];
  const amount = getSlotDoseAmount(dose) ?? 1;

  if (Math.abs(amount - 0.5) < 0.01) {
    return {
      kind: 'half',
      isLiquid: false,
      label: `${TAKE_PREFIX[language]} ${HALF_WORD[language]} ${unitSet.singular}`,
    };
  }
  if (Math.abs(amount - 0.25) < 0.01) {
    return {
      kind: 'quarter',
      isLiquid: false,
      label: `${TAKE_PREFIX[language]} ${QUARTER_WORD[language]} ${unitSet.singular}`,
    };
  }
  if (Math.abs(amount - 1) < 0.01) {
    return {
      kind: 'whole',
      isLiquid: false,
      label: `${TAKE_PREFIX[language]} ${WHOLE_WORD[language]} ${unitSet.singular}`,
    };
  }

  const qtyText = amount === 1.5 ? '1½' : String(amount);
  return {
    kind: 'multi',
    isLiquid: false,
    label: `${TAKE_PREFIX[language]} ${qtyText} ${unitSet.plural}`,
  };
}
