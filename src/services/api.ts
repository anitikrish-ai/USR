import type {
  BenchmarkReport,
  BuildResult,
  CompatibilityReport,
  SdkStatusReport,
  UsrConfig,
  UsrInfoResponse,
} from '../types/usr';

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  const data = await res.json();
  if (!res.ok && data && typeof data === 'object' && 'error' in data && !('validation_level' in data)) {
    throw new Error(String((data as { error: unknown }).error));
  }
  return data as T;
}

export const usrApi = {
  getInfo: () => requestJson<UsrInfoResponse>('/api/info'),
  getDoctor: () =>
    requestJson<{
      usr_version: string;
      checks: Array<{ name: string; status: string; detail: string }>;
      errors: number;
      warnings: number;
      summary: string;
    }>('/api/doctor'),

  initProject: (payload: { name: string; template: 'executable' | 'library'; force?: boolean }) =>
    requestJson<{ ok: boolean; name: string; path: string; files_created: string[]; error?: string }>(
      '/api/projects/init',
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  importProject: (payload: { name: string; files: Record<string, string>; force?: boolean }) =>
    requestJson<{ ok: boolean; name: string; path: string; files_written: string[]; error?: string }>(
      '/api/projects/import',
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  updateProjectConfig: (payload: { project: string; targets?: string[]; default_profile?: string }) =>
    requestJson<{ ok: boolean; error?: string }>('/api/projects/config', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  resolveDependencies: (project: string) =>
    requestJson<{ ok: boolean; stdout: string; stderr: string; duration_ms: number; error?: string }>(
      '/api/projects/resolve',
      { method: 'POST', body: JSON.stringify({ project }) }
    ),

  analyzeProject: (payload: { project: string; target?: string }) =>
    requestJson<CompatibilityReport>('/api/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyzeSource: (payload: { source: string; target?: string }) =>
    requestJson<CompatibilityReport>('/api/analyze/source', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runBuild: (payload: {
    project: string;
    target: string;
    arch?: string;
    profile: string;
    run?: boolean;
    plan_only?: boolean;
  }) =>
    requestJson<BuildResult>('/api/build', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runTests: (project: string) =>
    requestJson<{
      ok: boolean;
      validation_level: string;
      duration_ms: number;
      stdout: string;
      stderr: string;
      error?: string;
    }>('/api/test', {
      method: 'POST',
      body: JSON.stringify({ project }),
    }),

  packageArtifact: (payload: { project: string; target: string; profile: string }) =>
    requestJson<{
      ok: boolean;
      archive_path?: string;
      archive_size_bytes?: number;
      archive_sha256?: string;
      error?: string;
    }>('/api/package', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  cleanCache: (payload: { project?: string; all?: boolean }) =>
    requestJson<{ ok: boolean; count: number; removed_paths: string[] }>('/api/clean', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getSdks: () => requestJson<SdkStatusReport>('/api/sdks'),

  installSdk: (payload: { sdk_id: string; checksum?: string }) =>
    requestJson<{ ok: boolean; stdout?: string; stderr?: string; error?: string; verified_sha256?: string }>(
      '/api/sdks/install',
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  runBenchmark: (payload: { project: string; target: string; profiles: string[]; runs: number }) =>
    requestJson<BenchmarkReport>('/api/benchmark', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateSettings: (payload: Partial<UsrConfig>) =>
    requestJson<UsrConfig>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
};
