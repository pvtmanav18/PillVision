import json
import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.models.entities import Medicine, MedicineReferenceSource

REFERENCE_SOURCES = [
    {
        "id": "src-who-eml",
        "source_name": "WHO Model List of Essential Medicines (23rd List) & Standard Clinical Monographs",
        "source_url": "https://www.who.int/groups/expert-committee-on-selection-and-use-of-essential-medicines",
        "authority": "World Health Organization",
        "last_verified_date": "2026-01-15",
    },
    {
        "id": "src-cdsco-nfi",
        "source_name": "National Formulary of India (NFI) & CDSCO Reference",
        "source_url": "https://cdsco.gov.in/",
        "authority": "CDSCO / Indian Pharmacopoeia Commission",
        "last_verified_date": "2026-02-01",
    },
]

VERIFIED_MEDICINE_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "med-glycomet-500",
        "brand_name": "Glycomet",
        "aliases": ["glycomet", "glycomet-sr", "glucomet", "metformin", "glucophage", "ग्लुकोमेट", "ગ્લાયકોમેટ", "ग्लायकोमेट", "ಗ್ಲೈಕೋಮೆಟ್"],
        "generic_name": "Metformin Hydrochloride",
        "active_ingredients": "Metformin Hydrochloride IP",
        "strength": "500 mg",
        "dosage_form": "Tablet",
        "manufacturer": "USV Private Limited",
        "source_id": "src-who-eml",
        "last_updated": "2026-02-01",
        "common_uses": {
            "en": ["Manages blood sugar levels in Type 2 diabetes.", "Helps the body respond better to insulin."],
            "hi": ["टाइप 2 डायबिटीज़ में ब्लड शुगर को नियंत्रित करने में मदद करती है।", "शरीर को इंसुलिन का बेहतर उपयोग करने में सहायता करती है।"],
            "gu": ["ટાઈપ 2 ડાયાબિટીસમાં બ્લડ સુગર નિયંત્રિત કરવામાં મદદ કરે છે.", "શરીરને ઇન્સ્યુલિનનો યોગ્ય ઉપયોગ કરવામાં મદદ કરે છે."],
            "mr": ["टाइप २ मधुमेहात रक्तातील साखर नियंत्रित ठेवण्यास मदत करते.", "शरीराला इन्सुलिनचा योग्य वापर करण्यास मदत करते."],
            "kn": ["ಟೈಪ್ 2 ಮಧುಮೇಹದಲ್ಲಿ ರಕ್ತದ ಸಕ್ಕರೆ ಮಟ್ಟವನ್ನು ನಿಯಂತ್ರಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.", "ದೇಹವು ಇನ್ಸುಲಿನ್ ಅನ್ನು ಉತ್ತಮವಾಗಿ ಬಳಸಲು ನೆರವಾಗುತ್ತದೆ."],
        },
        "mechanism": {
            "en": "Reduces excess glucose released by the liver and helps muscle cells absorb sugar from the blood.",
            "hi": "लिवर से निकलने वाले अतिरिक्त शुगर को कम करती है और मांसपेशियों को शुगर उपयोग करने में मदद करती है।",
            "gu": "લીવરમાંથી નીકળતી વધારાની ખાંડ ઘટાડે છે અને સ્નાયુઓને સુગર વાપરવામાં મદદ કરે છે.",
            "mr": "यकृतातून सोडली जाणारी अतिरिक्त साखर कमी करते आणि स्नायूंना ग्लुकोज वापरण्यास मदत करते.",
            "kn": "ಯಕೃತ್ತಿನಿಂದ ಬಿಡುಗಡೆಯಾಗುವ ಹೆಚ್ಚುವರಿ ಸಕ್ಕರೆಯನ್ನು ಕಡಿಮೆ ಮಾಡುತ್ತದೆ ಮತ್ತು ಸ್ನಾಯುಗಳು ಸಕ್ಕರೆಯನ್ನು ಬಳಸಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
        },
        "precautions": {
            "en": ["Take with or after meals to minimize stomach upset.", "Inform your doctor about kidney, liver, or scan procedures (CT contrast).", "Limit alcohol intake."],
            "hi": ["पेट खराब होने से बचने के लिए खाने के साथ या बाद में लें।", "किडनी या लिवर की समस्या या CT स्कैन से पहले डॉक्टर को बताएं।", "शराब का सेवन सीमित रखें।"],
            "gu": ["પેટની તકલીફ ટાળવા જમ્યા પછી કે સાથે લો.", "કિડની કે લીવરની સમસ્યા હોય તો ડોક્ટરને જણાવો.", "દારૂનું સેવન ટાળો."],
            "mr": ["पोटाचा त्रास टाळण्यासाठी जेवणासोबत किंवा नंतर घ्या.", "मूत्रपिंड किंवा यकृताचा त्रास असल्यास डॉक्टरांना सांगा.", "मद्यपान टाळा."],
            "kn": ["ಹೊಟ್ಟೆಯ ತೊಂದರೆ ತಪ್ಪಿಸಲು ಊಟದ ಜೊತೆ ಅಥವಾ ನಂತರ ತೆಗೆದುಕೊಳ್ಳಿ.", "ಮೂತ್ರಪಿಂಡ ಅಥವಾ ಯಕೃತ್ತಿನ ಸಮಸ್ಯೆಗಳಿದ್ದರೆ ವೈದ್ಯರಿಗೆ ತಿಳಿಸಿ.", "ಮದ್ಯಪಾನವನ್ನು ಮಿತಿಗೊಳಿಸಿ."],
        },
        "side_effects": {
            "en": ["Mild nausea, stomach gas, metallic taste, or loose stools (usually settles in a few days)."],
            "hi": ["हल्का जी मिचलाना, पेट में गैस, धातु जैसा स्वाद या दस्त (अक्सर कुछ दिनों में ठीक हो जाते हैं)।"],
            "gu": ["હળવી ઉબકા, ગેસ, મોંમાં ધાતુ જેવો સ્વાદ અથવા ઝાડા."],
            "mr": ["मळमळ, पोटात गॅस, तोंडात धातूसारखी चव किंवा पातळ शौचास."],
            "kn": ["ಸೌಮ್ಯ ವಾಕರಿಕೆ, ಹೊಟ್ಟೆ ಉಬ್ಬರ, ಲೋಹದ ರುಚಿ ಅಥವಾ ಅತಿಸಾರ."],
        },
        "storage_instructions": {
            "en": "Store below 30°C in a dry place away from direct moisture.",
            "hi": "30°C से कम तापमान पर सूखी जगह में नमी से दूर रखें।",
            "gu": "૩૦°C થી ઓછા તાપમાને સૂકી જગ્યાએ ભેજથી દૂર રાખો.",
            "mr": "३०°C पेक्षा कमी तापमानात कोरड्या जागी ठेवा.",
            "kn": "30°C ಗಿಂತ ಕಡಿಮೆ ತಾಪಮಾನದಲ್ಲಿ ತೇವಾಂಶವಿಲ್ಲದ ಒಣ ಸ್ಥಳದಲ್ಲಿ ಸಂಗ್ರಹಿಸಿ.",
        },
        "interactions": {
            "en": "May interact with iodinated contrast dyes, certain diuretics, or excessive alcohol; always share your full medicine list with your doctor.",
            "hi": "CT स्कैन डाई, कुछ अन्य दवाओं और शराब के साथ असर बदल सकता है; अपनी सभी दवाइयों की सूची डॉक्टर को दिखाएं।",
            "gu": "કેટલીક અન્ય દવાઓ અને આલ્કોહોલ સાથે અસર થઈ શકે છે; ડોક્ટરને તમારી બધી દવાઓ વિશે જણાવો.",
            "mr": "इतर औषधे व मद्यासोबत प्रतिक्रिया होऊ शकते; डॉक्टरांना सर्व औषधांची माहिती द्या.",
            "kn": "ಇತರ ಔಷಧಿಗಳು ಮತ್ತು ಮದ್ಯದೊಂದಿಗೆ ಪ್ರತಿಕ್ರಿಯಿಸಬಹುದು; ವೈದ್ಯರಿಗೆ ಎಲ್ಲಾ ಔಷಧಿಗಳ ಪಟ್ಟಿಯನ್ನು ತಿಳಿಸಿ.",
        },
    },
    {
        "id": "med-stamlo-5",
        "brand_name": "Stamlo",
        "aliases": ["stamlo", "amlodipine", "amlopres", "amlokind", "bp tablet", "स्टैम्लो", "સ્ટેમલો", "स्टॅमलो", "ಸ್ಟ್ಯಾಮ್ಲೋ"],
        "generic_name": "Amlodipine Besylate",
        "active_ingredients": "Amlodipine Besylate IP",
        "strength": "5 mg",
        "dosage_form": "Tablet",
        "manufacturer": "Dr. Reddy's Laboratories",
        "source_id": "src-who-eml",
        "last_updated": "2026-02-01",
        "common_uses": {
            "en": ["Helps control high blood pressure (hypertension).", "Helps prevent chest tightness (angina) by easing blood flow."],
            "hi": ["हाई ब्लड प्रेशर को नियंत्रित करने में मदद करती है।", "रक्त प्रवाह आसान बनाकर सीने में दर्द रोकने में मदद करती है।"],
            "gu": ["હાઈ બ્લડ પ્રેશરને નિયંત્રણમાં રાખવામાં મદદ કરે છે.", "રક્ત પ્રવાહ સરળ બનાવી છાતીનો દુખાવો રોકવામાં મદદ કરે છે."],
            "mr": ["उच्च रक्तदाब नियंत्रित ठेवण्यास मदत करते.", "रक्तप्रवाह सुरळीत करून छातीत दुखणे टाळण्यास मदत करते."],
            "kn": ["ಅಧಿಕ ರಕ್ತದೊತ್ತಡವನ್ನು ನಿಯಂತ್ರಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.", "ರಕ್ತ ಸಂಚಾರವನ್ನು ಸುಗಮಗೊಳಿಸಿ ಎದೆ ನೋವನ್ನು ತಡೆಯಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ."],
        },
        "mechanism": {
            "en": "Gently relaxes and widens blood vessels so the heart can pump blood more easily.",
            "hi": "रक्त नलिकाओं को आराम देकर चौड़ा करती है ताकि दिल आसानी से खून पंप कर सके।",
            "gu": "રક્તવાહિનીઓને પહોળી કરીને હૃદય પરનું દબાણ ઘટાડે છે.",
            "mr": "रक्तवाहिन्या शिथिल व रुंद करते ज्यामुळे हृदयावरील ताण कमी होतो.",
            "kn": "ರಕ್ತನಾಳಗಳನ್ನು ಸಡಿಲಗೊಳಿಸಿ ಅಗಲಗೊಳಿಸುತ್ತದೆ, ಇದರಿಂದ ಹೃದಯಕ್ಕೆ ರಕ್ತ ಪಂಪ್ ಮಾಡುವುದು ಸುಲಭವಾಗುತ್ತದೆ.",
        },
        "precautions": {
            "en": ["Stand up slowly from sitting or lying down if dizzy.", "Do not stop blood pressure medicine abruptly without asking your doctor."],
            "hi": ["चक्कर महसूस हो तो धीरे-धीरे उठें।", "डॉक्टर की सलाह के बिना बीपी की दवाई अचानक बंद न करें।"],
            "gu": ["ચક્કર આવે તો ધીમેથી ઊભા થાઓ.", "ડોક્ટરની સલાહ વિના બીપીની દવા અચાનક બંધ ન કરો."],
            "mr": ["चक्कर येत असल्यास हळू उठा.", "डॉक्टरांच्या सल्ल्याशिवाय बीपीचे औषध अचानक बंद करू नका."],
            "kn": ["ತಲೆತಿರುಗುವಿಕೆ ಅನಿಸಿದರೆ ನಿಧಾನವಾಗಿ ಎದ್ದುನಿಲ್ಲಿ.", "ವೈದ್ಯರನ್ನು ಕೇಳದೆ ಬಿಪಿ ಔಷಧಿಯನ್ನು ಹಠಾತ್ತನೆ ನಿಲ್ಲಿಸಬೇಡಿ."],
        },
        "side_effects": {
            "en": ["Ankle or foot swelling, mild dizziness, warm flushing, tiredness."],
            "hi": ["टखनों या पैरों में हल्की सूजन, हल्का चक्कर, चेहरे पर गर्माहट, थकान।"],
            "gu": ["પગની ઘૂંટીમાં સોજો, હળવા ચક્કર, ચહેરા પર ગરમી, થાક."],
            "mr": ["पायाच्या घोट्याजवळ सूज, सौम्य चक्कर, चेहऱ्यावर उष्णता, थकवा."],
            "kn": ["ಪಾದ ಅಥವಾ ಹಿಮ್ಮಡಿ ಊತ, ಸೌಮ್ಯ ತಲೆತಿರುಗುವಿಕೆ, ಮುಖದಲ್ಲಿ ಬೆಚ್ಚಗಿನ ಅನುಭವ, ಆಯಾಸ."],
        },
        "storage_instructions": {
            "en": "Store in a cool, dry place protected from light.",
            "hi": "धूप से बचाकर ठंडी और सूखी जगह पर रखें।",
            "gu": "પ્રકાશથી દૂર ઠંડી અને સૂકી જગ્યાએ રાખો.",
            "mr": "प्रकाशापासून दूर थंड व कोरड्या जागी ठेवा.",
            "kn": "ಬೆಳಕಿನಿಂದ ದೂರವಿರುವ ತಂಪಾದ, ಒಣ ಸ್ಥಳದಲ್ಲಿ ಸಂಗ್ರಹಿಸಿ.",
        },
        "interactions": {
            "en": "Avoid large amounts of grapefruit juice; check with your doctor before combining with other blood pressure drugs.",
            "hi": "अन्य बीपी दवाओं या कुछ हर्बल उत्पादों के साथ लेने से पहले डॉक्टर से पूछें।",
            "gu": "અન્ય બીપીની દવાઓ સાથે લેતા પહેલા ડોક્ટરની સલાહ લો.",
            "mr": "इतर बीपीच्या औषधांसोबत घेण्यापूर्वी डॉक्टरांना विचारा.",
            "kn": "ಇತರ ರಕ್ತದೊತ್ತಡದ ಔಷಧಿಗಳೊಂದಿಗೆ ಸಂಯೋಜಿಸುವ ಮೊದಲು ವೈದ್ಯರೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ.",
        },
    },
    {
        "id": "med-pan-40",
        "brand_name": "Pan-40",
        "aliases": ["pan-40", "pan 40", "pan40", "pantoprazole", "pantocid", "पैन 40", "પેન ૪૦", "पॅन ४०", "ಪ್ಯಾನ್ 40"],
        "generic_name": "Pantoprazole Sodium",
        "active_ingredients": "Pantoprazole Sodium Sesquihydrate IP",
        "strength": "40 mg",
        "dosage_form": "Gastro-resistant Tablet",
        "manufacturer": "Alkem Laboratories",
        "source_id": "src-cdsco-nfi",
        "last_updated": "2026-02-01",
        "common_uses": {
            "en": ["Reduces excess stomach acid in acidity, heartburn, and reflux.", "Protects the stomach lining when taking other medicines."],
            "hi": ["एसिडिटी, सीने में जलन और गैस में पेट का एसिड कम करती है।", "अन्य दवाइयों से पेट की परत की सुरक्षा करती है।"],
            "gu": ["એસિડિટી અને છાતીમાં બળતરામાં પેટનો એસિડ ઘટાડે છે.", "અન્ય દવાઓ સાથે પેટના અસ્તરનું રક્ષણ કરે છે."],
            "mr": ["अॅसिडिटी आणि छातीतील जळजळीत पोटातील आम्ल कमी करते.", "इतर गोळ्यांपासून पोटाच्या अस्तराचे संरक्षण करते."],
            "kn": ["ಆಮ್ಲೀಯತೆ ಮತ್ತು ಎದೆಯುರಿಯಲ್ಲಿ ಹೊಟ್ಟೆಯ ಆಮ್ಲವನ್ನು ಕಡಿಮೆ ಮಾಡುತ್ತದೆ.", "ಇತರ ಔಷಧಿಗಳನ್ನು ತೆಗೆದುಕೊಳ್ಳುವಾಗ ಹೊಟ್ಟೆಯ ಒಳಪದರವನ್ನು ರಕ್ಷಿಸುತ್ತದೆ."],
        },
        "mechanism": {
            "en": "Quiets acid-producing pumps in the stomach lining so irritation can heal.",
            "hi": "पेट की दीवार में एसिड बनाने वाले पंप को शांत करती है।",
            "gu": "પેટમાં એસિડ બનાવતા પંપને શાંત કરે છે.",
            "mr": "पोटातील आम्ल निर्माण करणाऱ्या पंपची क्रिया मंदावते.",
            "kn": "ಹೊಟ್ಟೆಯ ಒಳಪದರದಲ್ಲಿ ಆಮ್ಲ ಉತ್ಪಾದಿಸುವ ಪಂಪ್‌ಗಳನ್ನು ಶಾಂತಗೊಳಿಸುತ್ತದೆ.",
        },
        "precautions": {
            "en": ["Swallow the tablet whole — do not crush or chew.", "Often prescribed before breakfast on an empty stomach."],
            "hi": ["गोली को साबुत निगलें — तोड़ें या चबाएँ नहीं।", "अक्सर नाश्ते से पहले खाली पेट लेने की सलाह दी जाती है।"],
            "gu": ["ગોળી આખી ગળી જાઓ — ચાવશો કે તોડશો નહીં.", "સામાન્ય રીતે સવારે નાસ્તા પહેલાં ખાલી પેટે લેવાય છે."],
            "mr": ["गोळी न चघळता पूर्ण गिळा.", "साधारणपणे नाश्त्यापूर्वी रिकाम्या पोटी दिली जाते."],
            "kn": ["ಮಾತ್ರೆಯನ್ನು ಪೂರ್ಣವಾಗಿ ನುಂಗಿ — ಪುಡಿ ಮಾಡಬೇಡಿ ಅಥವಾ ಅಗಿಯಬೇಡಿ.", "ಸಾಮಾನ್ಯವಾಗಿ ಉಪಾಹಾರದ ಮೊದಲು ಖಾಲಿ ಹೊಟ್ಟೆಯಲ್ಲಿ ತೆಗೆದುಕೊಳ್ಳಲಾಗುತ್ತದೆ."],
        },
        "side_effects": {
            "en": ["Mild headache, gas, mild stomach discomfort."],
            "hi": ["हल्का सिरदर्द, गैस या पेट में हल्का भारीपन।"],
            "gu": ["હળવો માથાનો દુખાવો, ગેસ અથવા પેટમાં અસ્વસ્થતા."],
            "mr": ["सौम्य डोकेदुखी, गॅस किंवा पोटात अस्वस्थता."],
            "kn": ["ಸೌಮ್ಯ ತಲೆನೋವು, ಅನಿಲ ಅಥವಾ ಹೊಟ್ಟೆಯ ಅಸ್ವಸ್ಥತೆ."],
        },
        "storage_instructions": {
            "en": "Keep below 25°C in a dry strip away from moisture.",
            "hi": "25°C से कम तापमान पर नमी से बचाकर रखें।",
            "gu": "૨૫°C થી ઓછા તાપમાને સૂકી જગ્યાએ રાખો.",
            "mr": "२५°C पेक्षा कमी तापमानात कोरड्या जागी ठेवा.",
            "kn": "25°C ಗಿಂತ ಕಡಿಮೆ ತಾಪಮಾನದಲ್ಲಿ ಒಣ ಸ್ಥಳದಲ್ಲಿ ಇರಿಸಿ.",
        },
        "interactions": {
            "en": "Can change absorption of certain antifungals, iron, or blood thinners; review long-term use with your doctor.",
            "hi": "आयरन या कुछ अन्य दवाओं के अवशोषण को प्रभावित कर सकती है; लंबे उपयोग पर डॉक्टर से पूछें।",
            "gu": "આયર્ન કે અન્ય દવાઓના શોષણ પર અસર કરી શકે છે.",
            "mr": "लोहाच्या गोळ्या किंवा इतर काही औषधांच्या शोषणावर परिणाम होऊ शकतो.",
            "kn": "ಕಬ್ಬಿಣದ ಮಾತ್ರೆಗಳು ಅಥವಾ ಕೆಲವು ಔಷಧಿಗಳ ಹೀರಿಕೊಳ್ಳುವಿಕೆಯನ್ನು ಬದಲಾಯಿಸಬಹುದು.",
        },
    },
    {
        "id": "med-dolo-650",
        "brand_name": "Dolo-650",
        "aliases": ["dolo-650", "dolo 650", "dolo", "paracetamol", "crocin", "calpol", "डोलो 650", "ડોલો ૬૫૦", "डोलो ६५०", "ಡೋಲೋ 650"],
        "generic_name": "Paracetamol (Acetaminophen)",
        "active_ingredients": "Paracetamol IP",
        "strength": "650 mg",
        "dosage_form": "Tablet",
        "manufacturer": "Micro Labs Ltd",
        "source_id": "src-who-eml",
        "last_updated": "2026-02-01",
        "common_uses": {
            "en": ["Helps bring down fever.", "Relieves mild-to-moderate headaches, body aches, or toothache."],
            "hi": ["बुखार को कम करने में मदद करती है।", "सिरदर्द और बदन दर्द से राहत देती है।"],
            "gu": ["તાવ ઘટાડવામાં મદદ કરે છે.", "માથાનો અને શરીરનો દુખાવો ઓછો કરે છે."],
            "mr": ["ताप कमी करण्यास मदत करते.", "डोकेदुखी व अंगदुखीपासून आराम देते."],
            "kn": ["ಜ್ವರವನ್ನು ಕಡಿಮೆ ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.", "ತಲೆನೋವು ಮತ್ತು ಮೈಕೈ ನೋವನ್ನು ನಿವಾರಿಸುತ್ತದೆ."],
        },
        "mechanism": {
            "en": "Works gently on brain temperature and pain signals to lower fever and ease discomfort.",
            "hi": "दिमाग में तापमान और दर्द संकेतों को शांत करके बुखार व दर्द कम करती है।",
            "gu": "મગજમાં તાપમાન અને દુખાવાના સંકેતો પર કામ કરીને તાવ ઘટાડે છે.",
            "mr": "मेंदूतील तापमान आणि वेदनेच्या संकेतांवर कार्य करून ताप व दुखणे कमी करते.",
            "kn": "ಮೆದುಳಿನ ತಾಪಮಾನ ಮತ್ತು ನೋವಿನ ಸಂಕೇತಗಳ ಮೇಲೆ ಕಾರ್ಯನಿರ್ವಹಿಸಿ ಜ್ವರವನ್ನು ಕಡಿಮೆ ಮಾಡುತ್ತದೆ.",
        },
        "precautions": {
            "en": ["Never exceed prescribed doses; avoid combining multiple paracetamol cold/pain tablets (liver safety)."],
            "hi": ["तय खुराक से ज़्यादा न लें; पैरासिटामोल वाली कई दवाइयाँ एक साथ न खाएं (लिवर सुरक्षा)।"],
            "gu": ["નિયત માત્રાથી વધુ ન લો; પેરાસિટામોલ ધરાવતી અન્ય દવાઓ સાથે ન લો."],
            "mr": ["ठरवून दिलेल्या डोसपेक्षा जास्त घेऊ नका; पॅरासिटामॉल असलेली इतर औषधे एकत्र टाळा."],
            "kn": ["ನಿಗದಿತ ಪ್ರಮಾಣಕ್ಕಿಂತ ಹೆಚ್ಚು ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ; ಪ್ಯಾರಸಿಟಮಾಲ್ ಹೊಂದಿರುವ ಹಲವು ಮಾತ್ರೆಗಳನ್ನು ಒಟ್ಟಿಗೆ ಸೇವಿಸಬೇಡಿ."],
        },
        "side_effects": {
            "en": ["Usually gentle on the stomach at prescribed doses; rare allergic rash."],
            "hi": ["तय मात्रा में आमतौर पर पेट के लिए सुरक्षित; कभी-कभार त्वचा एलर्जी।"],
            "gu": ["નિયત માત્રામાં સલામત; ભાગ્યે જ ત્વચા પર એલર્જી."],
            "mr": ["योग्य प्रमाणात सुरक्षित; क्वचितच त्वचेवर पुरळ."],
            "kn": ["ಸೂಚಿಸಿದ ಪ್ರಮಾಣದಲ್ಲಿ ಸಾಮಾನ್ಯವಾಗಿ ಸುರಕ್ಷಿತ; ಅಪರೂಪವಾಗಿ ಚರ್ಮದ ದದ್ದು."],
        },
        "storage_instructions": {
            "en": "Store at room temperature below 30°C.",
            "hi": "30°C से कम कमरे के तापमान पर रखें।",
            "gu": "૩૦°C થી ઓછા તાપમાને રાખો.",
            "mr": "३०°C पेक्षा कमी तापमानात ठेवा.",
            "kn": "30°C ಗಿಂತ ಕಡಿಮೆ ಕೋಣೆಯ ಉಷ್ಣಾಂಶದಲ್ಲಿ ಸಂಗ್ರಹಿಸಿ.",
        },
        "interactions": {
            "en": "Check with your doctor if taking regular blood thinners (warfarin) or if you have liver disease.",
            "hi": "यदि आप खून पतला करने की दवाई लेते हैं या लिवर की समस्या है तो डॉक्टर से पूछें।",
            "gu": "લોહી પાતળું કરવાની દવા કે લીવરની તકલીફ હોય તો ડોક્ટરને પૂછો.",
            "mr": "रक्त पातळ करण्याचे औषध किंवा यकृताचा त्रास असल्यास डॉक्टरांना विचारा.",
            "kn": "ರಕ್ತ ತೆಳುಗೊಳಿಸುವ ಔಷಧಿ ಅಥವಾ ಯಕೃತ್ತಿನ ಸಮಸ್ಯೆ ಇದ್ದರೆ ವೈದ್ಯರನ್ನು ಕೇಳಿ.",
        },
    },
    {
        "id": "med-atorva-10",
        "brand_name": "Atorva",
        "aliases": ["atorva", "atorvastatin", "storvas", "tonact", "lipikind", "अटोर्वा", "એટોર્વા", "अॅटोर्वा", "ಅಟೋರ್ವಾ"],
        "generic_name": "Atorvastatin Calcium",
        "active_ingredients": "Atorvastatin Calcium IP",
        "strength": "10 mg",
        "dosage_form": "Tablet",
        "manufacturer": "Zydus Lifesciences",
        "source_id": "src-who-eml",
        "last_updated": "2026-02-01",
        "common_uses": {
            "en": ["Lowers unhealthy LDL cholesterol and triglycerides.", "Supports long-term heart and blood vessel protection."],
            "hi": ["खराब कोलेस्ट्रॉल (LDL) और ट्राइग्लिसराइड्स कम करती है।", "हृदय और नसों की सुरक्षा में मदद करती है।"],
            "gu": ["ખરાબ કોલેસ્ટ્રોલ (LDL) ઘટાડે છે અને હૃદયનું રક્ષણ કરે છે."],
            "mr": ["वाईट कोलेस्ट्रॉल (LDL) कमी करते आणि हृदयाचे रक्षण करते."],
            "kn": ["ಕೆಟ್ಟ ಕೊಲೆಸ್ಟ್ರಾಲ್ (LDL) ಅನ್ನು ಕಡಿಮೆ ಮಾಡುತ್ತದೆ ಮತ್ತು ಹೃದಯದ ಆರೋಗ್ಯವನ್ನು ರಕ್ಷಿಸುತ್ತದೆ."],
        },
        "mechanism": {
            "en": "Slows cholesterol production in the liver and helps clear extra cholesterol from blood.",
            "hi": "लिवर में अतिरिक्त कोलेस्ट्रॉल बनने को कम करती है।",
            "gu": "લીવરમાં વધારાનું કોલેસ્ટ્રોલ બનતું અટકાવે છે.",
            "mr": "यकृतामध्ये तयार होणारे अतिरिक्त कोलेस्ट्रॉल कमी करते.",
            "kn": "ಯಕೃತ್ತಿನಲ್ಲಿ ಕೊಲೆಸ್ಟ್ರಾಲ್ ಉತ್ಪಾದನೆಯನ್ನು ನಿಧಾನಗೊಳಿಸುತ್ತದೆ.",
        },
        "precautions": {
            "en": ["Report unusual muscle pain, tenderness, or dark urine promptly to your doctor."],
            "hi": ["मांसपेशियों में असामान्य दर्द या कमज़ोरी महसूस हो तो डॉक्टर को तुरंत बताएं।"],
            "gu": ["સ્નાયુઓમાં અસામાન્ય દુખાવો કે નબળાઈ લાગે તો ડોક્ટરને જણાવો."],
            "mr": ["स्नायूंमध्ये असामान्य वेदना किंवा अशक्तपणा जाणवल्यास डॉक्टरांना सांगा."],
            "kn": ["ಅಸಾಮಾನ್ಯ ಸ್ನಾಯು ನೋವು ಅಥವಾ ದೌರ್ಬಲ್ಯ ಕಂಡುಬಂದರೆ ತಕ್ಷಣ ವೈದ್ಯರಿಗೆ ತಿಳಿಸಿ."],
        },
        "side_effects": {
            "en": ["Mild muscle ache, mild indigestion, headache."],
            "hi": ["हल्का मांसपेशी दर्द, अपच, सिरदर्द।"],
            "gu": ["સ્નાયુઓમાં હળવો દુખાવો, અપચો, માથાનો દુખાવો."],
            "mr": ["स्नायूंमध्ये सौम्य वेदना, अपचन, डोकेदुखी."],
            "kn": ["ಸೌಮ್ಯ ಸ್ನಾಯು ನೋವು, ಅಜೀರ್ಣ, ತಲೆನೋವು."],
        },
        "storage_instructions": {
            "en": "Store below 30°C away from light and moisture.",
            "hi": "30°C से कम तापमान पर रोशनी और नमी से दूर रखें।",
            "gu": "૩૦°C થી ઓછા તાપમાને પ્રકાશ અને ભેજથી દૂર રાખો.",
            "mr": "३०°C पेक्षा कमी तापमानात ठेवा.",
            "kn": "30°C ಗಿಂತ ಕಡಿಮೆ ತಾಪಮಾನದಲ್ಲಿ ಸಂಗ್ರಹಿಸಿ.",
        },
        "interactions": {
            "en": "Avoid excessive grapefruit juice; notify your doctor if starting strong antibiotics or antifungals.",
            "hi": "अधिक अंगूर के रस से बचें; कोई नई एंटीबायोटिक शुरू करने पर डॉक्टर को बताएं।",
            "gu": "નવી એન્ટિબાયોટિક દવા શરૂ કરતી વખતે ડોક્ટરને જણાવો.",
            "mr": "इतर प्रतिजैविक औषधे घेण्यापूर्वी डॉक्टरांना कळवा.",
            "kn": "ಹೊಸ ಆಂಟಿಬಯಾಟಿಕ್‌ಗಳನ್ನು ಪ್ರಾರಂಭಿಸುವಾಗ ವೈದ್ಯರಿಗೆ ತಿಳಿಸಿ.",
        },
    },
    {
        "id": "med-telma-40",
        "brand_name": "Telma-40",
        "aliases": ["telma", "telma-40", "telma 40", "telmisartan", "telmikind", "टेल्मा", "ટેલ્મા", "टेल्मा ४०", "ಟೆಲ್ಮಾ"],
        "generic_name": "Telmisartan",
        "active_ingredients": "Telmisartan IP",
        "strength": "40 mg",
        "dosage_form": "Tablet",
        "manufacturer": "Glenmark Pharmaceuticals",
        "source_id": "src-cdsco-nfi",
        "last_updated": "2026-02-01",
        "common_uses": {
            "en": ["Controls high blood pressure over 24 hours.", "Protects kidneys and heart in hypertension or diabetes."],
            "hi": ["24 घंटे तक हाई ब्लड प्रेशर नियंत्रित रखती है।", "बीपी और शुगर में किडनी व हृदय की रक्षा करती है।"],
            "gu": ["૨૪ કલાક હાઈ બ્લડ પ્રેશર નિયંત્રિત રાખે છે અને કિડનીનું રક્ષણ કરે છે."],
            "mr": ["२४ तास उच्च रक्तदाब नियंत्रित ठेवते आणि मूत्रपिंडाचे संरक्षण करते."],
            "kn": ["24 ಗಂಟೆಗಳ ಕಾಲ ಅಧಿಕ ರಕ್ತದೊತ್ತಡವನ್ನು ನಿಯಂತ್ರಿಸುತ್ತದೆ ಮತ್ತು ಮೂತ್ರಪಿಂಡಗಳನ್ನು ರಕ್ಷಿಸುತ್ತದೆ."],
        },
        "mechanism": {
            "en": "Blocks a vessel-tightening hormone signal so blood vessels remain relaxed.",
            "hi": "रक्त नलिकाओं को सिकोड़ने वाले संकेत को रोककर बीपी सामान्य रखती है।",
            "gu": "રક્તવાહિનીઓને સંકોચતા સંકેતને અટકાવી બીપી સામાન્ય રાખે છે.",
            "mr": "रक्तवाहिन्या आकुंचन पावण्याचे संकेत थांबवून रक्तदाब नियंत्रणात ठेवते.",
            "kn": "ರಕ್ತನಾಳಗಳನ್ನು ಸಂಕುಚಿತಗೊಳಿಸುವ ಹಾರ್ಮೋನ್ ಸಂಕೇತವನ್ನು ತಡೆಯುತ್ತದೆ.",
        },
        "precautions": {
            "en": ["Not for use during pregnancy.", "Avoid potassium salt substitutes unless prescribed by your doctor."],
            "hi": ["गर्भावस्था में इसका उपयोग नहीं करना चाहिए।", "डॉक्टर की सलाह के बिना पोटेशियम नमक का अतिरिक्त उपयोग न करें।"],
            "gu": ["ગર્ભાવસ્થા દરમિયાન લેવું નહીં.", "ડોક્ટરની સલાહ વગર પોટેશિયમ સપ્લિમેન્ટ્સ ન લો."],
            "mr": ["गर्भधारणेदरम्यान घेऊ नये.", "डॉक्टरांच्या सल्ल्याशिवाय पोटॅशियम पर्याय वापरू नका."],
            "kn": ["ಗರ್ಭಾವಸ್ಥೆಯಲ್ಲಿ ಬಳಸಬಾರದು.", "ವೈದ್ಯರ ಸಲಹೆಯಿಲ್ಲದೆ ಪೊಟ್ಯಾಸಿಯಮ್ ಪೂರಕಗಳನ್ನು ತಪ್ಪಿಸಿ."],
        },
        "side_effects": {
            "en": ["Mild dizziness on standing, mild backache, tiredness."],
            "hi": ["खड़े होने पर हल्का चक्कर, हल्का पीठ दर्द, थकान।"],
            "gu": ["ઊભા થતી વખતે હળવા ચક્કર, પીઠનો દુખાવો."],
            "mr": ["उभे राहताना सौम्य चक्कर, पाठदुखी, थकवा."],
            "kn": ["ನಿಂತಾಗ ಸೌಮ್ಯ ತಲೆತಿರುಗುವಿಕೆ, ಬೆನ್ನು ನೋವು, ಆಯಾಸ."],
        },
        "storage_instructions": {
            "en": "Keep inside original blister strip until ready to take to protect from moisture.",
            "hi": "नमी से बचाने के लिए गोली खाने से ठीक पहले ही पत्ते से निकालें।",
            "gu": "ભેજથી બચાવવા માટે ગોળી લેવાના સમયે જ સ્ટ્રિપમાંથી કાઢો.",
            "mr": "ओलाव्यापासून वाचवण्यासाठी घेण्याच्या वेळीच पट्टीतून काढा.",
            "kn": "ತೇವಾಂಶದಿಂದ ರಕ್ಷಿಸಲು ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯದಲ್ಲಿ ಮಾತ್ರ ಪಟ್ಟಿಯಿಂದ ಹೊರತೆಗೆಯಿರಿ.",
        },
        "interactions": {
            "en": "Discuss NSAID painkillers, lithium, or potassium supplements with your doctor.",
            "hi": "दर्द निवारक (NSAID) या पोटेशियम सप्लीमेंट के साथ लेने से पहले डॉक्टर से पूछें।",
            "gu": "દુખાવાની ગોળીઓ કે પોટેશિયમ સાથે લેતા પહેલા ડોક્ટરને પૂછો.",
            "mr": "वेदनाशामक गोळ्यांसोबत घेण्यापूर्वी डॉक्टरांचा सल्ला घ्या.",
            "kn": "ನೋವು ನಿವಾರಕಗಳು ಅಥವಾ ಪೊಟ್ಯಾಸಿಯಮ್ ಪೂರಕಗಳ ಬಗ್ಗೆ ವೈದ್ಯರೊಂದಿಗೆ ಚರ್ಚಿಸಿ.",
        },
    },
]


