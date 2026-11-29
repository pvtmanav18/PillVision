'use client';

import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FileText, History, Lock, ShieldCheck, Trash2, UserCheck, Users, X } from 'lucide-react';
import { SUPPORTED_LANGUAGES } from '@/data/i18n';
import { apiFetch } from '@/lib/api';
import { usePillVisionStore } from '@/store/usePillVisionStore';
import { FamilyProfile, MemoryItem, SpeechSpeed } from '@/types/pillvision';

interface SettingsAndProfileModalProps {
  onClose: () => void;
  initialTab?: 'preferences' | 'family' | 'history' | 'memory' | 'account';
}

export const SettingsAndProfileModal: React.FC<SettingsAndProfileModalProps> = ({
  onClose,
  initialTab = 'preferences',
}) => {
  const {
    language,
    speechSpeed,
    explanationStyle,
    elderlySimpleMode,
    highContrastMode,
    voiceResponsesEnabled,
    userEmail,
    userName,
    token,
    activeProfileId,
    setLanguage,
    setSpeechSpeed,
    setExplanationStyle,
    setElderlySimpleMode,
    setHighContrastMode,
    setVoiceResponsesEnabled,
    setAuth,
    setActiveProfileId,
  } = usePillVisionStore();

  const qc = useQueryClient();
  const [tab, setTab] = useState<'preferences' | 'family' | 'history' | 'memory' | 'account'>(initialTab);
  const [emailInput, setEmailInput] = useState(userEmail);
  const [pwdInput, setPwdInput] = useState('PillVisionDemo!2026');
  const [authMsg, setAuthMsg] = useState<string | null>(null);
  const [cgName, setCgName] = useState('');
  const [cgConsent, setCgConsent] = useState(false);

  const { data: profiles = [] } = useQuery<FamilyProfile[]>({
    queryKey: ['profiles'],
    queryFn: () => apiFetch('/profiles/', {}, token),
  });

  const { data: memories = [] } = useQuery<MemoryItem[]>({
    queryKey: ['memories'],
    queryFn: () => apiFetch('/memory/summaries', {}, token),
  });

  const { data: prescriptions = [] } = useQuery<any[]>({
    queryKey: ['prescriptions-modal', activeProfileId],
    queryFn: () => apiFetch(`/prescriptions/?profile_id=${activeProfileId}`, {}, token),
  });

  const { data: conversations = [] } = useQuery<any[]>({
    queryKey: ['conversations-modal'],
    queryFn: () => apiFetch('/companion/conversations', {}, token),
  });

  const { data: providers } = useQuery<any>({
    queryKey: ['provider-status'],
    queryFn: () => apiFetch('/companion/providers', {}, token),
  });

  const syncPrefs = async (patch: Record<string, unknown>) => {
    try {
      await apiFetch('/memory/preferences', { method: 'PATCH', body: JSON.stringify(patch) }, token);
    } catch {
      // ignore if offline
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthMsg(null);
    try {
      const res = await apiFetch<any>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email: emailInput, password: pwdInput }),
      });
      setAuth(res.access_token, res.email, res.full_name);
      setAuthMsg(`Signed in as ${res.full_name}`);
    } catch (err: any) {
      setAuthMsg(err.message);
    }
  };

  const handleInviteCaregiver = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthMsg(null);
    try {
      await apiFetch(
        '/profiles/invite-caregiver',
        {
          method: 'POST',
          body: JSON.stringify({
            profile_id: activeProfileId,
            caregiver_name: cgName,
            consent_granted: cgConsent,
          }),
        },
        token
      );
      setCgName('');
      setCgConsent(false);
      qc.invalidateQueries({ queryKey: ['profiles'] });
      setAuthMsg('Caregiver authorized with explicit consent.');
    } catch (err: any) {
      setAuthMsg(err.message);
    }
  };

  const handleDeleteMemory = async (id: string) => {
    await apiFetch(`/memory/summaries/${id}`, { method: 'DELETE' }, token);
    qc.invalidateQueries({ queryKey: ['memories'] });
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/65 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
      <div className="royal-card w-full max-w-xl p-6 space-y-5 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-extrabold text-slate-900">Preferences, Family & Privacy</h2>
          <button type="button" onClick={onClose} className="p-2 rounded-xl bg-stone-100 cursor-pointer" aria-label="Close">
            <X size={20} />
          </button>
        </div>

        <div className="flex gap-2 flex-wrap border-b border-stone-200 pb-3">
          {(
            [
              ['preferences', 'Voice & Language'],
              ['family', 'Family Consent'],
              ['history', 'History & Chats'],
              ['memory', 'Saved Memory'],
              ['account', 'Account'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`px-3.5 py-2 rounded-xl text-xs font-bold cursor-pointer ${
                tab === id ? 'royal-gradient text-white' : 'bg-stone-100 text-slate-700'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {tab === 'preferences' && (
          <div className="space-y-4">
            <div>
              <div className="text-xs font-bold uppercase text-slate-500 mb-2">Language</div>
              <div className="flex flex-wrap gap-2">
                {SUPPORTED_LANGUAGES.map((l) => (
                  <button
                    key={l.id}
                    type="button"
                    onClick={() => {
                      setLanguage(l.id);
                      syncPrefs({ preferred_language: l.id });
                    }}
                    className={`px-3.5 py-2 rounded-xl text-sm font-bold border cursor-pointer ${
                      language === l.id ? 'royal-gradient text-white border-amber-500' : 'bg-white border-stone-300'
                    }`}
                  >
                    {l.native}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="text-xs font-bold uppercase text-slate-500 mb-2">Speaking Speed</div>
              <div className="flex gap-2">
                {(['slow', 'normal', 'fast'] as SpeechSpeed[]).map((sp) => (
                  <button
                    key={sp}
                    type="button"
                    onClick={() => {
                      setSpeechSpeed(sp);
                      syncPrefs({ speaking_speed: sp });
                    }}
                    className={`px-3.5 py-2 rounded-xl text-sm font-bold border capitalize cursor-pointer ${
                      speechSpeed === sp ? 'royal-gradient text-white border-amber-500' : 'bg-white border-stone-300'
                    }`}
                  >
                    {sp}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="text-xs font-bold uppercase text-slate-500 mb-2">Explanation Length</div>
              <div className="flex gap-2">
                {(['concise', 'detailed'] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => {
                      setExplanationStyle(st);
                      syncPrefs({ explanation_style: st });
                    }}
                    className={`px-3.5 py-2 rounded-xl text-sm font-bold border capitalize cursor-pointer ${
                      explanationStyle === st ? 'royal-gradient text-white border-amber-500' : 'bg-white border-stone-300'
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              {[
                ['Elderly-Friendly Large Controls', elderlySimpleMode, (v: boolean) => { setElderlySimpleMode(v); syncPrefs({ elderly_simple_mode: v }); }],
                ['High Contrast Mode', highContrastMode, (v: boolean) => { setHighContrastMode(v); syncPrefs({ high_contrast_mode: v }); }],
                ['Spoken Voice Responses', voiceResponsesEnabled, (v: boolean) => { setVoiceResponsesEnabled(v); syncPrefs({ voice_responses_enabled: v }); }],
              ].map(([label, val, setter]: any) => (
                <label key={label} className="flex items-center justify-between p-3 rounded-xl bg-stone-50 border border-stone-200 cursor-pointer">
                  <span className="text-sm font-bold">{label}</span>
                  <input type="checkbox" checked={val} onChange={(e) => setter(e.target.checked)} className="w-5 h-5 accent-emerald-800" />
                </label>
              ))}
            </div>

            {providers && (
              <div className="p-3.5 rounded-xl bg-stone-50 border border-stone-200 text-xs text-slate-600 space-y-1">
                <div className="font-bold text-slate-800 flex items-center gap-1">
                  <Lock size={13} /> Server AI & Voice Provider Status
                </div>
                <div>LLM: {providers.llm?.active_mode} | OCR: PaddleOCR={String(providers.ocr?.paddleocr_installed)}, GeminiVision={String(providers.ocr?.gemini_vision_configured)}</div>
                <div>Indic Voice: Sarvam={String(providers.voice?.providers?.sarvam_ai?.configured)}, BHASHINI={String(providers.voice?.providers?.bhashini?.configured)}</div>
              </div>
            )}
          </div>
        )}

        {tab === 'family' && (
          <div className="space-y-4">
            <div className="space-y-2">
              <div className="text-xs font-bold uppercase text-slate-500">Switch Profile</div>
              <div className="flex flex-wrap gap-2">
                {profiles.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setActiveProfileId(p.id)}
                    className={`px-3.5 py-2 rounded-xl text-sm font-bold border cursor-pointer inline-flex items-center gap-1.5 ${
                      p.id === activeProfileId ? 'royal-gradient text-white border-amber-500' : 'bg-white border-stone-300'
                    }`}
                  >
                    <Users size={15} /> {p.name}
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handleInviteCaregiver} className="p-4 rounded-xl bg-stone-50 border border-stone-200 space-y-3">
              <div className="font-bold text-sm flex items-center gap-1.5">
                <ShieldCheck size={16} className="text-emerald-800" /> Authorize Caregiver (With Consent)
              </div>
              <input
                required
                value={cgName}
                onChange={(e) => setCgName(e.target.value)}
                placeholder="Caregiver Name (e.g. Priya)"
                className="w-full px-3 py-2 rounded-xl border border-stone-300 bg-white text-sm"
              />
              <label className="flex items-start gap-2 text-xs font-semibold cursor-pointer">
                <input type="checkbox" checked={cgConsent} onChange={(e) => setCgConsent(e.target.checked)} className="mt-0.5" />
                <span>I consent to sharing my routine and missed-dose alerts with this caregiver.</span>
              </label>
              <button type="submit" className="px-4 py-2 rounded-xl royal-gradient text-white text-xs font-bold cursor-pointer">
                Save Caregiver Consent
              </button>
            </form>
          </div>
        )}

        {tab === 'history' && (
          <div className="space-y-4">
            <div className="space-y-2">
              <div className="text-xs font-bold uppercase text-slate-500 flex items-center gap-1.5">
                <FileText size={14} /> Prescription History ({prescriptions.length})
              </div>
              {prescriptions.length === 0 ? (
                <p className="text-xs text-slate-500">No prescriptions scanned yet.</p>
              ) : (
                prescriptions.slice(0, 5).map((rx) => (
                  <div key={rx.id} className="p-3 rounded-xl bg-stone-50 border border-stone-200 text-xs flex justify-between gap-2">
                    <span className="font-bold">{rx.doctor_name || 'Prescription'} ({rx.items?.length || 0} meds)</span>
                    <span className="text-emerald-800 font-bold">{rx.verification_status}</span>
                  </div>
                ))
              )}
            </div>

            <div className="space-y-2">
              <div className="text-xs font-bold uppercase text-slate-500 flex items-center gap-1.5">
                <History size={14} /> AI Chat History ({conversations.length})
              </div>
              {conversations.length === 0 ? (
                <p className="text-xs text-slate-500">No AI chats saved yet.</p>
              ) : (
                conversations.slice(0, 5).map((c) => (
                  <div key={c.id} className="p-3 rounded-xl bg-stone-50 border border-stone-200 text-xs space-y-1">
                    <div className="font-bold text-slate-900">{c.title}</div>
                    <div className="text-slate-600">{c.messages?.length || 0} message(s) • {c.language.toUpperCase()}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}

        {tab === 'memory' && (
          <div className="space-y-3">
            <p className="text-xs text-slate-600">
              Review or delete what PillVision remembers about your speaking & explanation preferences.
            </p>
            {memories.length === 0 ? (
              <p className="text-sm text-slate-500">No saved preference memories yet.</p>
            ) : (
              memories.map((m) => (
                <div key={m.id} className="p-3 rounded-xl bg-stone-50 border border-stone-200 flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold">{m.summary_text}</span>
                  <button
                    type="button"
                    onClick={() => handleDeleteMemory(m.id)}
                    className="p-1.5 rounded-lg bg-white border border-rose-200 text-rose-700 cursor-pointer"
                    aria-label="Delete memory"
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              ))
            )}
          </div>
        )}

        {tab === 'account' && (
          <form onSubmit={handleLogin} className="space-y-3">
            <div className="text-sm font-bold flex items-center gap-1.5">
              <UserCheck size={16} className="text-emerald-800" /> Active User: {userName} ({userEmail})
            </div>
            <input
              type="email"
              value={emailInput}
              onChange={(e) => setEmailInput(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
            />
            <input
              type="password"
              value={pwdInput}
              onChange={(e) => setPwdInput(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
            />
            <button type="submit" className="px-4 py-2.5 rounded-xl royal-gradient text-white text-sm font-bold cursor-pointer">
              Sign In / Refresh Session
            </button>
          </form>
        )}

        {authMsg && <div className="text-xs font-bold text-emerald-900">{authMsg}</div>}
      </div>
    </div>
  );
};
