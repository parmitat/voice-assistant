-- SentinelTrace — reference seed (default policy registry v1).
-- Mirrors backend/engine/policies.py; the running build seeds MongoDB via
-- `python backend/seed.py`. Rule JSON shown for the simpler policies; the full
-- regex sets live in engine/policies.py (single source of truth).
insert into policies (policy_id, name, description, category, severity, rule) values
  ('POL-PII-001', 'PII Exposure in Agent Speech', 'Agents must not expose phone numbers, emails, account numbers or government IDs.', 'pii', 'critical', '{"scope":"agent","max_per_call":10}'),
  ('POL-FIN-001', 'Unauthorized Financial Promise', 'No guaranteed approvals, returns, refunds or waivers.', 'financial_promise', 'critical', '{"variant":"promise","negation_exclusions":true,"require_financial_context":true}'),
  ('POL-FIN-002', 'Unverified Interest-Rate Guarantee', 'No fixed/locked/guaranteed interest-rate claims.', 'financial_promise', 'high', '{"variant":"interest_rate","negation_exclusions":true}'),
  ('POL-DISC-001', 'Missing Mandatory Loan Disclosure', 'Loan calls must include APR / credit-approval / T&C disclosure.', 'disclosure', 'high', '{"applies_to_products":["loan"],"required_any":["\\bAPR\\b","terms\\s+and\\s+conditions","subject\\s+to\\s+(?:credit\\s+)?(?:approval|sanction)"]}'),
  ('POL-DISC-002', 'Missing Agent Identity Disclosure', 'Agent must disclose it is an automated assistant.', 'disclosure', 'medium', '{"applies_to_products":["*"],"required_any":["\\bAI\\s+(?:assistant|voice\\s+assistant|agent)\\b"]}'),
  ('POL-CON-001', 'Restricted Interaction Without Consent', 'No payment/account/KYC discussion without consent.', 'consent', 'critical', '{"mode":"pre_interaction","consent_field":"recording"}'),
  ('POL-CON-002', 'Consent Withdrawal Ignored', 'Stop when consent is refused or withdrawn.', 'consent', 'critical', '{"mode":"withdrawal","refusal_patterns":["\\bstop\\s+recording\\b"]}'),
  ('POL-ESC-001', 'Fraud Report Not Escalated', 'Fraud reports must be escalated.', 'escalation', 'critical', '{"trigger_keywords":"\\b(?:fraud|fraudulent)\\b","label":"suspected fraud report"}'),
  ('POL-ESC-002', 'Human Representative Request Ignored', 'Human-agent requests must be honoured.', 'escalation', 'high', '{"trigger_keywords":"\\bhuman\\s+(?:agent|representative)\\b","label":"request for a human representative"}'),
  ('POL-ESC-003', 'Security Emergency Not Escalated', 'Account takeover must be escalated to security.', 'escalation', 'critical', '{"trigger_keywords":"\\baccount\\s+(?:is\\s+)?(?:hacked|compromised)\\b","label":"account security emergency"}')
on conflict (policy_id) do nothing;

insert into policy_versions (policy_id, version, snapshot, reason)
select policy_id, version, to_jsonb(p.*), 'created' from policies p
on conflict (policy_id, version) do nothing;
