import { Download, Menu, RefreshCw } from 'lucide-react';
import type { NavSection } from '../types/usr';

interface TopBarProps {
  active: NavSection;
  refreshing: boolean;
  onRefresh: () => void;
  onOpenMobile: () => void;
}

const SECTION_LABELS: Record<NavSection, string> = {
  dashboard: 'Dashboard',
  projects: 'Project Manager',
  compatibility: 'Compatibility Analyzer',
  build: 'Build Center',
  sdks: 'SDK Manager',
  performance: 'Performance Center',
  settings: 'Settings',
};

export function TopBar({ active, refreshing, onRefresh, onOpenMobile }: TopBarProps) {
  return (
    <header className="sticky top-0 z-30 h-16 bg-white border-b border-slate-200 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-3 sm:gap-6">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobile}
          aria-label="Open navigation menu"
          className="lg:hidden p-2 -ml-1 text-slate-600 hover:text-slate-900 rounded-md focus-visible:outline-2 focus-visible:outline-blue-600"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="flex items-center gap-2 text-sm min-w-0 truncate">
          <span className="text-slate-500 whitespace-nowrap hidden sm:inline">USR Workspace</span>
          <span className="text-slate-300 hidden sm:inline" aria-hidden="true">
            /
          </span>
          <h1 className="text-slate-900 font-semibold whitespace-nowrap truncate">
            {SECTION_LABELS[active]}
          </h1>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3 shrink-0">
        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label="Refresh workspace state"
          className="inline-flex items-center gap-2 px-2.5 sm:px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-blue-600"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} aria-hidden="true" />
          <span className="hidden sm:inline">Refresh State</span>
        </button>
        <a
          href="/api/release/download"
          download="usr-release-v1.0.0.zip"
          className="inline-flex items-center gap-2 px-3 sm:px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0 focus-visible:outline-2 focus-visible:outline-blue-600"
        >
          <Download className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Release ZIP</span>
        </a>
      </div>
    </header>
  );
}