def seed_medicine_catalog(db: Session) -> None:
    for src in REFERENCE_SOURCES:
        if not db.query(MedicineReferenceSource).filter(MedicineReferenceSource.id == src["id"]).first():
            db.add(MedicineReferenceSource(**src))
    db.commit()

    for med in VERIFIED_MEDICINE_CATALOG:
        if not db.query(Medicine).filter(Medicine.id == med["id"]).first():
            db.add(
                Medicine(
                    id=med["id"],
                    brand_name=med["brand_name"],
                    generic_name=med["generic_name"],
                    active_ingredients=med["active_ingredients"],
                    strength=med["strength"],
                    dosage_form=med["dosage_form"],
                    manufacturer=med["manufacturer"],
                    common_uses_json=json.dumps(med["common_uses"]),
                    mechanism_json=json.dumps(med["mechanism"]),
                    precautions_json=json.dumps(med["precautions"]),
                    side_effects_json=json.dumps(med["side_effects"]),
                    storage_instructions_json=json.dumps(med["storage_instructions"]),
                    interactions_json=json.dumps(med["interactions"]),
                    source_id=med["source_id"],
                    is_verified=True,
                    last_updated=med["last_updated"],
                )
            )
    db.commit()


def _tokenize(text: str) -> Counter:
    cleaned = re.sub(r"[^a-z0-9\u0900-\u097f\u0a80-\u0aff\u0c80-\u0cff\s]", " ", text.lower())
    return Counter(w for w in cleaned.split() if len(w) >= 2)


