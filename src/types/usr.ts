export type NavSection =
  | 'dashboard'
  | 'projects'
  | 'compatibility'
  | 'build'
  | 'sdks'
  | 'performance'
  | 'settings';

export type CompatibilityStatus =
  | 'SUPPORTED'
  | 'PARTIALLY_SUPPORTED'
  | 'REQUIRES_ADAPTER'
  | 'UNSUPPORTED'
  | 'NOT_VERIFIED';

export type ValidationLevel =
  | 'STATIC_CHECKED'
  | 'BUILD_PLANNED'
  | 'COMPILED'
  | 'EXECUTED'
  | 'VERIFIED';

export interface SwiftToolchainInfo {
  path: string;
  swiftc_path: string;
  version: string;
  raw_version_output: string;
  default_target_triple: string;
  clang_path: string | null;
  lld_path: string | null;
  strip_path: string | null;
  source: string;
}

export interface HostEnvironment {
  os: string;
  os_pretty: string;
  kernel: string;
  architecture: string;
  raw_machine: string;
  cpu_count: number;
  memory_total_mb: number | null;
  disk_free_gb: number;
  python_version: string;
  tools: Record<string, { installed: boolean; path: string | null }>;
}

export interface TargetOverview {
  id: string;
  display_name: string;
  default_arch: string;
  architectures: string[];
  triples: Record<string, string>;
  linker_mode: string;
  can_compile_on_host: boolean;
  can_execute_on_host: boolean;
  host_readiness: CompatibilityStatus;
  missing_prerequisites: string[];
  ui_recommendation: string;
}

export interface OptimizationProfileSpec {
  id: string;
  name: string;
  swift_configuration: string;
  swiftc_flags: string[];
  strip_binary: boolean;
  use_lto: boolean;
  description: string;
}

export interface ProjectSummary {
  name: string;
  directory_name: string;
  category: 'sample' | 'project' | 'adapter';
  path: string;
  relative_path: string;
  swift_tools_version: string;
  swift_file_count: number;
  products: Array<{ name: string; type: string; targets: string[] }>;
  dependencies: Array<{ kind: string; identity: string; location: string }>;
  configured_targets: string[];
  default_profile: string;
  description: string;
}

export interface CompilerDiagnostic {
  severity: string;
  message: string;
  file: string;
  line: number;
  column: number;
}

export interface BuildResult {
  build_id: string;
  timestamp: string;
  project_name: string;
  project_path: string;
  target: string;
  architecture: string;
  target_triple: string;
  profile: string;
  validation_level: ValidationLevel;
  success: boolean;
  exit_code: number;
  duration_ms: number;
  command: string[];
  stdout: string;
  stderr: string;
  diagnostics: CompilerDiagnostic[];
  artifact_path: string | null;
  artifact_size_bytes: number | null;
  runtime_dependencies: string[];
  execution_output: string | null;
  execution_exit_code: number | null;
  execution_duration_ms: number | null;
  missing_prerequisites: string[];
  notes: string[];
}

export interface CompatibilityFinding {
  file: string;
  line: number;
  symbol: string;
  category: string;
  status: CompatibilityStatus;
  affected_targets: string[];
  guarded_by_conditional: boolean;
  message: string;
  recommendation: string;
}

export interface CompatibilityReport {
  project_name: string;
  project_path: string;
  validation_level: ValidationLevel;
  files_scanned: number;
  scanned_files: string[];
  imported_modules: string[];
  features_detected: Record<string, boolean>;
  findings: CompatibilityFinding[];
  recommendations: Array<{ symbol: string; status: CompatibilityStatus; recommendation: string }>;
  target_compatibility: Record<
    string,
    {
      target: string;
      status: CompatibilityStatus;
      blocker_count: number;
      adapter_count: number;
      partial_count: number;
      unverified_count: number;
    }
  >;
  summary: {
    total_findings: number;
    unsupported_count: number;
    adapter_required_count: number;
    partial_count: number;
    not_verified_count: number;
  };
}

export interface SdkCatalogEntry {
  id: string;
  name: string;
  target: string;
  architectures: string[];
  swift_version: string;
  url: string;
  checksum_sha256: string;
  install_method: string;
  license: string;
  notes: string;
}

export interface SdkStatusReport {
  swift_toolchain_installed: boolean;
  swift_version: string | null;
  installed_swift_sdks: string[];
  swift_sdk_error: string | null;
  android_ndk: { installed: boolean; path: string | null; version: string | null };
  apple_sdks: Array<{ id: string; target: string; path: string; version: string; source: string }>;
  windows_sdk: { installed: boolean; path: string | null };
  wasi_runtimes: Array<{ name: string; path: string; version: string }>;
  catalog: SdkCatalogEntry[];
}

export interface BenchmarkProfileEntry {
  profile: string;
  profile_name: string;
  build_success: boolean;
  validation_level: ValidationLevel;
  build_duration_ms: number;
  binary_size_bytes: number | null;
  artifact_path: string | null;
  runtime_dependencies_count: number;
  runs_completed: number;
  startup_min_ms: number | null;
  startup_median_ms: number | null;
  startup_mean_ms: number | null;
  startup_max_ms: number | null;
  peak_rss_kb_median: number | null;
  notes: string[];
}

export interface BenchmarkReport {
  timestamp: string;
  project_name: string;
  project_path: string;
  target: string;
  runs_per_profile: number;
  results: BenchmarkProfileEntry[];
}

export interface UsrConfig {
  preferred_swift_path: string;
  build_cache_dir: string;
  sdk_locations: {
    android_ndk: string;
    swift_sdks: string;
    windows_sdk: string;
  };
  default_optimization_profile: string;
  diagnostic_verbosity: string;
  parallel_jobs: number;
  auto_strip_size_profile: boolean;
  max_history_entries: number;
}

export interface UsrInfoResponse {
  usr_version: string;
  workspace_root: string;
  host: HostEnvironment;
  toolchains: SwiftToolchainInfo[];
  sdks: SdkStatusReport;
  targets: TargetOverview[];
  optimization_profiles: OptimizationProfileSpec[];
  projects: ProjectSummary[];
  recent_builds: BuildResult[];
  recent_benchmarks: BenchmarkReport[];
  config: UsrConfig;
}
