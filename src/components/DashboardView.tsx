import { ArrowRight, Stethoscope } from 'lucide-react';
import { useState } from 'react';
import { usrApi } from '../services/api';
import type { NavSection, UsrInfoResponse } from '../types/usr';
import {
  formatBytes,
  formatDurationMs,
  formatTimestampShort,
  getCompatibilityTextClass,
  getValidationTextClass,
  humanizeStatus,
} from '../utils/usrHelpers';

interface DashboardViewProps {
  info: UsrInfoResponse;
  onNavigate: (section: NavSection, selectedProject?: string) => void;
}

export function DashboardView({ info, onNavigate }: DashboardViewProps) {
  const [doctorResult, setDoctorResult] = useState<{
    checks: Array<{ name: string; status: string; detail: string }>;
    summary: string;
    errors: number;
    warnings: number;
  } | null>(null);
  const [runningDoctor, setRunningDoctor] = useState(false);

  const activeToolchain = info.toolchains[0] || null;
  const readyTargetsCount = info.targets.filter((t) => t.can_compile_on_host).length;
  const verifiedBuildsCount = info.recent_builds.filter((b) => b.validation_level === 'VERIFIED').length;

  async function handleRunDoctor() {
    setRunningDoctor(true);
    try {
      const res = await usrApi.getDoctor();
      setDoctorResult(res);
    } finally {
      setRunningDoctor(false);
    }
  }

  return (
    <div className="space-y-8">
      {/* Summary metrics strip — flat hairline dividers, zero nested cards */}
      <section aria-label="Environment Summary" className="bg-white border border-slate-200 rounded-lg">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-slate-200">
          <div className="p-5">
            <p className="text-xs text-slate-500">Active Swift Compiler</p>
            <p className="mt-1.5 text-xl font-semibold text-slate-900 font-mono tabular-nums">
              {activeToolchain ? `Swift ${activeToolchain.version}` : 'Not Installed'}
            </p>
            <p className="mt-1 text-xs text-slate-500 font-mono truncate">
              {activeToolchain ? activeToolchain.default_target_triple : 'Run install-swift-linux.sh'}
            </p>
          </div>
          <div className="p-5">
            <p className="text-xs text-slate-500">Host-Ready Targets</p>
            <p className="mt-1.5 text-xl font-semibold text-slate-900 font-mono tabular-nums">
              {readyTargetsCount} / {info.targets.length}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {info.host.os_pretty} · {info.host.architecture}
            </p>
          </div>
          <div className="p-5">
            <p className="text-xs text-slate-500">Workspace Swift Packages</p>
            <p className="mt-1.5 text-xl font-semibold text-slate-900 font-mono tabular-nums">
              {info.projects.length}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {info.sdks.installed_swift_sdks.length} Swift SDK bundle(s) installed
            </p>
          </div>
          <div className="p-5">
            <p className="text-xs text-slate-500">Verified Builds Recorded</p>
            <p className="mt-1.5 text-xl font-semibold text-slate-900 font-mono tabular-nums">
              {verifiedBuildsCount} / {info.recent_builds.length}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Level 5 runtime-checked builds
            </p>
          </div>
        </div>
      </section>

      {/* Toolchain & Host Doctor Row */}
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div className="xl:col-span-7 bg-white border border-slate-200 rounded-lg">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Target Platform Readiness</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Honest compilation and execution capabilities detected on this host
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('build')}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700 hover:text-blue-900 whitespace-nowrap shrink-0"
            >
              <span>Open Build Center</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs text-slate-500 bg-slate-50/70">
                  <th className="py-2.5 px-5 font-medium">Target</th>
                  <th className="py-2.5 px-4 font-medium">Architectures</th>
                  <th className="py-2.5 px-4 font-medium">Host Status</th>
                  <th className="py-2.5 px-4 font-medium">Compile</th>
                  <th className="py-2.5 px-5 font-medium">Execute</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {info.targets.map((tgt) => (
                  <tr key={tgt.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-5">
                      <div className="font-medium text-slate-900">{tgt.display_name}</div>
                      <div className="text-xs text-slate-500 font-mono">{tgt.id}</div>
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-700">
                      {tgt.architectures.join(', ')}
                    </td>
                    <td className={`py-3 px-4 text-xs whitespace-nowrap ${getCompatibilityTextClass(tgt.host_readiness)}`}>
                      {humanizeStatus(tgt.host_readiness)}
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-700 whitespace-nowrap">
                      {tgt.can_compile_on_host ? 'Available' : 'Needs SDK/Host'}
                    </td>
                    <td className="py-3 px-5 text-xs text-slate-700 whitespace-nowrap">
                      {tgt.can_execute_on_host ? 'Native' : 'Unavailable'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Installed Compilers & Doctor */}
        <div className="xl:col-span-5 bg-white border border-slate-200 rounded-lg">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Compiler & Host Diagnostics</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Live detection via <code className="font-mono">usr doctor</code>
              </p>
            </div>
            <button
              type="button"
              onClick={handleRunDoctor}
              disabled={runningDoctor}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-800 bg-slate-100 hover:bg-slate-200 rounded-md transition-colors whitespace-nowrap shrink-0 disabled:opacity-60"
            >
              <Stethoscope className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{runningDoctor ? 'Running...' : 'Run Doctor'}</span>
            </button>
          </div>
          <div className="p-5 space-y-4">
            {info.toolchains.length > 0 ? (
              <div className="space-y-2.5 text-xs">
                {info.toolchains.map((tc) => (
                  <div key={tc.path} className="pb-3 border-b border-slate-100 last:border-b-0 last:pb-0 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">Swift {tc.version}</span>
                      <span className="text-slate-500">source: {tc.source}</span>
                    </div>
                    <p className="font-mono text-slate-600 break-all">{tc.path}</p>
                    <p className="text-slate-500">
                      Clang: <span className="font-mono text-slate-700">{tc.clang_path ? 'bundled' : 'missing'}</span>
                      {' · '}
                      LLD: <span className="font-mono text-slate-700">{tc.lld_path ? 'bundled' : 'missing'}</span>
                      {' · '}
                      Strip: <span className="font-mono text-slate-700">{tc.strip_path ? 'available' : 'missing'}</span>
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-red-700">
                No Swift compiler detected on this host. Native compilation is unavailable until an official Swift toolchain is installed.
              </p>
            )}

            <div className="pt-2 border-t border-slate-200 text-xs text-slate-600 grid grid-cols-2 gap-y-2 gap-x-4">
              <div>
                <span className="text-slate-500">CPU Cores:</span>{' '}
                <span className="font-mono text-slate-900 tabular-nums">{info.host.cpu_count}</span>
              </div>
              <div>
                <span className="text-slate-500">Memory:</span>{' '}
                <span className="font-mono text-slate-900 tabular-nums">
                  {info.host.memory_total_mb ? `${(info.host.memory_total_mb / 1024).toFixed(1)} GiB` : '—'}
                </span>
              </div>
              <div>
                <span className="text-slate-500">Disk Free:</span>{' '}
                <span className="font-mono text-slate-900 tabular-nums">{info.host.disk_free_gb} GiB</span>
              </div>
              <div>
                <span className="text-slate-500">Python CLI:</span>{' '}
                <span className="font-mono text-slate-900 tabular-nums">{info.host.python_version}</span>
              </div>
            </div>

            {doctorResult && (
              <div className="pt-3 border-t border-slate-200 space-y-2">
                <p className="text-xs font-semibold text-slate-900">{doctorResult.summary}</p>
                <ul className="space-y-1.5 text-xs">
                  {doctorResult.checks.map((c) => (
                    <li key={c.name} className="flex items-start justify-between gap-3">
                      <span className="text-slate-700 font-medium">{c.name}</span>
                      <span
                        className={`font-mono text-right ${
                          c.status === 'ok'
                            ? 'text-emerald-700'
                            : c.status === 'error'
                              ? 'text-red-700'
                              : 'text-amber-700'
                        }`}
                      >
                        {c.status.toUpperCase()}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Recent Real Build History */}
      <section className="bg-white border border-slate-200 rounded-lg">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Recent Build History</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Persisted executions from <code className="font-mono">usr build</code> with exact compiler outcomes
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('projects')}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700 hover:text-blue-900 whitespace-nowrap shrink-0"
          >
            <span>Manage Projects</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        {info.recent_builds.length === 0 ? (
          <div className="p-8 text-center">
            <p className="text-sm text-slate-600">No builds recorded yet in this workspace.</p>
            <button
              type="button"
              onClick={() => onNavigate('build')}
              className="mt-3 px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800"
            >
              Start First Build
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs text-slate-500 bg-slate-50/70">
                  <th className="py-2.5 px-5 font-medium">Project</th>
                  <th className="py-2.5 px-4 font-medium">Target / Profile</th>
                  <th className="py-2.5 px-4 font-medium">Validation Level</th>
                  <th className="py-2.5 px-4 font-medium text-right">Duration</th>
                  <th className="py-2.5 px-4 font-medium text-right">Artifact Size</th>
                  <th className="py-2.5 px-5 font-medium text-right">Recorded</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {info.recent_builds.slice(0, 10).map((b) => (
                  <tr key={b.build_id} className="hover:bg-slate-50/80">
                    <td className="py-3 px-5">
                      <button
                        type="button"
                        onClick={() => onNavigate('build', b.project_name)}
                        className="font-medium text-slate-900 hover:text-blue-700 text-left"
                      >
                        {b.project_name}
                      </button>
                      <div className="text-xs font-mono text-slate-500">{b.build_id}</div>
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-700 font-mono">
                      {b.target}/{b.architecture} · {b.profile}
                    </td>
                    <td className={`py-3 px-4 text-xs whitespace-nowrap ${getValidationTextClass(b.validation_level)}`}>
                      {humanizeStatus(b.validation_level)}
                      {!b.success && ' (Unavailable/Failed)'}
                    </td>
                    <td className="py-3 px-4 text-xs font-mono text-right text-slate-700 tabular-nums">
                      {formatDurationMs(b.duration_ms)}
                    </td>
                    <td className="py-3 px-4 text-xs font-mono text-right text-slate-700 tabular-nums">
                      {formatBytes(b.artifact_size_bytes)}
                    </td>
                    <td className="py-3 px-5 text-xs text-right text-slate-500 tabular-nums whitespace-nowrap">
                      {formatTimestampShort(b.timestamp)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