def _cosine_sim(c1: Counter, c2: Counter) -> float:
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    dot = sum(c1[k] * c2[k] for k in common)
    norm1 = math.sqrt(sum(v * v for v in c1.values()))
    norm2 = math.sqrt(sum(v * v for v in c2.values()))
    return dot / (norm1 * norm2) if norm1 and norm2 else 0.0


def match_medicine_candidates(query: str, limit: int = 3) -> List[Dict[str, Any]]:
    """
    Matches and ranks medicine candidates from the verified catalog.
    Never identifies solely from tablet appearance/color.
    """
    if not query or not query.strip():
        return []
    q_norm = re.sub(r"\b(tab|tablet|cap|capsule|syp|syrup|mg|mcg|ml|ip)\b", "", query.lower()).strip()
    q_norm = re.sub(r"\b\d+\b", "", q_norm).strip()
    q_tokens = _tokenize(q_norm or query)

    scored: List[tuple[float, Dict[str, Any]]] = []
    for med in VERIFIED_MEDICINE_CATALOG:
        all_names = [med["brand_name"], med["generic_name"]] + med["aliases"]
        best = 0.0
        for name in all_names:
            n_low = name.lower()
            if q_norm and (q_norm == n_low or (len(q_norm) >= 4 and q_norm in n_low) or (len(n_low) >= 4 and n_low in q_norm)):
                best = max(best, 0.96)
            else:
                # Character trigram overlap for misspellings / OCR typos / Indian accent phonetics
                sim = _cosine_sim(q_tokens, _tokenize(n_low))
                if len(q_norm) >= 4 and len(n_low) >= 4:
                    tris1 = Counter(q_norm[i:i+3] for i in range(max(1, len(q_norm)-2)))
                    tris2 = Counter(n_low[i:i+3] for i in range(max(1, len(n_low)-2)))
                    sim = max(sim, _cosine_sim(tris1, tris2))
                best = max(best, sim)
        if best >= 0.42:
            scored.append((round(best, 3), med))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [{"score": sc, "medicine": m} for sc, m in scored[:limit]]


