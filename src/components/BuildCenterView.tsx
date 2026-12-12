import { Archive, FlaskConical, Play, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { usrApi } from '../services/api';
import type {
  BuildResult,
  OptimizationProfileSpec,
  ProjectSummary,
  TargetOverview,
} from '../types/usr';
import {
  formatBytes,
  formatDurationMs,
  getValidationTextClass,
  humanizeStatus,
} from '../utils/usrHelpers';

interface BuildCenterViewProps {
  projects: ProjectSummary[];
  targets: TargetOverview[];
  profiles: OptimizationProfileSpec[];
  recentBuilds: BuildResult[];
  initialProject?: string;
  onRefresh: () => Promise<void>;
}

export function BuildCenterView({
  projects,
  targets,
  profiles,
  recentBuilds,
  initialProject,
  onRefresh,
}: BuildCenterViewProps) {
  const [selectedProject, setSelectedProject] = useState(
    initialProject || projects.find((p) => p.name === 'USRCoreShowcase')?.name || projects[0]?.name || ''
  );
  const [selectedTarget, setSelectedTarget] = useState('linux');
  const [selectedArch, setSelectedArch] = useState('x86_64');
  const [selectedProfile, setSelectedProfile] = useState('release');
  const [runAfterBuild, setRunAfterBuild] = useState(true);
  const [planOnly, setPlanOnly] = useState(false);

  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [activeBuild, setActiveBuild] = useState<BuildResult | null>(recentBuilds[0] || null);
  const [testOutput, setTestOutput] = useState<{
    ok: boolean;
    validation_level: string;
    duration_ms: number;
    stdout: string;
    stderr: string;
    error?: string;
  } | null>(null);
  const [packageOutput, setPackageOutput] = useState<{
    ok: boolean;
    archive_path?: string;
    archive_size_bytes?: number;
    archive_sha256?: string;
    error?: string;
  } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (initialProject) setSelectedProject(initialProject);
  }, [initialProject]);

  const currentTargetSpec = targets.find((t) => t.id === selectedTarget) || targets[0];

  useEffect(() => {
    if (currentTargetSpec && !currentTargetSpec.architectures.includes(selectedArch)) {
      setSelectedArch(currentTargetSpec.default_arch);
    }
  }, [selectedTarget, currentTargetSpec, selectedArch]);

  async function handleStartBuild() {
    if (!selectedProject) return;
    setBusyAction('build');
    setNotice(null);
    setTestOutput(null);
    setPackageOutput(null);
    try {
      const res = await usrApi.runBuild({
        project: selectedProject,
        target: selectedTarget,
        arch: selectedArch,
        profile: selectedProfile,
        run: runAfterBuild && !planOnly,
        plan_only: planOnly,
      });
      setActiveBuild(res);
      await onRefresh();
    } catch (err) {
      setNotice((err as Error).message);
    } finally {
      setBusyAction(null);
    }
  }

  async function handleRunTests() {
    if (!selectedProject) return;
    setBusyAction('test');
    setNotice(null);
    try {
      const res = await usrApi.runTests(selectedProject);
      setTestOutput(res);
    } catch (err) {
      setNotice((err as Error).message);
    } finally {
      setBusyAction(null);
    }
  }

  async function handlePackage() {
    if (!selectedProject) return;
    setBusyAction('package');
    setNotice(null);
    try {
      const res = await usrApi.packageArtifact({
        project: selectedProject,
        target: selectedTarget,
        profile: selectedProfile,
      });
      setPackageOutput(res);
      await onRefresh();
    } catch (err) {
      setNotice((err as Error).message);
    } finally {
      setBusyAction(null);
    }
  }

  async function handleClean() {
    if (!selectedProject) return;
    setBusyAction('clean');
    setNotice(null);
    try {
      const res = await usrApi.cleanCache({ project: selectedProject });
      setNotice(`Cleaned ${res.count} isolated USR cache director${res.count === 1 ? 'y' : 'ies'} for ${selectedProject}.`);
    } catch (err) {
      setNotice((err as Error).message);
    } finally {
      setBusyAction(null);
    }
  }

  return (
    <div className="space-y-6">
      {/* Build Configuration Controls */}
      <section className="bg-white border border-slate-200 rounded-lg p-6 space-y-5">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Native Compilation & Artifact Control</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Invokes the official Swift compiler via <code className="font-mono">usr build</code> with isolated scratch paths. Never simulates success when a target SDK is missing.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="space-y-1">
            <label htmlFor="build-project" className="block text-xs font-medium text-slate-700">
              Project
            </label>
            <select
              id="build-project"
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
            <label htmlFor="build-target" className="block text-xs font-medium text-slate-700">
              Target Platform
            </label>
            <select
              id="build-target"
              value={selectedTarget}
              onChange={(e) => setSelectedTarget(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
            >
              {targets.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.display_name}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="build-arch" className="block text-xs font-medium text-slate-700">
              Architecture
            </label>
            <select
              id="build-arch"
              value={selectedArch}
              onChange={(e) => setSelectedArch(e.target.value)}
              className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-md bg-white"
            >
              {(currentTargetSpec?.architectures || ['x86_64']).map((arch) => (
                <option key={arch} value={arch}>
                  {arch}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="build-profile" className="block text-xs font-medium text-slate-700">
              Optimization Profile
            </label>
            <select
              id="build-profile"
              value={selectedProfile}
              onChange={(e) => setSelectedProfile(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
            >
              {profiles.map((prof) => (
                <option key={prof.id} value={prof.id}>
                  {prof.name} ({prof.id})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-slate-100">
          <div className="flex flex-wrap items-center gap-5 text-xs text-slate-700">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={runAfterBuild}
                disabled={planOnly}
                onChange={(e) => setRunAfterBuild(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-blue-700"
              />
              <span>Execute & verify output after compile (host targets)</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={planOnly}
                onChange={(e) => setPlanOnly(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-blue-700"
              />
              <span>Generate command plan only (no compile)</span>
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              disabled={busyAction !== null || !selectedProject}
              onClick={handleStartBuild}
              className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 whitespace-nowrap disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{busyAction === 'build' ? 'Compiling...' : 'Run Build'}</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null || !selectedProject}
              onClick={handleRunTests}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 whitespace-nowrap disabled:opacity-60"
            >
              <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{busyAction === 'test' ? 'Testing...' : 'Run Swift Tests'}</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null || !selectedProject}
              onClick={handlePackage}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 whitespace-nowrap disabled:opacity-60"
            >
              <Archive className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{busyAction === 'package' ? 'Packaging...' : 'Package Artifact'}</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null || !selectedProject}
              onClick={handleClean}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-600 hover:text-slate-900 whitespace-nowrap disabled:opacity-60"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clean Cache</span>
            </button>
          </div>
        </div>

        {currentTargetSpec && !currentTargetSpec.can_compile_on_host && (
          <div className="px-4 py-3 text-xs bg-amber-50 border border-amber-200 text-amber-900 rounded-md">
            <span className="font-semibold">Host prerequisite notice:</span>{' '}
            {currentTargetSpec.missing_prerequisites.join(' ')} Running this build will generate an accurate{' '}
            <code className="font-mono">BUILD_PLANNED</code> report without simulating compilation.
          </div>
        )}
      </section>

      {notice && (
        <div role="status" className="px-4 py-3 text-sm bg-slate-100 border border-slate-300 text-slate-800 rounded-md">
          {notice}
        </div>
      )}

      {packageOutput && (
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-2 text-sm">
          <h3 className="font-semibold text-slate-900">Artifact Packaging Result</h3>
          {packageOutput.ok ? (
            <div className="space-y-1 text-xs text-slate-700 font-mono">
              <p>Archive: {packageOutput.archive_path}</p>
              <p>Size: {formatBytes(packageOutput.archive_size_bytes)}</p>
              <p>SHA-256: {packageOutput.archive_sha256}</p>
            </div>
          ) : (
            <p className="text-red-700 text-xs">{packageOutput.error}</p>
          )}
        </section>
      )}

      {testOutput && (
        <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="flex items-center justify-between gap-4">
            <h3 className="text-sm font-semibold text-slate-900">
              Swift Test Suite —{' '}
              <span className={testOutput.ok ? 'text-emerald-700' : 'text-red-700'}>
                {testOutput.ok ? 'PASSED' : 'FAILED'} ({humanizeStatus(testOutput.validation_level)})
              </span>
            </h3>
            <span className="text-xs font-mono text-slate-500 tabular-nums">
              {formatDurationMs(testOutput.duration_ms)}
            </span>
          </div>
          <pre className="p-4 bg-slate-950 text-slate-100 text-xs font-mono rounded-md overflow-x-auto max-h-72 whitespace-pre-wrap">
            {(testOutput.stdout || testOutput.stderr || testOutput.error || '').trim()}
          </pre>
        </section>
      )}

      {/* Active Build Result Output */}
      {activeBuild && (
        <section className="bg-white border border-slate-200 rounded-lg divide-y divide-slate-200">
          <div className="p-5 flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-semibold text-slate-900">
                  {activeBuild.project_name} · {activeBuild.build_id}
                </h3>
                <span className={`text-xs ${getValidationTextClass(activeBuild.validation_level)}`}>
                  {humanizeStatus(activeBuild.validation_level)}
                </span>
              </div>
              <p className="text-xs font-mono text-slate-500">
                {activeBuild.target_triple} · profile: {activeBuild.profile} · exit code: {activeBuild.exit_code}
              </p>
            </div>
            <div className="flex items-center gap-6 text-right text-xs font-mono tabular-nums">
              <div>
                <div className="text-slate-500">Build Time</div>
                <div className="font-semibold text-slate-900">{formatDurationMs(activeBuild.duration_ms)}</div>
              </div>
              <div>
                <div className="text-slate-500">Binary Size</div>
                <div className="font-semibold text-slate-900">{formatBytes(activeBuild.artifact_size_bytes)}</div>
              </div>
              <div>
                <div className="text-slate-500">Run Time</div>
                <div className="font-semibold text-slate-900">
                  {formatDurationMs(activeBuild.execution_duration_ms)}
                </div>
              </div>
            </div>
          </div>

          <div className="p-5 space-y-4 text-xs">
            <div>
              <p className="font-medium text-slate-700 mb-1.5">Compiler Command</p>
              <code className="block p-3 bg-slate-50 border border-slate-200 rounded-md font-mono text-slate-800 break-all">
                {activeBuild.command.join(' ')}
              </code>
            </div>

            {activeBuild.artifact_path && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <p className="font-medium text-slate-700 mb-1">Generated Binary Artifact</p>
                  <p className="font-mono text-slate-800 break-all">{activeBuild.artifact_path}</p>
                </div>
                <div>
                  <p className="font-medium text-slate-700 mb-1">
                    Linked Runtime Dependencies ({activeBuild.runtime_dependencies.length})
                  </p>
                  <p className="font-mono text-slate-600 break-all">
                    {activeBuild.runtime_dependencies.slice(0, 8).join(', ') || 'Static / None'}
                  </p>
                </div>
              </div>
            )}

            {activeBuild.missing_prerequisites.length > 0 && (
              <div className="p-3.5 bg-amber-50 border border-amber-200 rounded-md text-amber-900 space-y-1">
                <p className="font-semibold">Missing Prerequisites</p>
                <ul className="list-disc pl-4 space-y-0.5">
                  {activeBuild.missing_prerequisites.map((m, i) => (
                    <li key={i}>{m}</li>
                  ))}
                </ul>
              </div>
            )}

            {activeBuild.diagnostics.length > 0 && (
              <div className="space-y-1.5">
                <p className="font-medium text-slate-700">
                  Compiler Diagnostics ({activeBuild.diagnostics.length})
                </p>
                <div className="border border-slate-200 rounded-md divide-y divide-slate-100">
                  {activeBuild.diagnostics.map((d, i) => (
                    <div key={i} className="px-3 py-2 font-mono text-xs flex gap-3">
                      <span
                        className={
                          d.severity === 'error'
                            ? 'text-red-700 font-semibold uppercase'
                            : 'text-amber-700 font-semibold uppercase'
                        }
                      >
                        {d.severity}
                      </span>
                      <span className="text-slate-800 break-all">
                        {d.file ? `${d.file}:${d.line}:${d.column}: ` : ''}
                        {d.message}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeBuild.execution_output !== null && (
              <div>
                <p className="font-medium text-slate-700 mb-1.5">
                  Native Execution Output (exit code {activeBuild.execution_exit_code})
                </p>
                <pre className="p-4 bg-slate-950 text-emerald-300 font-mono text-xs rounded-md overflow-x-auto whitespace-pre-wrap">
                  {activeBuild.execution_output.trim() || '(no output)'}
                </pre>
              </div>
            )}

            {(activeBuild.stdout || activeBuild.stderr) && (
              <div>
                <p className="font-medium text-slate-700 mb-1.5">Compiler Output</p>
                <pre className="p-4 bg-slate-950 text-slate-100 font-mono text-xs rounded-md overflow-x-auto max-h-72 whitespace-pre-wrap">
                  {[activeBuild.stdout, activeBuild.stderr].filter(Boolean).join('\n').trim()}
                </pre>
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
