CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  full_name TEXT NOT NULL,
  email_verified INTEGER DEFAULT 0,
  onboarding_done INTEGER DEFAULT 0,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS user_profiles (
  id TEXT PRIMARY KEY,
  user_id TEXT UNIQUE,
  anxiety_level INTEGER,
  current_role TEXT,
  years_experience TEXT,
  current_industry TEXT,
  target_industry TEXT,
  work_arrangement TEXT,
  interview_difficulty TEXT,
  linkedin_url TEXT,
  portfolio_url TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS auth_sessions (
  token TEXT PRIMARY KEY,
  user_id TEXT,
  expires_at TEXT
);
CREATE TABLE IF NOT EXISTS applications (
  id TEXT PRIMARY KEY,
  user_id TEXT,
  company_name TEXT,
  job_title TEXT,
  jd_text TEXT,
  resume_text TEXT,
  jd_file_url TEXT,
  resume_file_url TEXT,
  interview_stage TEXT,
  real_interview_date TEXT,
  alignment_score INTEGER,
  readiness_score INTEGER DEFAULT 0,
  status TEXT DEFAULT 'active',
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS parsed_resumes (
  id TEXT PRIMARY KEY,
  application_id TEXT UNIQUE,
  career_timeline TEXT,
  top_skills TEXT,
  experience_gaps TEXT,
  achievements TEXT,
  education TEXT,
  career_transitions TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS parsed_jds (
  id TEXT PRIMARY KEY,
  application_id TEXT UNIQUE,
  required_skills TEXT,
  preferred_skills TEXT,
  responsibilities TEXT,
  seniority_level TEXT,
  values_language TEXT,
  red_flag_areas TEXT,
  interview_format_prediction TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS alignment_analyses (
  id TEXT PRIMARY KEY,
  application_id TEXT UNIQUE,
  score INTEGER,
  skill_gaps TEXT,
  strengths TEXT,
  missing_keywords TEXT,
  probe_areas TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS questions (
  id TEXT PRIMARY KEY,
  application_id TEXT,
  question_text TEXT,
  question_type TEXT,
  why_asked TEXT,
  framework TEXT,
  model_answer TEXT,
  what_not_to_say TEXT,
  time_guidance_sec INTEGER,
  likely_followup TEXT,
  difficulty INTEGER,
  sort_order INTEGER,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS user_answers (
  id TEXT PRIMARY KEY,
  question_id TEXT,
  user_id TEXT,
  answer_text TEXT,
  audio_url TEXT,
  confidence_rating INTEGER,
  status TEXT,
  practice_count INTEGER DEFAULT 0,
  is_favorite INTEGER DEFAULT 0,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS answer_feedbacks (
  id TEXT PRIMARY KEY,
  user_answer_id TEXT,
  strengths TEXT,
  issues TEXT,
  missing_elements TEXT,
  score_structure INTEGER,
  score_specificity INTEGER,
  score_confidence INTEGER,
  score_overall INTEGER,
  verdict TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS interview_sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT,
  application_id TEXT,
  stage TEXT,
  intensity TEXT,
  target_duration_min INTEGER,
  actual_duration_ms INTEGER,
  status TEXT,
  characters TEXT,
  unexpected_events TEXT,
  started_at TEXT,
  ended_at TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS session_exchanges (
  id TEXT PRIMARY KEY,
  session_id TEXT,
  sequence_number INTEGER,
  speaker TEXT,
  character_id TEXT,
  message_text TEXT,
  audio_url TEXT,
  timestamp_ms INTEGER,
  duration_ms INTEGER,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS session_analyses (
  id TEXT PRIMARY KEY,
  session_id TEXT UNIQUE,
  moment_map TEXT,
  score_answer_quality INTEGER,
  score_delivery INTEGER,
  score_pressure INTEGER,
  score_company_fit INTEGER,
  score_listening INTEGER,
  hiring_probability INTEGER,
  would_advance INTEGER,
  yes_reasons TEXT,
  no_reasons TEXT,
  role_comparison TEXT,
  next_targets TEXT,
  coach_audio_url TEXT,
  coach_script TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS observe_sessions (
  id TEXT PRIMARY KEY,
  source_session_id TEXT,
  run_type TEXT,
  exchanges TEXT,
  annotations TEXT,
  audio_urls TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS subscriptions (
  id TEXT PRIMARY KEY,
  user_id TEXT UNIQUE,
  plan TEXT,
  status TEXT,
  billing_cycle TEXT,
  current_period_start TEXT,
  current_period_end TEXT,
  payment_processor TEXT,
  processor_customer_id TEXT,
  processor_sub_id TEXT,
  sessions_used_this_month INTEGER DEFAULT 0,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS countdown_plans (
  id TEXT PRIMARY KEY,
  application_id TEXT,
  interview_date TEXT,
  plan_data TEXT,
  created_at TEXT
);