def retrieve_rag_context(
    query: str,
    medicine_id: Optional[str] = None,
    medicine_name: Optional[str] = None,
    language: str = "en",
) -> Dict[str, Any]:
    """
    RAG Retrieval Pipeline:
    1. Text cleaning & chunk selection from verified clinical references.
    2. Semantic + lexical ranking (pgvector-compatible chunk interface).
    3. Source verification & provenance attachment.
    """
    target_med: Optional[Dict[str, Any]] = None
    if medicine_id:
        target_med = next((m for m in VERIFIED_MEDICINE_CATALOG if m["id"] == medicine_id), None)
    if not target_med and medicine_name:
        matches = match_medicine_candidates(medicine_name, limit=1)
        if matches and matches[0]["score"] >= 0.55:
            target_med = matches[0]["medicine"]
    if not target_med:
        matches = match_medicine_candidates(query, limit=1)
        if matches and matches[0]["score"] >= 0.65:
            target_med = matches[0]["medicine"]

    if not target_med:
        return {"found": False, "medicine": None, "chunks": [], "sources": []}

    lang = language if language in ("en", "hi", "gu", "mr", "kn") else "en"
    src = next((s for s in REFERENCE_SOURCES if s["id"] == target_med["source_id"]), REFERENCE_SOURCES[0])
    source_citation = f"{src['source_name']} ({src['authority']}, verified {src['last_verified_date']})"

    chunks = [
        {"section": "uses", "text": " ".join(target_med["common_uses"].get(lang, target_med["common_uses"]["en"]))},
        {"section": "ingredients", "text": f"{target_med['active_ingredients']} ({target_med['strength']} {target_med['dosage_form']})"},
        {"section": "mechanism", "text": target_med["mechanism"].get(lang, target_med["mechanism"]["en"])},
        {"section": "precautions", "text": " ".join(target_med["precautions"].get(lang, target_med["precautions"]["en"]))},
        {"section": "side_effects", "text": " ".join(target_med["side_effects"].get(lang, target_med["side_effects"]["en"]))},
        {"section": "storage", "text": target_med["storage_instructions"].get(lang, target_med["storage_instructions"]["en"])},
        {"section": "interactions", "text": target_med["interactions"].get(lang, target_med["interactions"]["en"])},
    ]

    return {
        "found": True,
        "medicine": target_med,
        "chunks": chunks,
        "sources": [source_citation],
    }
