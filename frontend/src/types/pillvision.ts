export type Language = 'en' | 'hi' | 'gu' | 'mr' | 'kn';

export type SpeechSpeed = 'slow' | 'normal' | 'fast';
export type ExplanationStyle = 'concise' | 'detailed';
export type DoseStatus = 'Confirmed' | 'Skipped' | 'Missed' | 'Unconfirmed';
export type TimeSlot = 'morning' | 'afternoon' | 'evening' | 'night';

export interface ExtractedField {
  value: unknown;
  source_evidence: string;
  confidence: number;
  verification_status: 'verified' | 'needs_review' | 'unreadable';
}

export interface ScannedMedicineItem {
  id: string;
  medicine_name: ExtractedField;
  brand_name: ExtractedField;
  generic_name: ExtractedField;
  strength: ExtractedField;
  composition: ExtractedField;
  dosage_instruction: ExtractedField;
  frequency: ExtractedField;
  doses_per_day?: ExtractedField;
  timing: ExtractedField;
  time_slots?: string[];
  route: ExtractedField;
  duration_days: ExtractedField;
  quantity_prescribed?: ExtractedField;
  meal_relation: ExtractedField;
  doctor_additional_instructions?: ExtractedField;
  matched_medicine_id?: string | null;
  candidate_matches: {
    id: string;
    brand_name: string;
    generic_name: string;
    strength?: string;
    score: number;
  }[];
  user_confirmed: boolean;
}

export interface ScanResult {
  prescription_id: string;
  provider_used: string;
  ocr_status?: Record<string, unknown>;
  is_handwritten: boolean;
  is_simulated_demo: boolean;
  verification_status: string;
  doctor_name?: string | null;
  prescription_date?: string | null;
  follow_up_date?: string | null;
  overall_confidence: number;
  raw_text: string;
  items: ScannedMedicineItem[];
}

export interface MedicineCardData {
  id: string;
  brand_name: string;
  generic_name: string;
  strength?: string;
  dosage_form?: string;
  common_uses: string[];
  precautions: string[];
  source: string;
}

export interface CompanionResponse {
  conversation_id: string;
  detected_language: string;
  intent: string;
  answer: string;
  concise_summary: string;
  sources: string[];
  is_emergency: boolean;
  requires_confirmation: boolean;
  confirmation_prompt?: string | null;
  suggested_action?: string | null;
  medicine_card?: MedicineCardData | null;
  routine_preview?: Record<string, unknown>[] | null;
  agent_trace: string[];
  adapted_style: ExplanationStyle;
  speaking_speed: SpeechSpeed;
  timestamp: string;
}

export interface FamilyProfile {
  id: string;
  name: string;
  relation: string;
  age?: number | null;
  preferred_language: Language;
  elderly_simple_mode: boolean;
  is_primary: boolean;
  caregivers?: {
    id: string;
    caregiver_name: string;
    role: string;
    consent_granted: boolean;
    receive_missed_alerts: boolean;
  }[];
}

export interface MedicationSchedule {
  id: string;
  profile_id: string;
  medicine_name: string;
  strength: string;
  dosage_instruction: string;
  frequency_code: string;
  doses_per_day?: number;
  times: string[];
  time_slots?: string[];
  meal_relation: string;
  duration_days: number;
  start_date: string;
  end_date: string;
  initial_quantity?: number | null;
  remaining_quantity?: number | null;
  quantity_is_estimate?: boolean;
  follow_up_date?: string | null;
  reminders_enabled: boolean;
  confirmed_by_user: boolean;
  is_active: boolean;
  is_simulated_demo: boolean;
}

export interface ScheduledDose {
  id: string;
  schedule_id: string;
  profile_id: string;
  time_slot?: string;
  medicine_name: string;
  strength: string;
  dosage_instruction?: string;
  frequency_code?: string;
  meal_relation: string;
  remaining_quantity?: number | null;
  scheduled_date: string;
  scheduled_time: string;
  status: DoseStatus;
  snoozed_until?: string | null;
}

export interface SmartRemindersSummary {
  weekly_tablets_taken: number;
  inventory: {
    schedule_id: string;
    medicine_name: string;
    strength: string;
    dosage_instruction?: string;
    unit?: 'tablets' | 'capsules' | 'bottles';
    initial_quantity: number;
    confirmed_doses_taken: number;
    estimated_remaining_quantity: number;
    estimated_days_remaining: number;
    expected_completion_date: string;
    duration_days: number;
    is_completed: boolean;
    is_estimate: boolean;
  }[];
  completion_reminders: { type: string; medicine_name: string; message: string }[];
  refill_reminders: { type: string; medicine_name: string; estimated_days_remaining: number; message: string }[];
  followup_reminders: { type: string; follow_up_date: string; message: string }[];
}

export interface MemoryItem {
  id: string;
  category: string;
  summary_text: string;
  is_user_approved: boolean;
  created_at: string;
}
