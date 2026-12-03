// TanStack Query hooks — the single data-access surface for every page.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiPatch, apiPost } from "@/lib/api";
import type {
  BenchmarkHistoryResponse,
  BenchmarkRun,
  BenchmarkRunRequest,
  CallDetailResponse,
  CallListResponse,
  CallSubmitResponse,
  EngineInfo,
  MutationRunRequest,
  MutationRunResponse,
  MutationScenarioListResponse,
  Policy,
  PolicyCreateRequest,
  PolicyListResponse,
  PolicyUpdateRequest,
  PolicyVersionResponse,
  StatsOverview,
  SuiteHistoryResponse,
  SuiteName,
  SuiteResponse,
  TestCatalogResponse,
  TranscriptInput,
} from "@/types/sentinel";

export const keys = {
  overview: ["stats", "overview"] as const,
  engine: ["engine"] as const,
  calls: (params: string) => ["calls", params] as const,
  call: (id: string) => ["call", id] as const,
  policies: ["policies"] as const,
  policyVersions: (id: string) => ["policies", id, "versions"] as const,
  catalog: ["tests", "catalog"] as const,
  testHistory: ["tests", "history"] as const,
  scenarios: ["mutation", "scenarios"] as const,
  benchHistory: ["benchmark", "history"] as const,
};

export interface CallFilters {
  query: string;
  severity: string;
  category: string;
  status: string;
  dateFrom: string;
  dateTo: string;
  page: number;
  pageSize: number;
}

export function callFiltersToParams(f: CallFilters): string {
  const params = new URLSearchParams();
  if (f.query.trim()) params.set("query", f.query.trim());
  if (f.severity !== "all") params.set("severity", f.severity);
  if (f.category !== "all") params.set("category", f.category);
  if (f.status !== "all") params.set("status", f.status);
  if (f.dateFrom) params.set("date_from", f.dateFrom);
  if (f.dateTo) params.set("date_to", f.dateTo);
  params.set("limit", String(f.pageSize));
  params.set("skip", String(f.page * f.pageSize));
  return params.toString();
}

export const useOverview = () =>
  useQuery({ queryKey: keys.overview, queryFn: () => apiGet<StatsOverview>("/stats/overview"), retry: 1 });

export const useEngineInfo = () =>
  useQuery({ queryKey: keys.engine, queryFn: () => apiGet<EngineInfo>("/engine"), retry: 1, staleTime: 60_000 });

export const useCalls = (params: string) =>
  useQuery({
    queryKey: keys.calls(params),
    queryFn: () => apiGet<CallListResponse>(`/calls?${params}`),
    retry: 1,
    placeholderData: (prev) => prev,
  });

export const useCall = (callId: string) =>
  useQuery({
    queryKey: keys.call(callId),
    queryFn: () => apiGet<CallDetailResponse>(`/calls/${encodeURIComponent(callId)}`),
    retry: false,
    enabled: Boolean(callId),
  });

export function useSubmitCall() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (transcript: TranscriptInput) =>
      apiPost<CallSubmitResponse>("/calls", { transcript, metadata: {} }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["calls"] });
      qc.invalidateQueries({ queryKey: keys.overview });
    },
  });
}

export const usePolicies = () =>
  useQuery({ queryKey: keys.policies, queryFn: () => apiGet<PolicyListResponse>("/policies"), retry: 1 });

export const usePolicyVersions = (policyId: string | null) =>
  useQuery({
    queryKey: keys.policyVersions(policyId ?? ""),
    queryFn: () => apiGet<PolicyVersionResponse>(`/policies/${encodeURIComponent(policyId ?? "")}/versions`),
    enabled: Boolean(policyId),
    retry: false,
  });

export function useCreatePolicy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: PolicyCreateRequest) => apiPost<Policy>("/policies", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.policies }),
  });
}

export function useUpdatePolicy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ policyId, patch }: { policyId: string; patch: PolicyUpdateRequest }) =>
      apiPatch<Policy>(`/policies/${encodeURIComponent(policyId)}`, patch),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: keys.policies });
      qc.invalidateQueries({ queryKey: keys.policyVersions(vars.policyId) });
    },
  });
}

export const useTestCatalog = () =>
  useQuery({ queryKey: keys.catalog, queryFn: () => apiGet<TestCatalogResponse>("/tests/catalog"), retry: 1 });

export const useTestHistory = () =>
  useQuery({ queryKey: keys.testHistory, queryFn: () => apiGet<SuiteHistoryResponse>("/tests/history?limit=8"), retry: 1 });

export function useRunSuite() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (suite: SuiteName) => apiPost<SuiteResponse>("/tests/run", { suite }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.testHistory }),
  });
}

export const useMutationScenarios = () =>
  useQuery({
    queryKey: keys.scenarios,
    queryFn: () => apiGet<MutationScenarioListResponse>("/mutation/scenarios"),
    retry: 1,
    staleTime: 60_000,
  });

export const useRunMutation = () =>
  useMutation({ mutationFn: (body: MutationRunRequest) => apiPost<MutationRunResponse>("/mutation/run", body) });

export const useBenchmarkHistory = () =>
  useQuery({
    queryKey: keys.benchHistory,
    queryFn: () => apiGet<BenchmarkHistoryResponse>("/benchmark/history?limit=10"),
    retry: 1,
  });

export function useRunBenchmark() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: BenchmarkRunRequest) => apiPost<BenchmarkRun>("/benchmark/run", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.benchHistory }),
  });
}
