'use client';

import React, { useRef, useState } from 'react';
import {
  AlertTriangle,
  CalendarPlus,
  Camera,
  CheckCircle2,
  FileText,
  HelpCircle,
  RotateCw,
  Sparkles,
  Upload,
  X,
} from 'lucide-react';
import { I18N, tr } from '@/data/i18n';
import { apiFetch } from '@/lib/api';
import { speakMessage } from '@/lib/voiceAdapter';
import { usePillVisionStore } from '@/store/usePillVisionStore';
import { ScannedMedicineItem, ScanResult } from '@/types/pillvision';

interface ShowAiModalProps {
  onClose: () => void;
  onAskAboutMedicine: (medicineName: string, question: string) => void;
  onRoutineCreated: () => void;
}

const DEMO_SAMPLES = [
  {
    id: 'printed',
    label: 'Sample Prescription (Clear Printed)',
    isHandwritten: false,
    text: 'Dr. R. Sharma (MD)\nDate: 28/11/2026\nFollow-up consultation on December 10\n1. Tab. Glycomet 500mg 1-0-1 After food x 5 days\n2. Tab. Pan-40 40mg 1-0-0 Before breakfast x 5 days',
  },
  {
    id: 'handwritten',
    label: 'Sample Prescription (Unclear Handwriting)',
    isHandwritten: true,
    text: 'Dr. A. Verma\n1. Tab. Gluco??? 500mg 1-?-1 ??? food',
  },
  {
    id: 'strip',
    label: 'Sample Medicine Strip (Dolo-650)',
    isHandwritten: false,
    text: 'DOLO-650 TABLETS IP\nComposition: Paracetamol IP 650 mg\nTake as directed by physician.',
  },
];

