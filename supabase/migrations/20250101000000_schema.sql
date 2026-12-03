-- SentinelTrace — Supabase/PostgreSQL reference schema.
-- STATUS: reference port of the MongoDB store the running build uses. Not
-- executed in the development pod (no Postgres available); apply with
-- `supabase db push` in a real project. Mirrors backend/lib/db.py indexes.

create extension if not exists pgcrypto;

create type app_role as enum ('admin', 'auditor', 'viewer');
create type severity as enum ('critical', 'high', 'medium', 'low');
create type audit_status as enum ('completed', 'failed');
create type compliance_status as enum ('compliant', 'non_compliant', 'unknown');

create table profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text not null default '',
  role app_role not null default 'viewer',
  created_at timestamptz not null default now()
);

create table policies (
  id uuid primary key default gen_random_uuid(),
  policy_id text not null unique check (policy_id ~ '^[A-Za-z][A-Za-z0-9._-]{2,63}$'),
  name text not null check (length(name) between 1 and 200),
  description text not null default '',
  category text not null check (category in ('pii','financial_promise','disclosure','consent','escalation','custom')),
  severity severity not null,
  enabled boolean not null default true,
  rule jsonb not null default '{}'::jsonb check (jsonb_typeof(rule) = 'object'),
  version integer not null default 1 check (version >= 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Immutable snapshots: one row per (policy, version). Audits reference these (I11).
create table policy_versions (
  id uuid primary key default gen_random_uuid(),
  policy_id text not null references policies (policy_id) on delete restrict,
  version integer not null check (version >= 1),
  snapshot jsonb not null,
  reason text not null,
  created_at timestamptz not null default now(),
  unique (policy_id, version)
);

create table calls (
  id uuid primary key default gen_random_uuid(),
  call_id text not null unique,                       -- I8: idempotency key
  transcript jsonb not null check (jsonb_typeof(transcript -> 'turns') = 'array'),
  metadata jsonb not null default '{}'::jsonb,
  agent_id text,
  product text not null default 'general',
  submitted_by uuid references profiles (id),
  submitted_at timestamptz not null default now()
);

create table audit_results (
  id uuid primary key default gen_random_uuid(),
  call_id text not null unique references calls (call_id) on delete restrict,   -- I8
  status audit_status not null,
  compliance_status compliance_status not null,
  risk_score integer not null check (risk_score between 0 and 100),
  risk_category text not null,
  violation_count integer not null check (violation_count >= 0),
  max_severity severity,
  score_breakdown jsonb,
  policy_versions jsonb not null,                     -- I11: versions at audit time
  policy_set_hash text not null,
  engine_version text not null,
  processing_ms double precision not null check (processing_ms >= 0),
  error text,
  recorded_at timestamptz not null default now(),
  -- I12: a failed audit can never be recorded as compliant
  check (status = 'completed' or (compliance_status = 'unknown' and error is not null))
);

create table violations (
  id uuid primary key default gen_random_uuid(),
  audit_id uuid not null references audit_results (id) on delete cascade,
  call_id text not null references calls (call_id) on delete cascade,
  policy_id text not null,
  policy_version integer not null,
  category text not null,
  severity severity not null,
  weight integer not null check (weight >= 0),
  reason text not null check (length(reason) > 0),    -- I4
  evidence jsonb not null check (length(evidence ->> 'text') > 0),  -- I4 (masked text only)
  recorded_at timestamptz not null default now(),
  foreign key (policy_id, policy_version) references policy_versions (policy_id, version)  -- I4
);

create table test_runs (
  id uuid primary key default gen_random_uuid(),
  suite text not null check (suite in ('invariants','adversarial','all')),
  total integer not null, passed integer not null, failed integer not null,
  duration_ms double precision not null,
  results jsonb not null,
  started_at timestamptz not null default now(),
  check (passed + failed = total)
);

create table benchmark_runs (
  id uuid primary key default gen_random_uuid(),
  params jsonb not null,
  configurations jsonb not null,
  detection jsonb not null,
  engine_version text not null,
  note text not null,
  duration_ms double precision not null,
  started_at timestamptz not null default now()
);

create index audit_results_recorded_at_idx on audit_results (recorded_at desc);
create index audit_results_compliance_idx on audit_results (compliance_status);
create index audit_results_max_severity_idx on audit_results (max_severity);
create index violations_call_idx on violations (call_id);
create index violations_category_idx on violations (category);
create index violations_severity_idx on violations (severity);
create index test_runs_started_idx on test_runs (started_at desc);
create index benchmark_runs_started_idx on benchmark_runs (started_at desc);

-- Idempotent, transactional submission (I8): one call + audit + violations
-- commit atomically; a repeated call_id returns the existing audit id.
create or replace function submit_audit(p_call jsonb, p_audit jsonb, p_violations jsonb)
returns table (audit_id uuid, duplicate boolean)
language plpgsql security invoker as $$
declare v_existing uuid; v_audit uuid;
begin
  select id into v_existing from audit_results where call_id = p_call ->> 'call_id';
  if v_existing is not null then return query select v_existing, true; return; end if;
  insert into calls (call_id, transcript, metadata, agent_id, product, submitted_by)
    values (p_call ->> 'call_id', p_call -> 'transcript', coalesce(p_call -> 'metadata', '{}'),
            p_call ->> 'agent_id', coalesce(p_call ->> 'product', 'general'), auth.uid())
    on conflict (call_id) do nothing;
  insert into audit_results (call_id, status, compliance_status, risk_score, risk_category, violation_count,
      max_severity, score_breakdown, policy_versions, policy_set_hash, engine_version, processing_ms, error)
    values (p_call ->> 'call_id', (p_audit ->> 'status')::audit_status, (p_audit ->> 'compliance_status')::compliance_status,
      (p_audit ->> 'risk_score')::int, p_audit ->> 'risk_category', (p_audit ->> 'violation_count')::int,
      (p_audit ->> 'max_severity')::severity, p_audit -> 'score_breakdown', p_audit -> 'policy_versions',
      p_audit ->> 'policy_set_hash', p_audit ->> 'engine_version', (p_audit ->> 'processing_ms')::float8, p_audit ->> 'error')
    on conflict (call_id) do nothing
    returning id into v_audit;
  if v_audit is null then
    select id into v_existing from audit_results where call_id = p_call ->> 'call_id';
    return query select v_existing, true; return;
  end if;
  insert into violations (audit_id, call_id, policy_id, policy_version, category, severity, weight, reason, evidence)
    select v_audit, p_call ->> 'call_id', v ->> 'policy_id', (v ->> 'policy_version')::int, v ->> 'category',
           (v ->> 'severity')::severity, (v ->> 'weight')::int, v ->> 'reason', v -> 'evidence'
    from jsonb_array_elements(p_violations) as v;
  return query select v_audit, false;
end $$;
