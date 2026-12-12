import { Download, FolderPlus, PackageCheck, Upload } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { usrApi } from '../services/api';
import type { NavSection, ProjectSummary } from '../types/usr';

interface ProjectsViewProps {
  projects: ProjectSummary[];
  onRefresh: () => Promise<void>;
  onNavigate: (section: NavSection, selectedProject?: string) => void;
}

const ALL_TARGETS = ['linux', 'linux-static', 'android', 'windows', 'macos', 'ios', 'ipados', 'wasm'];

export function ProjectsView({ projects, onRefresh, onNavigate }: ProjectsViewProps) {
  const [mode, setMode] = useState<'list' | 'create' | 'import'>('list');
  const [newName, setNewName] = useState('');
  const [template, setTemplate] = useState<'executable' | 'library'>('executable');
  const [forceOverwrite, setForceOverwrite] = useState(false);

  const [importName, setImportName] = useState('');
  const [importFilename, setImportFilename] = useState('Sources/ImportedApp/main.swift');
  const [importCode, setImportCode] = useState(
    'import Foundation\n\nprint("Imported Swift module ready for USR compatibility analysis")\n'
  );
  const [importForce, setImportForce] = useState(false);

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'error'; text: string } | null>(null);
  const [editingProject, setEditingProject] = useState<string | null>(null);
  const [editTargets, setEditTargets] = useState<string[]>([]);
  const [editProfile, setEditProfile] = useState('balanced');

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!newName.trim()) {
      setFeedback({ type: 'error', text: 'Please enter a valid Swift project name.' });
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      const res = await usrApi.initProject({ name: newName.trim(), template, force: forceOverwrite });
      if (!res.ok) {
        setFeedback({ type: 'error', text: res.error || 'Failed to initialize project.' });
      } else {
        setFeedback({ type: 'ok', text: `Created Swift 6 project "${res.name}" at ${res.path}.` });
        setNewName('');
        setForceOverwrite(false);
        setMode('list');
        await onRefresh();
      }
    } catch (err) {
      setFeedback({ type: 'error', text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function handleImport(e: FormEvent) {
    e.preventDefault();
    if (!importName.trim() || !importCode.trim()) {
      setFeedback({ type: 'error', text: 'Project name and Swift source content are required.' });
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      const targetFile = importFilename.trim() || `Sources/${importName.trim()}/main.swift`;
      const res = await usrApi.importProject({
        name: importName.trim(),
        files: { [targetFile]: importCode },
        force: importForce,
      });
      if (!res.ok) {
        setFeedback({ type: 'error', text: res.error || 'Import failed.' });
      } else {
        setFeedback({
          type: 'ok',
          text: `Imported "${res.name}" safely (static files only; no imported code was executed).`,
        });
        setImportName('');
        setImportForce(false);
        setMode('list');
        await onRefresh();
      }
    } catch (err) {
      setFeedback({ type: 'error', text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function handleResolveDeps(projectPath: string, name: string) {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await usrApi.resolveDependencies(projectPath);
      setFeedback({
        type: res.ok ? 'ok' : 'error',
        text: res.ok
          ? `Resolved SwiftPM dependencies for "${name}" in ${res.duration_ms} ms.`
          : res.error || res.stderr || 'Dependency resolution failed.',
      });
      await onRefresh();
    } catch (err) {
      setFeedback({ type: 'error', text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  function startEdit(p: ProjectSummary) {
    setEditingProject(p.path);
    setEditTargets(p.configured_targets);
    setEditProfile(p.default_profile || 'balanced');
  }

  async function saveEdit(projectPath: string) {
    setBusy(true);
    setFeedback(null);
    try {
      await usrApi.updateProjectConfig({
        project: projectPath,
        targets: editTargets,
        default_profile: editProfile,
      });
      setEditingProject(null);
      setFeedback({ type: 'ok', text: 'Saved project target configuration to usr.json.' });
      await onRefresh();
    } catch (err) {
      setFeedback({ type: 'error', text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  function toggleTarget(t: string) {
    setEditTargets((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Swift Projects & Adapters</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Initialize new Swift 6 packages, import existing Swift sources safely, configure targets, and resolve SPM dependencies.
          </p>
        </div>
        <div className="flex items-center gap-1 p-1 bg-slate-200/70 rounded-lg">
          <button
            type="button"
            onClick={() => setMode('list')}
            className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
              mode === 'list' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            All Projects ({projects.length})
          </button>
          <button
            type="button"
            onClick={() => setMode('create')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
              mode === 'create' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <FolderPlus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>New Project</span>
          </button>
          <button
            type="button"
            onClick={() => setMode('import')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
              mode === 'import' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Upload className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Import Swift</span>
          </button>
        </div>
      </div>

      {feedback && (
        <div
          role="status"
          className={`px-4 py-3 text-sm rounded-md border ${
            feedback.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-red-50 border-red-200 text-red-900'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {mode === 'create' && (
        <form onSubmit={handleCreate} className="bg-white border border-slate-200 rounded-lg p-6 max-w-2xl space-y-5">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Initialize New Swift 6 Project</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Executes <code className="font-mono">usr init &lt;Name&gt;</code> with cross-platform conditional guards and XCTest scaffolding.
            </p>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="new-project-name" className="block text-sm font-medium text-slate-800">
              Project Name
            </label>
            <input
              id="new-project-name"
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="e.g. PortableAnalytics"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600"
              required
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="new-project-template" className="block text-sm font-medium text-slate-800">
              Package Template
            </label>
            <select
              id="new-project-template"
              value={template}
              onChange={(e) => setTemplate(e.target.value as 'executable' | 'library')}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-blue-600"
            >
              <option value="executable">Executable Application (main.swift + XCTest)</option>
              <option value="library">Portable Shared Library (Library.swift + XCTest)</option>
            </select>
          </div>

          <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={forceOverwrite}
              onChange={(e) => setForceOverwrite(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-700"
            />
            <span>Confirm overwrite if a project with this name already exists</span>
          </label>

          <div className="flex items-center gap-3 pt-2">
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 disabled:opacity-60"
            >
              {busy ? 'Initializing...' : 'Create Swift Project'}
            </button>
            <button
              type="button"
              onClick={() => setMode('list')}
              className="px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {mode === 'import' && (
        <form onSubmit={handleImport} className="bg-white border border-slate-200 rounded-lg p-6 max-w-3xl space-y-5">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Import Swift Source Project</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Files are confined inside <code className="font-mono">projects/</code> and never executed automatically on import.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label htmlFor="import-project-name" className="block text-sm font-medium text-slate-800">
                Project Name
              </label>
              <input
                id="import-project-name"
                type="text"
                value={importName}
                onChange={(e) => {
                  setImportName(e.target.value);
                  if (e.target.value.trim()) {
                    setImportFilename(`Sources/${e.target.value.trim()}/main.swift`);
                  }
                }}
                placeholder="e.g. ImportedApp"
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600"
                required
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="import-relative-file" className="block text-sm font-medium text-slate-800">
                Relative Source Path
              </label>
              <input
                id="import-relative-file"
                type="text"
                value={importFilename}
                onChange={(e) => setImportFilename(e.target.value)}
                className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="import-swift-code" className="block text-sm font-medium text-slate-800">
              Swift Source Code
            </label>
            <textarea
              id="import-swift-code"
              rows={8}
              value={importCode}
              onChange={(e) => setImportCode(e.target.value)}
              className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600"
              required
            />
          </div>

          <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={importForce}
              onChange={(e) => setImportForce(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-700"
            />
            <span>Confirm overwrite if project exists</span>
          </label>

          <div className="flex items-center gap-3 pt-2">
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 disabled:opacity-60"
            >
              {busy ? 'Importing...' : 'Import Safely'}
            </button>
            <button
              type="button"
              onClick={() => setMode('list')}
              className="px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {mode === 'list' && (
        <div className="bg-white border border-slate-200 rounded-lg divide-y divide-slate-200">
          {projects.map((p) => {
            const isEditing = editingProject === p.path;
            return (
              <div key={p.path} className="p-5 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-slate-900">{p.name}</h3>
                      <span className="text-xs text-slate-500">
                        {p.category} · Swift tools {p.swift_tools_version} · {p.swift_file_count} Swift file(s)
                      </span>
                    </div>
                    <p className="text-xs font-mono text-slate-500">{p.relative_path}</p>
                    {p.description && <p className="text-sm text-slate-600 max-w-3xl">{p.description}</p>}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => onNavigate('compatibility', p.name)}
                      className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 whitespace-nowrap"
                    >
                      Analyze
                    </button>
                    <button
                      type="button"
                      onClick={() => onNavigate('build', p.name)}
                      className="px-3 py-1.5 text-xs font-medium text-white bg-slate-900 rounded-md hover:bg-slate-800 whitespace-nowrap"
                    >
                      Build
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleResolveDeps(p.path, p.name)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 whitespace-nowrap disabled:opacity-60"
                    >
                      <PackageCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Resolve Deps</span>
                    </button>
                    <a
                      href={`/api/projects/export?project=${encodeURIComponent(p.path)}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 whitespace-nowrap"
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Export ZIP</span>
                    </a>
                    <button
                      type="button"
                      onClick={() => (isEditing ? setEditingProject(null) : startEdit(p))}
                      className="px-3 py-1.5 text-xs font-medium text-blue-700 hover:text-blue-900 whitespace-nowrap"
                    >
                      {isEditing ? 'Close Config' : 'Configure Targets'}
                    </button>
                  </div>
                </div>

                <div className="text-xs text-slate-600 flex flex-wrap gap-x-4 gap-y-1">
                  <span>
                    Targets: <span className="font-mono text-slate-800">{p.configured_targets.join(', ')}</span>
                  </span>
                  <span>
                    Default profile: <span className="font-mono text-slate-800">{p.default_profile}</span>
                  </span>
                  <span>
                    Dependencies:{' '}
                    <span className="font-mono text-slate-800">
                      {p.dependencies.length > 0
                        ? p.dependencies.map((d) => `${d.identity} (${d.kind})`).join(', ')
                        : 'Standard library & Foundation only'}
                    </span>
                  </span>
                </div>

                {isEditing && (
                  <div className="pt-4 border-t border-slate-200 space-y-4">
                    <div>
                      <p className="text-xs font-medium text-slate-800 mb-2">Enabled Targets</p>
                      <div className="flex flex-wrap gap-3">
                        {ALL_TARGETS.map((t) => (
                          <label key={t} className="inline-flex items-center gap-1.5 text-xs font-mono text-slate-700 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={editTargets.includes(t)}
                              onChange={() => toggleTarget(t)}
                              className="h-3.5 w-3.5 rounded border-slate-300 text-blue-700"
                            />
                            <span>{t}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-4">
                      <div className="flex items-center gap-2">
                        <label htmlFor={`profile-${p.directory_name}`} className="text-xs font-medium text-slate-800">
                          Default Profile:
                        </label>
                        <select
                          id={`profile-${p.directory_name}`}
                          value={editProfile}
                          onChange={(e) => setEditProfile(e.target.value)}
                          className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-md bg-white"
                        >
                          <option value="dev">dev</option>
                          <option value="balanced">balanced</option>
                          <option value="release">release</option>
                          <option value="size">size</option>
                          <option value="perf">perf</option>
                        </select>
                      </div>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => saveEdit(p.path)}
                        className="px-3.5 py-1.5 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800"
                      >
                        Save Configuration
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