export const ShowAiModal: React.FC<ShowAiModalProps> = ({
  onClose,
  onAskAboutMedicine,
  onRoutineCreated,
}) => {
  const { language, speechSpeed, voiceResponsesEnabled, activeProfileId, token } = usePillVisionStore();

  const [step, setStep] = useState<'capture' | 'review' | 'routine_offer'>('capture');
  const [cameraOn, setCameraOn] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [rotation, setRotation] = useState(0);
  const [isHandwritten, setIsHandwritten] = useState(false);
  const [busyMsg, setBusyMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<ScanResult | null>(null);
  const [editableItems, setEditableItems] = useState<ScannedMedicineItem[]>([]);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const stopCamera = () => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOn(false);
  };

  const startCamera = async () => {
    setErrorMsg(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraOn(true);
    } catch {
      setErrorMsg('Camera unavailable or permission denied. You can upload an image or PDF below.');
    }
  };

  const capturePhoto = () => {
    if (!videoRef.current) return;
    const canvas = document.createElement('canvas');
    canvas.width = videoRef.current.videoWidth || 1280;
    canvas.height = videoRef.current.videoHeight || 720;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) return;
      const f = new File([blob], 'captured-prescription.jpg', { type: 'image/jpeg' });
      setSelectedFile(f);
      setPreviewUrl(canvas.toDataURL('image/jpeg'));
      stopCamera();
    }, 'image/jpeg');
  };

  const handleFilePick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setSelectedFile(f);
    setErrorMsg(null);
    setPreviewUrl(f.type.startsWith('image/') ? URL.createObjectURL(f) : null);
  };

  const analyzeImage = async () => {
    if (!selectedFile) return;
    setBusyMsg('Examining image & reading text...');
    setErrorMsg(null);
    try {
      let browserOcrText = '';
      if (selectedFile.type.startsWith('image/')) {
        try {
          const { createWorker } = await import('tesseract.js');
          const worker = await createWorker('eng');
          const { data } = await worker.recognize(selectedFile);
          browserOcrText = data.text || '';
          await worker.terminate();
        } catch {
          // fallback to backend OCR
        }
      }
      const fd = new FormData();
      fd.append('profile_id', activeProfileId);
      fd.append('is_handwritten', String(isHandwritten));
      fd.append('is_simulated_demo', 'false');
      fd.append('rotation_degrees', String(rotation));
      fd.append('browser_ocr_text', browserOcrText);
      fd.append('file', selectedFile);

      const res = await apiFetch<ScanResult>('/prescriptions/scan', { method: 'POST', body: fd }, token);
      setScanResult(res);
      setEditableItems(res.items);
      setStep('review');
    } catch (err: any) {
      setErrorMsg(err.message || 'Could not analyze this image. Please try a clearer photo.');
    } finally {
      setBusyMsg(null);
    }
  };

  const analyzeSample = async (sample: (typeof DEMO_SAMPLES)[0]) => {
    setBusyMsg('Reading simulated sample...');
    setErrorMsg(null);
    try {
      const fd = new FormData();
      fd.append('profile_id', activeProfileId);
      fd.append('is_handwritten', String(sample.isHandwritten));
      fd.append('is_simulated_demo', 'true');
      fd.append('sample_text', sample.text);

      const res = await apiFetch<ScanResult>('/prescriptions/scan', { method: 'POST', body: fd }, token);
      setScanResult(res);
      setEditableItems(res.items);
      setStep('review');
    } catch (err: any) {
      setErrorMsg(err.message || 'Sample analysis failed.');
    } finally {
      setBusyMsg(null);
    }
  };

  const updateItemField = (idx: number, key: keyof ScannedMedicineItem, value: any) => {
    setEditableItems((prev) =>
      prev.map((it, i) => {
        if (i !== idx) return it;
        const f = it[key] as any;
        return { ...it, [key]: { ...f, value, verification_status: 'verified', confidence: 1.0 } };
      })
    );
  };

  const handleConfirmExtraction = async () => {
    if (!scanResult) return;
    setBusyMsg('Confirming your prescription...');
    try {
      await apiFetch(
        `/prescriptions/${scanResult.prescription_id}/confirm`,
        {
          method: 'POST',
          body: JSON.stringify({
            items: editableItems,
            doctor_name: scanResult.doctor_name,
            prescription_date: scanResult.prescription_date,
            follow_up_date: scanResult.follow_up_date,
          }),
        },
        token
      );
      setStep('routine_offer');
      if (voiceResponsesEnabled) {
        speakMessage(tr(I18N.home.routineOfferPrompt, language), language, speechSpeed);
      }
    } catch (err: any) {
      setErrorMsg(err.message || 'Could not confirm prescription.');
    } finally {
      setBusyMsg(null);
    }
  };

  const handleCreateRoutine = async () => {
    if (!scanResult) return;
    setBusyMsg('Organizing your daily routine...');
    setErrorMsg(null);
    try {
      for (const item of editableItems) {
        const medName = String(item.medicine_name.value || '').trim();
        const times = Array.isArray(item.timing.value) && item.timing.value.length > 0 ? (item.timing.value as string[]) : [];
        const dur = Number(item.duration_days.value || 0);
        if (!medName || times.length === 0 || dur <= 0) {
          setErrorMsg(
            `Timing or duration for "${medName || 'a medicine'}" is unclear. Please enter confirmed values or verify with your doctor before adding to routine.`
          );
          setStep('review');
          setBusyMsg(null);
          return;
        }
        await apiFetch(
          '/schedules/',
          {
            method: 'POST',
            body: JSON.stringify({
              profile_id: activeProfileId,
              prescription_id: scanResult.prescription_id,
              medicine_name: medName,
              strength: String(item.strength.value || ''),
              dosage_instruction: String(item.dosage_instruction.value || 'As prescribed'),
              frequency_code: String(item.frequency.value || '1-0-0'),
              doses_per_day: Number(item.doses_per_day?.value || times.length),
              times,
              time_slots: item.time_slots || [],
              meal_relation: String(item.meal_relation.value || 'after_food'),
              duration_days: dur,
              initial_quantity: item.quantity_prescribed?.value ? Number(item.quantity_prescribed.value) : null,
              follow_up_date: scanResult.follow_up_date || null,
              confirmed_by_user: true,
              is_simulated_demo: scanResult.is_simulated_demo,
            }),
          },
          token
        );
      }
      onRoutineCreated();
      onClose();
    } catch (err: any) {
      setErrorMsg(err.message || 'Could not create routine.');
    } finally {
      setBusyMsg(null);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/65 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
      <div className="royal-card w-full max-w-2xl p-6 space-y-5 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-extrabold text-slate-900">
            {step === 'capture' && 'Show AI a Prescription or Medicine'}
            {step === 'review' && 'Please Confirm What AI Read'}
            {step === 'routine_offer' && 'Create Daily Medicine Routine?'}
          </h2>
          <button
            type="button"
            onClick={() => {
              stopCamera();
              onClose();
            }}
            className="p-2 rounded-xl bg-stone-100 hover:bg-stone-200 cursor-pointer"
            aria-label="Close"
          >
            <X size={20} />
          </button>
        </div>

        {errorMsg && (
          <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-300 text-rose-950 text-sm font-semibold">
            {errorMsg}
          </div>
        )}

        {step === 'capture' && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-3">
              {!cameraOn ? (
                <button
                  type="button"
                  onClick={startCamera}
                  className="flex-1 min-w-[160px] py-4 px-5 rounded-2xl royal-gradient gold-ring text-white font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Camera size={22} /> Open Camera
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={capturePhoto}
                    className="flex-1 py-4 px-5 rounded-2xl bg-emerald-800 text-white font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
                  >
                    <Camera size={22} /> Capture Photo
                  </button>
                  <button
                    type="button"
                    onClick={stopCamera}
                    className="py-4 px-4 rounded-2xl bg-rose-100 text-rose-900 font-bold cursor-pointer"
                  >
                    Close
                  </button>
                </>
              )}

              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                className="flex-1 min-w-[160px] py-4 px-5 rounded-2xl bg-white border-2 border-stone-300 font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                <Upload size={22} /> Upload Image / PDF
              </button>
              <input ref={fileRef} type="file" accept=".jpg,.jpeg,.png,.pdf" className="hidden" onChange={handleFilePick} />
            </div>

            {cameraOn && (
              <div className="rounded-2xl overflow-hidden bg-black">
                <video ref={videoRef} playsInline muted className="w-full max-h-72 object-contain" />
              </div>
            )}

            {selectedFile && (
              <div className="p-4 rounded-2xl bg-stone-50 border border-stone-200 space-y-3">
                <div className="flex items-center justify-between flex-wrap gap-2 text-xs font-bold">
                  <span className="inline-flex items-center gap-1.5">
                    <FileText size={15} /> {selectedFile.name}
                  </span>
                  <div className="flex items-center gap-3">
                    <button
                      type="button"
                      onClick={() => setRotation((r) => (r + 90) % 360)}
                      className="px-2.5 py-1 rounded-lg bg-white border border-stone-300 inline-flex items-center gap-1 cursor-pointer"
                    >
                      <RotateCw size={13} /> Rotate ({rotation}°)
                    </button>
                    <label className="inline-flex items-center gap-1 cursor-pointer">
                      <input type="checkbox" checked={isHandwritten} onChange={(e) => setIsHandwritten(e.target.checked)} />
                      Handwritten
                    </label>
                  </div>
                </div>

                {previewUrl && (
                  <div className="flex justify-center bg-white rounded-xl p-2 border border-stone-200">
                    <img
                      src={previewUrl}
                      alt="Preview"
                      className="max-h-56 object-contain"
                      style={{ transform: `rotate(${rotation}deg)` }}
                    />
                  </div>
                )}

                <button
                  type="button"
                  disabled={Boolean(busyMsg)}
                  onClick={analyzeImage}
                  className="w-full py-3.5 rounded-xl royal-gradient gold-ring text-white font-bold cursor-pointer"
                >
                  {busyMsg || 'Understand This Image'}
                </button>
              </div>
            )}

            <div className="pt-2 border-t border-stone-200 space-y-2">
              <div className="text-xs font-bold text-slate-500 flex items-center gap-1">
                <Sparkles size={14} className="text-amber-600" /> Or try a clearly labelled Simulated Demo:
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                {DEMO_SAMPLES.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    disabled={Boolean(busyMsg)}
                    onClick={() => analyzeSample(s)}
                    className="p-3 rounded-xl bg-stone-50 border border-stone-200 text-left text-xs font-bold hover:border-emerald-700 cursor-pointer"
                  >
                    <span className="block text-[10px] text-purple-800 mb-0.5">Simulated Demo</span>
                    {s.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {step === 'review' && scanResult && (
          <div className="space-y-4">
            {scanResult.is_simulated_demo && (
              <div className="px-3 py-1.5 rounded-xl bg-purple-100 text-purple-900 text-xs font-bold inline-block">
                Simulated Demo Data — Never treated as verified clinical instructions
              </div>
            )}

            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-300 flex items-start gap-2 text-xs sm:text-sm text-amber-950">
              <AlertTriangle size={18} className="shrink-0 mt-0.5" />
              <span>
                Uncertain fields are highlighted. PillVision never guesses unclear names, strengths, or timings — please confirm or check with your doctor/pharmacist.
              </span>
            </div>

            {editableItems.length === 0 ? (
              <div className="p-4 rounded-xl bg-stone-100 text-sm text-slate-700">
                No clear medicine instructions could be read. Please take a clearer photo or check with your pharmacist.
              </div>
            ) : (
              <div className="space-y-3">
                {editableItems.map((item, idx) => {
                  const unclearName = item.medicine_name.verification_status !== 'verified';
                  const unclearTiming = item.timing.verification_status !== 'verified';
                  const unclearDur = item.duration_days.verification_status !== 'verified';
                  return (
                    <div key={item.id} className="p-4 rounded-2xl border border-stone-200 bg-stone-50 space-y-3">
                      <div className="flex items-center justify-between flex-wrap gap-2">
                        <span className="font-extrabold text-emerald-950">
                          {String(item.medicine_name.value || 'Unreadable Medicine')} {String(item.strength.value || '')}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            const name = String(item.medicine_name.value || '');
                            onAskAboutMedicine(name, `What is ${name} for?`);
                            onClose();
                          }}
                          className="px-3 py-1.5 rounded-lg bg-white border border-stone-300 text-xs font-bold inline-flex items-center gap-1 cursor-pointer"
                        >
                          <HelpCircle size={14} /> What is this medicine for?
                        </button>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-sm">
                        <div className={`p-2.5 rounded-xl border ${unclearName ? 'bg-amber-50 border-amber-400' : 'bg-white border-stone-200'}`}>
                          <label className="block text-[11px] font-bold text-slate-600">
                            Medicine Name ({item.medicine_name.verification_status})
                          </label>
                          <input
                            value={String(item.medicine_name.value || '')}
                            onChange={(e) => updateItemField(idx, 'medicine_name', e.target.value)}
                            className="w-full mt-1 px-2.5 py-1.5 rounded-lg border border-stone-300 text-sm"
                          />
                        </div>

                        <div className="p-2.5 rounded-xl border bg-white border-stone-200">
                          <label className="block text-[11px] font-bold text-slate-600">Strength</label>
                          <input
                            value={String(item.strength.value || '')}
                            onChange={(e) => updateItemField(idx, 'strength', e.target.value)}
                            className="w-full mt-1 px-2.5 py-1.5 rounded-lg border border-stone-300 text-sm"
                          />
                        </div>

                        <div className={`p-2.5 rounded-xl border ${unclearTiming ? 'bg-amber-50 border-amber-400' : 'bg-white border-stone-200'}`}>
                          <label className="block text-[11px] font-bold text-slate-600">
                            Times (HH:MM, comma separated) ({item.timing.verification_status})
                          </label>
                          <input
                            value={Array.isArray(item.timing.value) ? (item.timing.value as string[]).join(', ') : ''}
                            onChange={(e) =>
                              updateItemField(
                                idx,
                                'timing',
                                e.target.value.split(',').map((s) => s.trim()).filter(Boolean)
                              )
                            }
                            placeholder="e.g. 08:30, 20:30"
                            className="w-full mt-1 px-2.5 py-1.5 rounded-lg border border-stone-300 text-sm"
                          />
                        </div>

                        <div className={`p-2.5 rounded-xl border ${unclearDur ? 'bg-amber-50 border-amber-400' : 'bg-white border-stone-200'}`}>
                          <label className="block text-[11px] font-bold text-slate-600">
                            Duration (Days) ({item.duration_days.verification_status})
                          </label>
                          <input
                            type="number"
                            value={item.duration_days.value ? String(item.duration_days.value) : ''}
                            onChange={(e) => updateItemField(idx, 'duration_days', Number(e.target.value))}
                            placeholder="e.g. 5"
                            className="w-full mt-1 px-2.5 py-1.5 rounded-lg border border-stone-300 text-sm"
                          />
                        </div>
                      </div>

                      <div className="text-[11px] text-slate-500">
                        Source Evidence: {item.medicine_name.source_evidence}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            <button
              type="button"
              disabled={Boolean(busyMsg) || editableItems.length === 0}
              onClick={handleConfirmExtraction}
              className="w-full py-3.5 rounded-xl royal-gradient gold-ring text-white font-bold inline-flex items-center justify-center gap-2 cursor-pointer"
            >
              <CheckCircle2 size={18} />
              <span>{busyMsg || 'Confirm These Prescription Details'}</span>
            </button>
          </div>
        )}

        {step === 'routine_offer' && (
          <div className="space-y-4 text-center py-3">
            <div className="mx-auto w-14 h-14 rounded-2xl royal-gradient gold-ring flex items-center justify-center text-amber-300">
              <CalendarPlus size={28} />
            </div>
            <p className="text-lg font-bold text-slate-900">
              {tr(I18N.home.routineOfferPrompt, language)}
            </p>
            <div className="flex flex-col sm:flex-row gap-3 justify-center pt-2">
              <button
                type="button"
                disabled={Boolean(busyMsg)}
                onClick={handleCreateRoutine}
                className="px-6 py-3.5 rounded-xl royal-gradient gold-ring text-white font-bold cursor-pointer"
              >
                {busyMsg || 'Yes, Create My Daily Routine'}
              </button>
              <button
                type="button"
                onClick={onClose}
                className="px-6 py-3.5 rounded-xl bg-white border border-stone-300 font-bold text-slate-700 cursor-pointer"
              >
                Not Right Now
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
