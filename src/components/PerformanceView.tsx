import { Gauge } from 'lucide-react';
import { useState } from 'react';
import { usrApi } from '../services/api';
import type { BenchmarkReport, ProjectSummary } from '../types/usr';
import {
  computeSizeReductionPercent,
  formatBytes,
  formatDurationMs,
  formatMemoryKb,
  formatTimestampShort,
  getValidationTextClass,
  humanizeStatus,
} from '../utils/usrHelpers';

interface PerformanceViewProps {
  projects: ProjectSummary[];
  recentBenchmarks: BenchmarkReport[];
  onRefresh: () => Promise<void>;
}

const ALL_PROFILES = ['dev', 'balanced', 'release', 'size', 'perf'];

export function PerformanceView({ projects, recentBenchmarks, onRefresh }: PerformanceViewProps) {
  const [selectedProject, setSelectedProject] = useState(
    projects.find((p) => p.name === 'USRCoreShowcase')?.name || projects[0]?.name || ''
  );
  const [selectedProfiles, setSelectedProfiles] = useState<string[]>(['dev', 'release', 'size', 'perf']);
  const [runs, setRuns] = useState(5);
  const [running, setRunning] = useState(false);
  const [activeReport, setActiveReport] = useState<BenchmarkReport | null>(recentBenchmarks[0] || null);
  const [error, setError] = useState<string | null>(null);

  function toggleProfile(prof: string) {
    setSelectedProfiles((prev) =>
      prev.includes(prof) ? prev.filter((p) => p !== prof) : [...prev, prof]
    );
  }

  async function handleRunBenchmark() {
    if (!selectedProject || selectedProfiles.length === 0) return;
    setRunning(true);
    setError(null);
    try {
      const report = await usrApi.runBenchmark({
        project: selectedProject,
        target: 'linux',
        profiles: selectedProfiles,
        runs,
      });
      setActiveReport(report);
      await onRefresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setRunning(false);
    }
  }

  const devEntry = activeReport?.results.find((r) => r.profile === 'dev');
  const maxSize = activeReport
    ? Math.max(...activeReport.results.map((r) => r.binary_size_bytes || 0), 1)
    : 1;

  return (
    <div className="space-y-6">
      <section className="bg-white border border-slate-200 rounded-lg p-6 space-y-5">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Native Performance & Footprint Benchmarks</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Measures actual build duration, native ELF binary byte size, wall-clock startup latency, and kernel-reported peak RSS memory via <code className="font-mono">os.wait4</code>. Zero synthetic numbers.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
          <div className="space-y-1">
            <label htmlFor="bench-project" className="block text-xs font-medium text-slate-700">
              Executable Swift Project
            </label>
            <select
              id="bench-project"
              value={selectedProject}
              onChange={(e) => setSelectedProject(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
            >
              {projects.map((p) => (
                <option key={p.path} value={p.name}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="bench-runs" className="block text-xs font-medium text-slate-700">
              Native Executions per Profile
            </label>
            <input
              id="bench-runs"
              type="number"
              min={1}
              max={15}
              value={runs}
              onChange={(e) => setRuns(Math.max(1, Math.min(15, Number(e.target.value) || 1)))}
              className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-md tabular-nums"
            />
          </div>

          <div>
            <button
              type="button"
              disabled={running || !selectedProject || selectedProfiles.length === 0}
              onClick={handleRunBenchmark}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 disabled:opacity-60 whitespace-nowrap"
            >
              <Gauge className="h-4 w-4" aria-hidden="true" />
              <span>{running ? 'Compiling & Benchmarking...' : 'Run Real Benchmark'}</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4 pt-2 border-t border-slate-100 text-xs text-slate-700">
          <span className="font-medium text-slate-600">Optimization Profiles:</span>
          {ALL_PROFILES.map((prof) => (
            <label key={prof} className="inline-flex items-center gap-1.5 font-mono cursor-pointer">
              <input
                type="checkbox"
                checked={selectedProfiles.includes(prof)}
                onChange={() => toggleProfile(prof)}
                className="h-3.5 w-3.5 rounded border-slate-300 text-blue-700"
              />
              <span>{prof}</span>
            </label>
          ))}
        </div>
      </section>

      {error && (
        <div role="alert" className="px-4 py-3 text-sm bg-red-50 border border-red-200 text-red-900 rounded-md">
          {error}
        </div>
      )}

      {activeReport ? (
        <section className="bg-white border border-slate-200 rounded-lg">
          <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Measured Comparison — {activeReport.project_name}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Target: <span className="font-mono">{activeReport.target}</span> · {activeReport.runs_per_profile} native run(s) per profile · Recorded {formatTimestampShort(activeReport.timestamp)}
              </p>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs text-slate-500 bg-slate-50/70">
                  <th className="py-2.5 px-5 font-medium">Profile</th>
                  <th className="py-2.5 px-4 font-medium">Validation</th>
                  <th className="py-2.5 px-4 font-medium text-right">Build Duration</th>
                  <th className="py-2.5 px-4 font-medium text-right">Binary Size</th>
                  <th className="py-2.5 px-4 font-medium">Size Comparison</th>
                  <th className="py-2.5 px-4 font-medium text-right">Startup (Median)</th>
                  <th className="py-2.5 px-5 font-medium text-right">Peak RSS (Median)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {activeReport.results.map((row) => {
                  const pctWidth = row.binary_size_bytes
                    ? Math.max(4, Math.round((row.binary_size_bytes / maxSize) * 100))
                    : 0;
                  const reduction =
                    row.profile !== 'dev'
                      ? computeSizeReductionPercent(devEntry?.binary_size_bytes ?? null, row.binary_size_bytes)
                      : null;
                  return (
                    <tr key={row.profile} className="hover:bg-slate-50/80">
                      <td className="py-3 px-5">
                        <div className="font-medium text-slate-900">{row.profile_name}</div>
                        <div className="text-xs font-mono text-slate-500">{row.profile}</div>
                      </td>
                      <td className={`py-3 px-4 text-xs whitespace-nowrap ${getValidationTextClass(row.validation_level)}`}>
                        {humanizeStatus(row.validation_level)}
                      </td>
                      <td className="py-3 px-4 text-xs font-mono text-right text-slate-800 tabular-nums">
                        {formatDurationMs(row.build_duration_ms)}
                      </td>
                      <td className="py-3 px-4 text-xs font-mono text-right text-slate-900 tabular-nums">
                        <div>{formatBytes(row.binary_size_bytes)}</div>
                        {reduction !== null && (
                          <div className="text-emerald-700 text-[11px]">
                            {reduction >= 0 ? `-${reduction}% vs dev` : `+${Math.abs(reduction)}% vs dev`}
                          </div>
                        )}
                      </td>
                      <td className="py-3 px-4 w-44">
                        <div className="h-2 bg-slate-100 rounded-sm overflow-hidden">
                          <div
                            className="h-full bg-blue-700 rounded-sm"
                            style={{ width: `${pctWidth}%` }}
                          />
                        </div>
                      </td>
                      <td className="py-3 px-4 text-xs font-mono text-right text-slate-800 tabular-nums">
                        {formatDurationMs(row.startup_median_ms)}
                      </td>
                      <td className="py-3 px-5 text-xs font-mono text-right text-slate-800 tabular-nums">
                        {formatMemoryKb(row.peak_rss_kb_median)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <section className="bg-white border border-slate-200 rounded-lg p-8 text-center">
          <p className="text-sm text-slate-600">
            No benchmark runs recorded yet. Select an executable Swift project above and run a real benchmark to measure build times, binary sizes, startup latency, and memory usage.
          </p>
        </section>
      )}
    </div>
  );
}
