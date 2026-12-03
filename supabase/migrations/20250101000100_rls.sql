-- SentinelTrace — Row-Level Security (reference port; see schema migration header).
-- admin   : manage policies, users and audit records
-- auditor : submit calls, run audits/tests/benchmarks, inspect results
-- viewer  : read dashboard and audit information
-- The service-role key bypasses RLS and is used ONLY by server-side jobs.

create or replace function current_role_is(roles app_role[])
returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from profiles where id = auth.uid() and role = any (roles));
$$;

alter table profiles enable row level security;
alter table policies enable row level security;
alter table policy_versions enable row level security;
alter table calls enable row level security;
alter table audit_results enable row level security;
alter table violations enable row level security;
alter table test_runs enable row level security;
alter table benchmark_runs enable row level security;

-- profiles: everyone reads own row; admins manage all
create policy profiles_self_read on profiles for select using (id = auth.uid() or current_role_is(array['admin']::app_role[]));
create policy profiles_admin_write on profiles for all using (current_role_is(array['admin']::app_role[]))
  with check (current_role_is(array['admin']::app_role[]));

-- policies + versions: all roles read; only admins write
create policy policies_read on policies for select using (current_role_is(array['admin','auditor','viewer']::app_role[]));
create policy policies_admin_write on policies for all using (current_role_is(array['admin']::app_role[]))
  with check (current_role_is(array['admin']::app_role[]));
create policy policy_versions_read on policy_versions for select using (current_role_is(array['admin','auditor','viewer']::app_role[]));
create policy policy_versions_admin_insert on policy_versions for insert with check (current_role_is(array['admin']::app_role[]));
-- no update/delete policy on policy_versions: snapshots are immutable (I11)

-- calls / audits / violations: all read; auditors+admins insert; only admins delete; nobody updates audits (I11)
create policy calls_read on calls for select using (current_role_is(array['admin','auditor','viewer']::app_role[]));
create policy calls_submit on calls for insert with check (current_role_is(array['admin','auditor']::app_role[]));
create policy calls_admin_delete on calls for delete using (current_role_is(array['admin']::app_role[]));
create policy audits_read on audit_results for select using (current_role_is(array['admin','auditor','viewer']::app_role[]));
create policy audits_insert on audit_results for insert with check (current_role_is(array['admin','auditor']::app_role[]));
create policy audits_admin_delete on audit_results for delete using (current_role_is(array['admin']::app_role[]));
create policy violations_read on violations for select using (current_role_is(array['admin','auditor','viewer']::app_role[]));
create policy violations_insert on violations for insert with check (current_role_is(array['admin','auditor']::app_role[]));

-- lab runs: all read; auditors+admins create
create policy test_runs_read on test_runs for select using (current_role_is(array['admin','auditor','viewer']::app_role[]));
create policy test_runs_insert on test_runs for insert with check (current_role_is(array['admin','auditor']::app_role[]));
create policy bench_read on benchmark_runs for select using (current_role_is(array['admin','auditor','viewer']::app_role[]));
create policy bench_insert on benchmark_runs for insert with check (current_role_is(array['admin','auditor']::app_role[]));
