import { DoseStatus, Language, TimeSlot } from '@/types/pillvision';

export const SUPPORTED_LANGUAGES: { id: Language; label: string; native: string; locale: string }[] = [
  { id: 'en', label: 'English', native: 'English', locale: 'en-IN' },
  { id: 'hi', label: 'Hindi', native: 'हिन्दी', locale: 'hi-IN' },
  { id: 'gu', label: 'Gujarati', native: 'ગુજરાતી', locale: 'gu-IN' },
  { id: 'mr', label: 'Marathi', native: 'मराठी', locale: 'mr-IN' },
  { id: 'kn', label: 'Kannada', native: 'ಕನ್ನಡ', locale: 'kn-IN' },
];

export const I18N = {
  brand: {
    name: { en: 'PillVision', hi: 'पिलविज़न', gu: 'પિલવિઝન', mr: 'पिलव्हिजन', kn: 'ಪಿಲ್‌ವಿಷನ್' },
    tagline: {
      en: 'Your Gentle Medicine Companion',
      hi: 'आपका सरल दवाई साथी',
      gu: 'તમારો સરળ દવા સાથી',
      mr: 'तुमचा सोपा औषध साथीदार',
      kn: 'ನಿಮ್ಮ ಸರಳ ಔಷಧಿ ಸಹಾಯಕ',
    },
    safetyBanner: {
      en: 'PillVision is a companion, not a doctor. Always confirm uncertain prescriptions with your doctor or pharmacist.',
      hi: 'पिलविज़न केवल दवाई साथी है, डॉक्टर नहीं। अनिश्चित जानकारी डॉक्टर या फार्मासिस्ट से जांचें।',
      gu: 'પિલવિઝન માત્ર દવા સાથી છે, ડોક્ટર નથી. અનિશ્ચિત વિગત ડોક્ટર પાસે ચકાસો.',
      mr: 'पिलव्हिजन केवळ औषध साथीदार आहे, डॉक्टर नाही. अनिश्चित माहिती डॉक्टरांकडून तपासा.',
      kn: 'ಪಿಲ್‌ವಿಷನ್ ಕೇವಲ ಔಷಧಿ ಸಹಾಯಕ, ವೈದ್ಯರಲ್ಲ. ಅನಿಶ್ಚಿತ ವಿವರಗಳನ್ನು ವೈದ್ಯರೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ.',
    },
  },
  home: {
    greeting: {
      en: 'Hello! What would you like to know about your medicines today?',
      hi: 'नमस्ते! आज आप अपनी दवाइयों के बारे में क्या जानना चाहते हैं?',
      gu: 'નમસ્તે! આજે તમે તમારી દવાઓ વિશે શું જાણવા માંગો છો?',
      mr: 'नमस्ते! आज आपण आपल्या औषधांबद्दल काय जाणून घेऊ इच्छिता?',
      kn: 'ನಮಸ್ಕಾರ! ಇಂದು ನಿಮ್ಮ ಔಷಧಿಗಳ ಬಗ್ಗೆ ನೀವು ಏನು ತಿಳಿಯಲು ಬಯಸುತ್ತೀರಿ?',
    },
    talkToAiTitle: {
      en: 'Talk to AI',
      hi: 'AI से बात करें',
      gu: 'AI સાથે વાત કરો',
      mr: 'AI शी बोला',
      kn: 'AI ಜೊತೆ ಮಾತನಾಡಿ',
    },
    talkToAiSub: {
      en: 'Ask any question by voice',
      hi: 'बोलकर कोई भी सवाल पूछें',
      gu: 'બોલીને કોઈપણ સવાલ પૂछો',
      mr: 'बोलून कोणताही प्रश्न विचारा',
      kn: 'ಧ್ವನಿಯ ಮೂಲಕ ಏನಾದರೂ ಕೇಳಿ',
    },
    showAiTitle: {
      en: 'Show AI',
      hi: 'AI को दिखाएँ',
      gu: 'AI ને બતાવો',
      mr: 'AI ला दाखवा',
      kn: 'AI ಗೆ ತೋರಿಸಿ',
    },
    showAiSub: {
      en: 'Photo of prescription, strip or box',
      hi: 'पर्चा, दवाई का पत्ता या डिब्बा दिखाएँ',
      gu: 'પ્રિસ્ક્રિપ્શન કે દવાનું પેકેટ બતાવો',
      mr: 'प्रिस्क्रिप्शन किंवा औषधाचे पाकीट दाखवा',
      kn: 'ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್ ಅಥವಾ ಔಷಧಿಯ ಫೋಟೋ ತೋರಿಸಿ',
    },
    routineTitle: {
      en: "Today's Medicine Routine",
      hi: 'आज की दवाई दिनचर्या',
      gu: 'આજની દવાની દિનચર્યા',
      mr: 'आजचे औषध वेळापत्रक',
      kn: 'ಇಂದಿನ ಔಷಧಿ ದಿನಚರಿ',
    },
    remindersTitle: {
      en: 'Upcoming & Smart Reminders',
      hi: 'आने वाले रिमाइंडर',
      gu: 'આગામી રીમાઇન્ડર',
      mr: 'पुढील स्मरणपत्रे',
      kn: 'ಮುಂಬರುವ ಜ್ಞಾಪನೆಗಳು',
    },
    routineOfferPrompt: {
      en: "I've understood your prescription. Would you like me to create a daily medicine routine so you don't forget your medicines?",
      hi: 'मैंने आपका पर्चा समझ लिया है। क्या आप चाहते हैं कि मैं रोज़ाना दवाई की दिनचर्या बना दूँ ताकि आप कोई दवाई न भूलें?',
      gu: 'મેં તમારું પ્રિસ્ક્રિપ્શન સમજી લીધું છે. શું હું તમારી દૈનિક દવાની દિનચર્યા બનાવી દઉં?',
      mr: 'मी तुमचे प्रिस्क्रिप्शन समजून घेतले आहे. मी तुमच्यासाठी रोजचे औषध वेळापत्रक तयार करू का?',
      kn: 'ನಿಮ್ಮ ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್ ಅನ್ನು ನಾನು ಅರ್ಥಮಾಡಿಕೊಂಡಿದ್ದೇನೆ. ದೈನಂದಿನ ಔಷಧಿ ವೇಳಾಪಟ್ಟಿಯನ್ನು ರಚಿಸಬೇಕೆ?',
    },
  },
  timeSlots: {
    morning: { en: 'Morning', hi: 'सुबह', gu: 'સવાર', mr: 'सकाळ', kn: 'ಬೆಳಿಗ್ಗೆ' },
    afternoon: { en: 'Afternoon', hi: 'दोपहर', gu: 'બપોર', mr: 'दुपार', kn: 'ಮಧ್ಯಾಹ್ನ' },
    evening: { en: 'Evening', hi: 'शाम', gu: 'સાંજ', mr: 'संध्याकाळ', kn: 'ಸಂಜೆ' },
    night: { en: 'Night', hi: 'रात', gu: 'રાત', mr: 'रात्र', kn: 'ರಾತ್ರಿ' },
  } as Record<TimeSlot, Record<Language, string>>,
  mealLabels: {
    before_food: { en: 'Before food', hi: 'खाने से पहले', gu: 'જમ્યા પહેલાં', mr: 'जेवणापूर्वी', kn: 'ಊಟಕ್ಕೆ ಮೊದಲು' },
    after_food: { en: 'After food', hi: 'खाने के बाद', gu: 'જમ્યા પછી', mr: 'जेवणानंतर', kn: 'ಊಟದ ನಂತರ' },
    with_food: { en: 'With food', hi: 'खाने के साथ', gu: 'જમતી વખતે', mr: 'जेवणासोबत', kn: 'ಊಟದ ಜೊತೆ' },
    anytime: { en: 'As prescribed', hi: 'निर्देशानुसार', gu: 'સૂચના મુજબ', mr: 'सल्ल्यानुसार', kn: 'ಸೂಚಿಸಿದಂತೆ' },
    unclear: { en: 'Confirm food timing', hi: 'खाने का समय पूछें', gu: 'જમવાનો સમય ચકાસો', mr: 'जेवणाची वेळ तपासा', kn: 'ಊಟದ ಸಮಯ ಖಚಿತಪಡಿಸಿ' },
  } as Record<string, Record<Language, string>>,
  reminder: {
    morningPrompt: {
      en: "It's time for your scheduled medicine. Have you taken it?",
      hi: 'आपकी तय की गई दवाई का समय हो गया है। क्या आपने इसे ले लिया है?',
      gu: 'તમારી નિયત દવાનો સમય થઈ ગયો છે. શું તમે દવા લીધી છે?',
      mr: 'आपल्या औषधाची वेळ झाली आहे. आपण औषध घेतले का?',
      kn: 'ನಿಮ್ಮ ನಿಗದಿತ ಔಷಧಿಯ ಸಮಯವಾಗಿದೆ. ನೀವು ಅದನ್ನು ತೆಗೆದುಕೊಂಡಿದ್ದೀರಾ?',
    },
    taken: { en: 'Taken', hi: 'ले ली', gu: 'લીધી', mr: 'घेतले', kn: 'ತೆಗೆದುಕೊಂಡೆ' },
    skipped: { en: 'Skipped', hi: 'छोड़ दी', gu: 'છોડી દીધી', mr: 'सोडले', kn: 'ಬಿಟ್ಟುಬಿಟ್ಟೆ' },
    later: { en: 'Remind later', hi: 'बाद में याद दिलाएं', gu: 'પછી યાદ કરાવો', mr: 'नंतर आठवण करा', kn: 'ನಂತರ ನೆನಪಿಸಿ' },
    statuses: {
      Confirmed: { en: 'Taken', hi: 'ली गई', gu: 'લીધી', mr: 'घेतली', kn: 'ತೆಗೆದುಕೊಂಡಿದೆ' },
      Skipped: { en: 'Skipped', hi: 'छोड़ी गई', gu: 'છોડી', mr: 'सोडले', kn: 'ಬಿಟ್ಟಿದೆ' },
      Missed: { en: 'Missed', hi: 'छूटी हुई', gu: 'ચૂકી ગયેલ', mr: 'चुकले', kn: 'ತಪ್ಪಿದೆ' },
      Unconfirmed: { en: 'Unconfirmed', hi: 'अपुष्ट', gu: 'અપુષ્ટ', mr: 'अपुष्ट', kn: 'ದೃಢೀಕರಿಸದ' },
    } as Record<DoseStatus, Record<Language, string>>,
  },
};

export function tr(entry: Record<Language, string> | undefined, lang: Language): string {
  if (!entry) return '';
  return entry[lang] || entry.en || '';
}
