import { DownloadCloud } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { usrApi } from '../services/api';
import type { SdkStatusReport } from '../types/usr';

interface SdkManagerViewProps {
  sdks: SdkStatusReport;
  onRefresh: () => Promise<void>;
}

export function SdkManagerView({ sdks, onRefresh }: SdkManagerViewProps) {
  const [sdkInput, setSdkInput] = useState('');
  const [checksumInput, setChecksumInput] = useState('');
  const [installingId, setInstallingId] = useState<string | null>(null);
  const [installFeedback, setInstallFeedback] = useState<{ type: 'ok' | 'error'; text: string } | null>(null);

  async function runInstall(sdkId: string, checksum?: string) {
    setInstallingId(sdkId);
    setInstallFeedback(null);
    try {
      const res = await usrApi.installSdk({ sdk_id: sdkId, checksum });
      if (res.ok) {
        setInstallFeedback({
          type: 'ok',
          text: `Installed and verified SDK "${sdkId}" (SHA-256: ${res.verified_sha256 || 'verified'}).`,
        });
        await onRefresh();
      } else {
        setInstallFeedback({
          type: 'error',
          text: res.error || res.stderr || 'SDK installation failed.',
        });
      }
    } catch (err) {
      setInstallFeedback({ type: 'error', text: (err as Error).message });
    } finally {
      setInstallingId(null);
    }
  }

  function handleCustomInstall(e: FormEvent) {
    e.preventDefault();
    if (!sdkInput.trim()) {
      setInstallFeedback({ type: 'error', text: 'Enter an official catalog ID or HTTPS artifact bundle URL.' });
      return;
    }
    void runInstall(sdkInput.trim(), checksumInput.trim() || undefined);
  }

  return (
    <div className="space-y-6">
      {/* Live Detected SDKs */}
      <section className="bg-white border border-slate-200 rounded-lg">
        <div className="px-5 py-4 border-b border-slate-200">
          <h2 className="text-base font-semibold text-slate-900">Detected Local SDKs & Runtimes</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Queried directly from <code className="font-mono">swift sdk list</code>, environment paths, and platform tools.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 divide-y md:divide-y-0 md:divide-x divide-slate-200 text-xs">
          <div className="p-5 space-y-1">
            <p className="text-slate-500">Swift SDK Bundles</p>
            <p className="text-sm font-semibold text-slate-900 font-mono tabular-nums">
              {sdks.installed_swift_sdks.length} Installed
            </p>
            <p className="text-slate-600 font-mono break-all">
              {sdks.installed_swift_sdks.length > 0
                ? sdks.installed_swift_sdks.join(', ')
                : sdks.swift_sdk_error || 'No cross-compilation bundles installed'}
            </p>
          </div>
          <div className="p-5 space-y-1">
            <p className="text-slate-500">Android NDK</p>
            <p className="text-sm font-semibold text-slate-900">
              {sdks.android_ndk.installed ? `NDK ${sdks.android_ndk.version}` : 'Not Detected'}
            </p>
            <p className="text-slate-600 font-mono break-all">
              {sdks.android_ndk.path || 'Set ANDROID_NDK_HOME or configure in Settings'}
            </p>
          </div>
          <div className="p-5 space-y-1">
            <p className="text-slate-500">Apple Xcode SDKs</p>
            <p className="text-sm font-semibold text-slate-900">
              {sdks.apple_sdks.length > 0 ? `${sdks.apple_sdks.length} Detected` : 'Not Available on Linux'}
            </p>
            <p className="text-slate-600">
              {sdks.apple_sdks.length > 0
                ? sdks.apple_sdks.map((a) => `${a.id} ${a.version}`).join(', ')
                : 'Requires macOS host with Xcode'}
            </p>
          </div>
          <div className="p-5 space-y-1">
            <p className="text-slate-500">Windows SDK / WASI Runtime</p>
            <p className="text-sm font-semibold text-slate-900">
              {sdks.windows_sdk.installed ? 'WinSDK Ready' : 'WinSDK Not Detected'}
            </p>
            <p className="text-slate-600">
              WASI:{' '}
              {sdks.wasi_runtimes.length > 0
                ? sdks.wasi_runtimes.map((w) => w.name).join(', ')
                : 'No wasmtime/wasmer/wasmkit found'}
            </p>
          </div>
        </div>
      </section>

      {installFeedback && (
        <div
          role="status"
          className={`px-4 py-3 text-sm rounded-md border ${
            installFeedback.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-red-50 border-red-200 text-red-900'
          }`}
        >
          {installFeedback.text}
        </div>
      )}

      {/* Official SDK Catalog */}
      <section className="bg-white border border-slate-200 rounded-lg">
        <div className="px-5 py-4 border-b border-slate-200">
          <h3 className="text-base font-semibold text-slate-900">Official Upstream SDK Catalog</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            All automated downloads validate HTTPS host allowlists and SHA-256 digests prior to invoking{' '}
            <code className="font-mono">swift sdk install</code>.
          </p>
        </div>
        <div className="divide-y divide-slate-100">
          {sdks.catalog.map((entry) => {
            const isAutoInstallable = entry.install_method === 'swift-sdk';
            return (
              <div key={entry.id} className="p-5 flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1 max-w-3xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{entry.name}</span>
                    <span className="text-xs font-mono text-slate-500">
                      {entry.id} · Swift {entry.swift_version} · {entry.architectures.join(', ')}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">{entry.notes}</p>
                  <p className="text-xs font-mono text-slate-500 break-all">
                    Source: {entry.url} · License: {entry.license}
                  </p>
                </div>
                <div className="shrink-0">
                  {isAutoInstallable ? (
                    <button
                      type="button"
                      disabled={installingId !== null || !sdks.swift_toolchain_installed}
                      onClick={() => runInstall(entry.id, entry.checksum_sha256)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 whitespace-nowrap disabled:opacity-60"
                    >
                      <DownloadCloud className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{installingId === entry.id ? 'Verifying & Installing...' : 'Install Verified SDK'}</span>
                    </button>
                  ) : (
                    <span className="text-xs font-medium text-slate-500 whitespace-nowrap">
                      {entry.install_method === 'apple-xcode-only'
                        ? 'macOS / Xcode Only'
                        : entry.install_method === 'host-installer'
                          ? 'Windows Host Required'
                          : 'Supply Bundle URL + SHA-256 Below'}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Custom Verified Bundle Install */}
      <form onSubmit={handleCustomInstall} className="bg-white border border-slate-200 rounded-lg p-6 space-y-4">
        <div>
          <h3 className="text-base font-semibold text-slate-900">Install Verified Artifact Bundle by URL</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Allowed hosts: <code className="font-mono">download.swift.org</code>, <code className="font-mono">github.com</code>. Mandatory SHA-256 verification enforced.
          </p>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="space-y-1">
            <label htmlFor="custom-sdk-url" className="block text-xs font-medium text-slate-700">
              Official SDK Bundle URL or Catalog ID
            </label>
            <input
              id="custom-sdk-url"
              type="text"
              value={sdkInput}
              onChange={(e) => setSdkInput(e.target.value)}
              placeholder="https://download.swift.org/..."
              className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md"
              required
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="custom-sdk-sha" className="block text-xs font-medium text-slate-700">
              Expected SHA-256 Checksum (64 hex chars)
            </label>
            <input
              id="custom-sdk-sha"
              type="text"
              value={checksumInput}
              onChange={(e) => setChecksumInput(e.target.value)}
              placeholder="64-character lowercase SHA-256 digest"
              className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-md"
              required
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={installingId !== null}
          className="px-4 py-2 text-xs font-medium text-white bg-slate-900 rounded-md hover:bg-slate-800 disabled:opacity-60"
        >
          {installingId ? 'Verifying Checksum...' : 'Download, Verify & Install'}
        </button>
      </form>
    </div>
  );
}
