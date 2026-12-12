import { Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { usrApi } from '../services/api';
import type { CompatibilityReport, ProjectSummary } from '../types/usr';
import { filterFindings, getCompatibilityTextClass, humanizeStatus } from '../utils/usrHelpers';

interface CompatibilityViewProps {
  projects: ProjectSummary[];
  initialProject?: string;
}

const DEFAULT_SNIPPET = `import Foundation
import SwiftUI
import Darwin

@objc final class SampleController: NSObject {
    let session = URLSession.shared
}
`;

export function CompatibilityView({ projects, initialProject }: CompatibilityViewProps) {
  const [sourceMode, setSourceMode] = useState<'project' | 'snippet'>('project');
  const [selectedProject, setSelectedProject] = useState(
    initialProject || projects.find((p) => p.name === 'AppleLegacyAuditSample')?.name || projects[0]?.name || ''
  );
  const [snippet, setSnippet] = useState(DEFAULT_SNIPPET);
  const [targetFilter, setTargetFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [report, setReport] = useState<CompatibilityReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (initialProject) {
      setSelectedProject(initialProject);
      setSourceMode('project');
    }
  }, [initialProject]);

  async function runAnalysis(projOverride?: string) {
    const proj = projOverride ?? selectedProject;
    setLoading(true);
    setError(null);
    try {
      const res =
        sourceMode === 'project'
          ? await usrApi.analyzeProject({ project: proj, target: targetFilter || undefined })
          : await usrApi.analyzeSource({ source: snippet, target: targetFilter || undefined });
      setReport(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (selectedProject && sourceMode === 'project') {
      void runAnalysis(selectedProject);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedProject]);

  const filteredFindings = report ? filterFindings(report.findings, statusFilter, searchQuery) : [];

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Swift Compatibility & API Portability Analyzer</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Inspects Swift imports, conditional <code className="font-mono">#if canImport / os</code> guards, and Apple-exclusive framework usage.
            </p>
          </div>
          <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-lg">
            <button
              type="button"
              onClick={() => setSourceMode('project')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                sourceMode === 'project' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Workspace Project
            </button>
            <button
              type="button"
              onClick={() => setSourceMode('snippet')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                sourceMode === 'snippet' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Inspect Swift Snippet
            </button>
          </div>
        </div>

        {sourceMode === 'project' ? (
          <div className="flex flex-wrap items-end gap-4">
            <div className="flex-1 min-w-[220px] space-y-1">
              <label htmlFor="compat-project" className="block text-xs font-medium text-slate-700">
                Swift Project
              </label>
              <select
                id="compat-project"
                value={selectedProject}
                onChange={(e) => setSelectedProject(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
              >
                {projects.map((p) => (
                  <option key={p.path} value={p.name}>
                    {p.name} ({p.category})
                  </option>
                ))}
              </select>
            </div>
            <div className="w-48 space-y-1">
              <label htmlFor="compat-target-filter" className="block text-xs font-medium text-slate-700">
                Focus Target
              </label>
              <select
                id="compat-target-filter"
                value={targetFilter}
                onChange={(e) => setTargetFilter(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
              >
                <option value="">All Platforms</option>
                <option value="linux">Linux (glibc)</option>
                <option value="linux-static">Linux Static (musl)</option>
                <option value="android">Android</option>
                <option value="windows">Windows</option>
                <option value="macos">macOS</option>
                <option value="ios">iOS</option>
                <option value="ipados">iPadOS</option>
                <option value="wasm">WebAssembly</option>
              </select>
            </div>
            <button
              type="button"
              disabled={loading || !selectedProject}
              onClick={() => runAnalysis()}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 whitespace-nowrap disabled:opacity-60"
            >
              {loading ? 'Analyzing...' : 'Run Analysis'}
            </button>
          </div>
        ) : (
          <div className="space-y-3">
            <label htmlFor="compat-snippet" className="block text-xs font-medium text-slate-700">
              Swift Source Code (analyzed statically; never executed)
            </label>
            <textarea
              id="compat-snippet"
              rows={7}
              value={snippet}
              onChange={(e) => setSnippet(e.target.value)}
              className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
            <button
              type="button"
              disabled={loading}
              onClick={() => runAnalysis()}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 disabled:opacity-60"
            >
              {loading ? 'Analyzing...' : 'Analyze Swift Snippet'}
            </button>
          </div>
        )}
      </div>

      {error && (
        <div role="alert" className="px-4 py-3 text-sm bg-red-50 border border-red-200 text-red-900 rounded-md">
          {error}
        </div>
      )}

      {report && (
        <>
          {/* Target Compatibility Matrix */}
          <section className="bg-white border border-slate-200 rounded-lg">
            <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Target Matrix — {report.project_name}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  {report.files_scanned} Swift file(s) scanned · Validation: {humanizeStatus(report.validation_level)} · Imported modules:{' '}
                  <span className="font-mono text-slate-700">
                    {report.imported_modules.join(', ') || 'None'}
                  </span>
                </p>
              </div>
              <div className="text-xs text-slate-600 font-mono tabular-nums">
                Unsupported: {report.summary.unsupported_count} · Adapter: {report.summary.adapter_required_count} · Partial: {report.summary.partial_count}
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 divide-x divide-slate-200">
              {Object.values(report.target_compatibility).map((cell) => (
                <div key={cell.target} className="p-4 border-b border-slate-100">
                  <div className="text-xs font-mono text-slate-500">{cell.target}</div>
                  <div className={`mt-1 text-sm ${getCompatibilityTextClass(cell.status)}`}>
                    {humanizeStatus(cell.status)}
                  </div>
                  <div className="mt-1 text-xs text-slate-500 tabular-nums">
                    {cell.blocker_count} blockers · {cell.adapter_count} adapters · {cell.partial_count} partial
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Findings Table */}
          <section className="bg-white border border-slate-200 rounded-lg">
            <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-lg">
                {(['ALL', 'UNSUPPORTED', 'REQUIRES_ADAPTER', 'PARTIALLY_SUPPORTED', 'NOT_VERIFIED'] as const).map(
                  (st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setStatusFilter(st)}
                      className={`px-2.5 py-1 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                        statusFilter === st ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {st === 'ALL' ? `All (${report.findings.length})` : humanizeStatus(st)}
                    </button>
                  )
                )}
              </div>

              <div className="relative w-full sm:w-64">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input
                  type="search"
                  aria-label="Filter findings"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter symbol or recommendation..."
                  className="w-full pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600"
                />
              </div>
            </div>

            {filteredFindings.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-600">
                {report.findings.length === 0
                  ? 'No platform incompatibility blockers detected in static source analysis.'
                  : 'No findings match the current filter criteria.'}
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {filteredFindings.map((f, idx) => (
                  <div key={`${f.file}-${f.line}-${f.symbol}-${idx}`} className="p-5 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2 text-sm">
                        <code className="font-mono font-semibold text-slate-900">{f.symbol}</code>
                        <span className="text-xs text-slate-500">
                          {f.file}:{f.line} · {f.category}
                          {f.guarded_by_conditional ? ' · guarded by #if' : ''}
                        </span>
                      </div>
                      <span className={`text-xs whitespace-nowrap ${getCompatibilityTextClass(f.status)}`}>
                        {humanizeStatus(f.status)}
                      </span>
                    </div>
                    <p className="text-sm text-slate-700">{f.message}</p>
                    <p className="text-xs text-slate-600">
                      <span className="font-semibold text-slate-800">Migration path:</span> {f.recommendation}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
