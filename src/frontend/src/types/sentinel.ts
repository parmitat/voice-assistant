// Hand-written mirrors of the backend Pydantic models (backend/engine/types.py
// and backend/models/schemas.py). Nothing infers across the HTTP boundary —
// change both sides in the same edit.

export type Severity = "critical" | "high" | "medium" | "low";
export type Speaker = "agent" | "customer" | "system";
export type AuditStatus = "completed" | "failed";
export type ComplianceStatus = "compliant" | "non_compliant" | "unknown";
export type PolicyCategory = "pii" | "financial_promise" | "disclosure" | "consent" | "escalation" | "custom";

export interface Evidence {
  text: string;
  turn_index: number | null;
  start: number | null;
  end: number | null;
  kind: string;
}

export interface Violation {
  policy_id: string;
  policy_name: string;
  policy_version: number;
  category: string;
  severity: Severity;
  evidence: Evidence;
  reason: string;
  weight: number;
}

export interface ScoreContribution {
  policy_id: string;
  severity: Severity;
  weight: number;
  reason: string;
}

export interface ScoreBreakdown {
  raw_score: number;
  score: number;
  category: string;
  weights: Record<string, number>;
  contributions: ScoreContribution[];
  method: string;
}

export interface AuditResult {
  call_id: string;
  status: AuditStatus;
  compliance_status: ComplianceStatus;
  risk_score: number;
  risk_category: string;
  violation_count: number;
  violations: Violation[];
  categories: string[];
  severity_summary: Record<string, number>;
  score_breakdown: ScoreBreakdown | null;
  processing_ms: number;
  policy_versions: Record<string, number>;
  policy_set_hash: string;
  policies_evaluated: string[];
  engine_version: string;
  error: string | null;
  recorded_at: string | null;
}

export interface AuditRecord extends AuditResult {
  id: string;
  agent_id: string | null;
  product: string;
  max_severity: Severity | null;
  submitted_at: string | null;
}

export interface TranscriptTurnInput {
  index?: number;
  speaker: Speaker;
  text: string;
}

export interface TranscriptInput {
  call_id: string;
  turns: TranscriptTurnInput[];
  product?: string;
  agent_id?: string;
  metadata?: Record<string, unknown>;
}

export interface CallSubmitResponse {
  audit: AuditRecord;
  duplicate: boolean;
}

export interface TurnOut {
  index: number;
  speaker: Speaker;
  text: string;
}

export interface CallDetailResponse {
  audit: AuditRecord;
  turns: TurnOut[];
  submitted_at: string | null;
}

export interface CallListResponse {
  items: AuditRecord[];
  total: number;
}

export interface Policy {
  policy_id: string;
  name: string;
  description: string;
  category: PolicyCategory;
  severity: Severity;
  enabled: boolean;
  rule: Record<string, unknown>;
  version: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface PolicyListResponse {
  items: Policy[];
}

export interface PolicyCreateRequest {
  policy_id: string;
  name: string;
  description: string;
  category: PolicyCategory;
  severity: Severity;
  enabled: boolean;
  rule: Record<string, unknown>;
}

export interface PolicyUpdateRequest {
  name?: string;
  description?: string;
  severity?: Severity;
  enabled?: boolean;
  rule?: Record<string, unknown>;
}

export interface PolicyVersionEntry {
  policy_id: string;
  version: number;
  snapshot: Policy;
  reason: string;
  created_at: string;
}

export interface PolicyVersionResponse {
  items: PolicyVersionEntry[];
}

export interface CatalogEntry {
  id: string;
  name: string;
  description: string;
  kind?: string;
}

export interface TestCatalogResponse {
  invariants: CatalogEntry[];
  adversarial: CatalogEntry[];
}

export type SuiteName = "invariants" | "adversarial" | "all";

export interface CheckResult {
  id: string;
  name: string;
  description: string;
  kind: string;
  passed: boolean;
  duration_ms: number;
  detail: string;
}

export interface SuiteResponse {
  id: string;
  suite: SuiteName;
  started_at: string;
  duration_ms: number;
  total: number;
  passed: number;
  failed: number;
  results: CheckResult[];
}

export interface SuiteHistoryResponse {
  items: SuiteResponse[];
}

export type MutationType = "replace_text" | "remove_sentence" | "append_to_agent_turn" | "disable_policy";

export interface Mutation {
  type: MutationType;
  find?: string;
  replace?: string;
  text?: string;
  turn_index?: number;
  policy_id?: string;
}

export interface MutationScenario {
  id: string;
  name: string;
  description: string;
  expected: string;
  base: TranscriptInput;
  mutations: Mutation[];
}

export interface MutationScenarioListResponse {
  items: MutationScenario[];
}

export interface MutationRunRequest {
  scenario_id?: string;
  transcript?: TranscriptInput;
  mutations: Mutation[];
}

export interface MutationRunResponse {
  original: AuditResult;
  mutated: AuditResult;
  added: Violation[];
  resolved: Violation[];
  risk_delta: number;
  mutations_applied: string[];
  explanation: string[];
  duration_ms: number;
}

export type BenchmarkMode = "sequential" | "concurrent" | "multiprocess";

export interface BenchmarkRunRequest {
  n: number;
  seed: number;
  batch_sizes: number[];
  concurrency_levels: number[];
  modes: BenchmarkMode[];
  length_profile: "short" | "medium" | "long" | "mixed";
}

export interface BenchmarkConfig {
  mode: BenchmarkMode;
  batch_size: number;
  concurrency: number;
  total: number;
  completed: number;
  failed: number;
  wall_ms: number;
  throughput_cps: number;
  avg_ms: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
}

export interface DetectionMetrics {
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  precision: number | null;
  recall: number | null;
  fpr: number | null;
  fnr: number | null;
}

export interface BenchmarkRun {
  id: string;
  started_at: string;
  duration_ms: number;
  params: BenchmarkRunRequest;
  configurations: BenchmarkConfig[];
  detection: DetectionMetrics;
  policy_set_hash: string;
  registry_version: string;
  engine_version: string;
  note: string;
}

export interface BenchmarkHistoryResponse {
  items: BenchmarkRun[];
}

export interface CategoryCount {
  category: string;
  count: number;
}

export interface SeverityCount {
  severity: string;
  count: number;
}

export interface TrendPoint {
  date: string;
  total: number;
  compliant: number;
  compliance_rate: number;
}

export interface StatsOverview {
  total_audits: number;
  compliant: number;
  non_compliant: number;
  violations_total: number;
  critical_violations: number;
  compliance_rate: number;
  avg_processing_ms: number;
  p95_processing_ms: number;
  distribution: CategoryCount[];
  severity_distribution: SeverityCount[];
  trend: TrendPoint[];
  recent: AuditRecord[];
}

export interface EngineInfo {
  name: string;
  engine_version: string;
  registry_version: string;
  invariant_count: number;
  adversarial_count: number;
}

// Structured error bodies produced by the backend (HTTPException detail).
export interface ApiErrorDetail {
  code?: string;
  message?: string;
  errors?: string[];
  issues?: { field: string; code: string; message: string }[];
}
