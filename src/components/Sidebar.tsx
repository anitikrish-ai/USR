import {
  Activity,
  Cpu,
  FolderKanban,
  Gauge,
  Hammer,
  Layers,
  Settings,
  ShieldCheck,
  X,
} from 'lucide-react';
import type { NavSection } from '../types/usr';

interface SidebarProps {
  active: NavSection;
  onSelect: (section: NavSection) => void;
  hostLabel: string;
  swiftVersion: string | null;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: typeof Activity }> = [
  { id: 'dashboard', label: 'Dashboard', icon: Activity },
  { id: 'projects', label: 'Project Manager', icon: FolderKanban },
  { id: 'compatibility', label: 'Compatibility', icon: ShieldCheck },
  { id: 'build', label: 'Build Center', icon: Hammer },
  { id: 'sdks', label: 'SDK Manager', icon: Layers },
  { id: 'performance', label: 'Performance', icon: Gauge },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function Sidebar({
  active,
  onSelect,
  hostLabel,
  swiftVersion,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const content = (
    <div className="flex h-full flex-col bg-white border-r border-slate-200">
      <div className="flex items-center justify-between px-5 h-16 border-b border-slate-200">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-slate-900 text-white">
            <Cpu className="h-4 w-4" aria-hidden="true" />
          </div>
          <span className="font-semibold text-base tracking-tight text-slate-900 whitespace-nowrap truncate">
            Universal Swift
          </span>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="lg:hidden p-2 text-slate-500 hover:text-slate-900 rounded-md focus-visible:outline-2 focus-visible:outline-blue-600"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav aria-label="Primary Workspace Navigation" className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = active === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelect(item.id);
                onCloseMobile();
              }}
              aria-current={isActive ? 'page' : undefined}
              className={`w-full flex items-center gap-3 px-3 py-2.5 text-sm rounded-md transition-colors whitespace-nowrap focus-visible:outline-2 focus-visible:outline-blue-600 ${
                isActive
                  ? 'bg-slate-900 text-white font-medium'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 font-normal'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="px-5 py-4 border-t border-slate-200 text-xs text-slate-600 space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-slate-500">Compiler</span>
          <span className="font-mono font-medium text-slate-900 tabular-nums truncate">
            {swiftVersion ? `Swift ${swiftVersion}` : 'Not installed'}
          </span>
        </div>
        <div className="flex items-center justify-between gap-2">
          <span className="text-slate-500">Host</span>
          <span className="font-mono text-slate-700 truncate">{hostLabel}</span>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:block w-60 shrink-0 h-screen sticky top-0">{content}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/40" onClick={onCloseMobile} aria-hidden="true" />
          <aside className="relative z-50 w-64 max-w-[82vw] h-full">{content}</aside>
        </div>
      )}
    </>
  );
}
