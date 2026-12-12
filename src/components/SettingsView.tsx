import { Save } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { usrApi } from '../services/api';
import type { UsrConfig } from '../types/usr';

interface SettingsViewProps {
  config: UsrConfig;
  onRefresh: () => Promise<void>;
}

export function SettingsView({ config, onRefresh }: SettingsViewProps) {
  const [form, setForm] = useState<UsrConfig>(config);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState<{ type: 'ok' | 'error'; text: string } | null>(null);

  useEffect(() => {
    setForm(config);
  }, [config]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setStatus(null);
    try {
      await usrApi.updateSettings(form);
      setStatus({ type: 'ok', text: 'Saved USR configuration to .usr/config.json.' });
      await onRefresh();
    } catch (err) {
      setStatus({ type: 'error', text: (err as Error).message });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="bg-white border border-slate-200 rounded-lg p-6 max-w-3xl space-y-6">
      <div>
        <h2 className="text-base font-semibold text-slate-900">Toolchain & Workspace Settings</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Persisted directly in <code className="font-mono">.usr/config.json</code> and shared by both the standalone{' '}
          <code className="font-mono">usr</code> CLI and this developer interface.
        </p>
      </div>

      {status && (
        <div
          role="status"
          className={`px-4 py-3 text-sm rounded-md border ${
            status.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-red-50 border-red-200 text-red-900'
          }`}
        >
          {status.text}
        </div>
      )}

      <div className="space-y-4">
        <div className="space-y-1">
          <label htmlFor="cfg-swift-path" className="block text-xs font-medium text-slate-700">
            Preferred Swift Toolchain Path (optional override)
          </label>
          <input
            id="cfg-swift-path"
            type="text"
            value={form.preferred_swift_path}
            onChange={(e) => setForm({ ...form, preferred_swift_path: e.target.value })}
            placeholder="Auto-discover from PATH and /opt/swift*"
            className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md"
          />
        </div>

        <div className="space-y-1">
          <label htmlFor="cfg-cache-dir" className="block text-xs font-medium text-slate-700">
            Build & SwiftPM Cache Directory
          </label>
          <input
            id="cfg-cache-dir"
            type="text"
            value={form.build_cache_dir}
            onChange={(e) => setForm({ ...form, build_cache_dir: e.target.value })}
            className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1">
            <label htmlFor="cfg-ndk-path" className="block text-xs font-medium text-slate-700">
              Android NDK Location
            </label>
            <input
              id="cfg-ndk-path"
              type="text"
              value={form.sdk_locations.android_ndk}
              onChange={(e) =>
                setForm({
                  ...form,
                  sdk_locations: { ...form.sdk_locations, android_ndk: e.target.value },
                })
              }
              placeholder="/opt/android-ndk-r27d"
              className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="cfg-win-sdk" className="block text-xs font-medium text-slate-700">
              Windows SDK Location
            </label>
            <input
              id="cfg-win-sdk"
              type="text"
              value={form.sdk_locations.windows_sdk}
              onChange={(e) =>
                setForm({
                  ...form,
                  sdk_locations: { ...form.sdk_locations, windows_sdk: e.target.value },
                })
              }
              placeholder="Windows host SDK path"
              className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-slate-100">
          <div className="space-y-1">
            <label htmlFor="cfg-opt-profile" className="block text-xs font-medium text-slate-700">
              Default Optimization Profile
            </label>
            <select
              id="cfg-opt-profile"
              value={form.default_optimization_profile}
              onChange={(e) => setForm({ ...form, default_optimization_profile: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
            >
              <option value="dev">Development (dev)</option>
              <option value="balanced">Balanced (balanced)</option>
              <option value="release">Release (release)</option>
              <option value="size">Size Optimized (size)</option>
              <option value="perf">Performance Optimized (perf)</option>
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="cfg-verbosity" className="block text-xs font-medium text-slate-700">
              Diagnostic Verbosity
            </label>
            <select
              id="cfg-verbosity"
              value={form.diagnostic_verbosity}
              onChange={(e) => setForm({ ...form, diagnostic_verbosity: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
            >
              <option value="compact">Compact</option>
              <option value="standard">Standard</option>
              <option value="verbose">Verbose</option>
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="cfg-jobs" className="block text-xs font-medium text-slate-700">
              Parallel Build Jobs (-j)
            </label>
            <input
              id="cfg-jobs"
              type="number"
              min={1}
              max={64}
              value={form.parallel_jobs}
              onChange={(e) => setForm({ ...form, parallel_jobs: Number(e.target.value) || 2 })}
              className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-md tabular-nums"
            />
          </div>
        </div>

        <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer pt-1">
          <input
            type="checkbox"
            checked={form.auto_strip_size_profile}
            onChange={(e) => setForm({ ...form, auto_strip_size_profile: e.target.checked })}
            className="h-4 w-4 rounded border-slate-300 text-blue-700"
          />
          <span>Strip unneeded ELF symbols automatically in Size Optimized builds</span>
        </label>
      </div>

      <div className="pt-2">
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 disabled:opacity-60"
        >
          <Save className="h-4 w-4" aria-hidden="true" />
          <span>{saving ? 'Saving...' : 'Save Settings'}</span>
        </button>
      </div>
    </form>
  );
}
