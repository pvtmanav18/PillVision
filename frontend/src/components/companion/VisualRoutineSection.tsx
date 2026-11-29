'use client';

import React from 'react';
import {
  BellRing,
  Calendar,
  CheckCircle2,
  Clock,
  Droplets,
  Moon,
  Pill,
  SkipForward,
  Sun,
  Sunrise,
  Utensils,
  Volume2,
} from 'lucide-react';
import { I18N, tr } from '@/data/i18n';
import { describeSingleDoseQuantity, DoseQuantityKind } from '@/lib/doseDisplay';
import { speakMessage } from '@/lib/voiceAdapter';
import { usePillVisionStore } from '@/store/usePillVisionStore';
import { ScheduledDose, SmartRemindersSummary } from '@/types/pillvision';

const DoseShapeBadgeIcon: React.FC<{ kind: DoseQuantityKind }> = ({ kind }) => {
  if (kind === 'liquid' || kind === 'liquid_unspecified') {
    return <Droplets size={14} className="text-sky-700 shrink-0" />;
  }
  if (kind === 'half' || kind === 'quarter') {
    return (
      <svg viewBox="0 0 20 12" className="w-4 h-3 shrink-0" aria-hidden="true">
        <rect x="1" y="1" width="18" height="10" rx="5" fill="#ffffff" stroke="#b45309" strokeWidth="1.5" />
        <path d="M6 1 H10 V11 H6 A5 5 0 0 1 6 1 Z" fill="#d97706" />
        <line x1="10" y1="1" x2="10" y2="11" stroke="#78350f" strokeWidth="1.2" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 20 12" className="w-4 h-3 shrink-0" aria-hidden="true">
      <rect x="1" y="1" width="18" height="10" rx="5" fill="#065f46" stroke="#064e3b" strokeWidth="1.4" />
      <line x1="10" y1="1" x2="10" y2="11" stroke="#d1fae5" strokeWidth="1" />
    </svg>
  );
};

interface VisualRoutineSectionProps {
  doses: ScheduledDose[];
  smartSummary?: SmartRemindersSummary;
  onRespondDose: (doseId: string, action: 'taken' | 'skipped' | 'remind_later') => void;
  onTriggerReminderModal: (dose: ScheduledDose) => void;
  onShowAiClick: () => void;
}

const SLOT_COLUMNS: {
  key: 'morning' | 'afternoon' | 'night';
  icon: React.FC<{ size?: number; className?: string }>;
}[] = [
  { key: 'morning', icon: Sunrise },
  { key: 'afternoon', icon: Sun },
  { key: 'night', icon: Moon },
];

function normalizeSlot(slot?: string): 'morning' | 'afternoon' | 'night' {
  if (slot === 'afternoon') return 'afternoon';
  if (slot === 'evening' || slot === 'night') return 'night';
  return 'morning';
}

export const VisualRoutineSection: React.FC<VisualRoutineSectionProps> = ({
  doses,
  smartSummary,
  onRespondDose,
  onTriggerReminderModal,
  onShowAiClick,
}) => {
  const { language, speechSpeed } = usePillVisionStore();

  const nextUnconfirmed = doses.find((d) => d.status === 'Unconfirmed');

  return (
    <div className="space-y-5">
      {/* 2. Medicine Routine — Three Specific Rows (Morning / Afternoon / Night) */}
      <section className="royal-card p-4 sm:p-5 space-y-4" aria-label="Medicine Routine">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <h2 className="text-xl sm:text-2xl font-extrabold text-slate-900 flex items-center gap-2">
            <Calendar size={22} className="text-emerald-800" />
            <span>{tr(I18N.home.routineTitle, language)}</span>
          </h2>

          {smartSummary && (
            <span className="text-xs sm:text-sm font-bold px-3.5 py-1 rounded-full bg-emerald-50 text-emerald-900 border border-emerald-200">
              {smartSummary.weekly_tablets_taken} taken this week
            </span>
          )}
        </div>

        {/* Three Specific Stacked Rows: Morning, Afternoon, Night */}
        <div className="flex flex-col gap-3">
          {SLOT_COLUMNS.map(({ key, icon: SlotIcon }) => {
            const slotDoses = doses.filter((d) => normalizeSlot(d.time_slot) === key);

            return (
              <div
                key={key}
                className="p-3.5 sm:p-4 rounded-2xl bg-stone-50 border border-stone-200 flex flex-col gap-3"
              >
                <div className="flex items-center justify-between gap-2 border-b border-stone-200 pb-2">
                  <div className="flex items-center gap-2 font-extrabold text-emerald-950 text-base sm:text-lg">
                    <SlotIcon size={20} className="text-amber-600 shrink-0" />
                    <span>{tr(I18N.timeSlots[key], language)}</span>
                  </div>
                  <span className="text-xs sm:text-sm font-bold text-slate-500 shrink-0">
                    {slotDoses.length} {slotDoses.length === 1 ? 'medicine' : 'medicines'}
                  </span>
                </div>

                {slotDoses.length === 0 ? (
                  <div className="py-2 text-sm text-slate-400 font-semibold">—</div>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {slotDoses.map((d) => {
                      const doseCue = describeSingleDoseQuantity(d, language);
                      const doseBadgeClass =
                        doseCue.kind === 'half' || doseCue.kind === 'quarter'
                          ? 'bg-amber-100 text-amber-950 border-amber-300'
                          : doseCue.isLiquid
                          ? 'bg-sky-50 text-sky-950 border-sky-200'
                          : 'bg-emerald-50 text-emerald-950 border-emerald-200';

                      return (
                        <div key={d.id} className="p-3 sm:p-3.5 rounded-xl bg-white border border-stone-200 space-y-2 min-w-0">
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <div className="font-extrabold text-base text-slate-900 flex items-center gap-1.5">
                                {doseCue.isLiquid ? (
                                  <Droplets size={16} className="text-sky-700 shrink-0" />
                                ) : (
                                  <Pill size={16} className="text-emerald-800 shrink-0" />
                                )}
                                <span className="truncate">{d.medicine_name}</span>
                              </div>

                              {/* Whole pill / Half pill / Syrup ml per-dose instruction */}
                              <div
                                className={`mt-1.5 px-2.5 py-1 rounded-lg border text-xs sm:text-sm font-extrabold inline-flex items-center gap-1.5 max-w-full ${doseBadgeClass}`}
                              >
                                <DoseShapeBadgeIcon kind={doseCue.kind} />
                                <span className="truncate">{doseCue.label}</span>
                              </div>

                              <div className="text-xs sm:text-sm text-slate-600 mt-1.5 flex items-center gap-2.5 flex-wrap">
                                {d.strength && <span className="font-semibold">{d.strength}</span>}
                                <span className="inline-flex items-center gap-1">
                                  <Clock size={13} /> {d.scheduled_time}
                                </span>
                                <span className="inline-flex items-center gap-1">
                                  <Utensils size={13} className="shrink-0" />
                                  <span>
                                    {tr(
                                      I18N.mealLabels[d.meal_relation] || I18N.mealLabels.anytime,
                                      language
                                    )}
                                  </span>
                                </span>
                              </div>
                            </div>

                            <span
                              className={`self-start px-2.5 py-0.5 rounded-full text-xs font-bold shrink-0 ${
                                d.status === 'Confirmed'
                                  ? 'bg-emerald-100 text-emerald-900'
                                  : d.status === 'Skipped' || d.status === 'Missed'
                                  ? 'bg-rose-100 text-rose-900'
                                  : 'bg-amber-100 text-amber-900'
                              }`}
                            >
                              {tr(I18N.reminder.statuses[d.status], language)}
                            </span>
                          </div>

                          {d.status === 'Unconfirmed' && (
                            <div className="flex flex-wrap gap-1.5 pt-0.5">
                              <button
                                type="button"
                                onClick={() => onRespondDose(d.id, 'taken')}
                                className="px-3 py-1.5 rounded-lg bg-emerald-800 text-white text-xs sm:text-sm font-bold inline-flex items-center gap-1 cursor-pointer"
                              >
                                <CheckCircle2 size={14} /> {tr(I18N.reminder.taken, language)}
                              </button>
                              <button
                                type="button"
                                onClick={() => onRespondDose(d.id, 'skipped')}
                                className="px-3 py-1.5 rounded-lg bg-rose-100 text-rose-900 text-xs sm:text-sm font-bold inline-flex items-center gap-1 cursor-pointer"
                              >
                                <SkipForward size={14} /> {tr(I18N.reminder.skipped, language)}
                              </button>
                              <button
                                type="button"
                                onClick={() => onRespondDose(d.id, 'remind_later')}
                                className="px-3 py-1.5 rounded-lg bg-amber-100 text-amber-950 text-xs sm:text-sm font-bold inline-flex items-center gap-1 cursor-pointer"
                              >
                                <Clock size={14} /> {tr(I18N.reminder.later, language)}
                              </button>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {doses.length === 0 && (
          <div className="p-3.5 rounded-xl bg-stone-50 border border-stone-200 flex items-center justify-between gap-3 flex-wrap">
            <p className="text-sm sm:text-base text-slate-600">
              No confirmed medicine routine yet. Show AI a prescription to organize your daily routine.
            </p>
            <button
              type="button"
              onClick={onShowAiClick}
              className="px-4 py-2 rounded-xl royal-gradient text-white text-xs sm:text-sm font-bold cursor-pointer"
            >
              Show AI a Prescription
            </button>
          </div>
        )}
      </section>

      {/* 3. Compact Reminders */}
      {(nextUnconfirmed ||
        (smartSummary &&
          (smartSummary.completion_reminders.length > 0 ||
            smartSummary.refill_reminders.length > 0 ||
            smartSummary.followup_reminders.length > 0))) && (
        <section className="royal-card p-4 sm:p-5 space-y-3" aria-label="Compact Reminders">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <h2 className="text-lg sm:text-xl font-extrabold text-slate-900 flex items-center gap-2">
              <BellRing size={20} className="text-amber-600" />
              <span>{tr(I18N.home.remindersTitle, language)}</span>
            </h2>
            {nextUnconfirmed && (
              <button
                type="button"
                onClick={() => onTriggerReminderModal(nextUnconfirmed)}
                className="px-3.5 py-1.5 rounded-xl royal-gradient text-white text-xs sm:text-sm font-bold inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Volume2 size={14} /> Spoken Reminder
              </button>
            )}
          </div>

          {nextUnconfirmed && (
            <div className="p-3.5 rounded-xl bg-amber-50/80 border border-amber-300 flex items-center justify-between gap-2 flex-wrap">
              <div className="text-sm sm:text-base font-bold text-amber-950">
                Next ({nextUnconfirmed.scheduled_time}): {nextUnconfirmed.medicine_name}{' '}
                {nextUnconfirmed.strength} —{' '}
                <span className="underline decoration-amber-600">
                  {describeSingleDoseQuantity(nextUnconfirmed, language).label}
                </span>
              </div>
              <button
                type="button"
                onClick={() =>
                  speakMessage(
                    `${tr(I18N.reminder.morningPrompt, language)} ${nextUnconfirmed.medicine_name}. ${describeSingleDoseQuantity(nextUnconfirmed, language).label}`,
                    language,
                    speechSpeed
                  )
                }
                className="px-3 py-1.5 rounded-lg bg-white border border-amber-300 text-xs sm:text-sm font-bold inline-flex items-center gap-1 cursor-pointer"
              >
                <Volume2 size={14} /> Speak
              </button>
            </div>
          )}

          {smartSummary?.completion_reminders.map((r, i) => (
            <div key={`comp-${i}`} className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-sm sm:text-base text-emerald-950 font-medium">
              {r.message}
            </div>
          ))}
          {smartSummary?.refill_reminders.map((r, i) => (
            <div key={`ref-${i}`} className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-sm sm:text-base text-amber-950 font-medium">
              {r.message}
            </div>
          ))}
          {smartSummary?.followup_reminders.map((r, i) => (
            <div key={`fol-${i}`} className="p-3 rounded-xl bg-stone-100 border border-stone-300 text-sm sm:text-base text-slate-900 font-medium">
              {r.message}
            </div>
          ))}
        </section>
      )}
    </div>
  );
};
