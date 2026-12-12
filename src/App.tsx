import { useCallback, useEffect, useState } from 'react';
import { BuildCenterView } from './components/BuildCenterView';
import { CompatibilityView } from './components/CompatibilityView';
import { DashboardView } from './components/DashboardView';
import { PerformanceView } from './components/PerformanceView';
import { ProjectsView } from './components/ProjectsView';
import { SdkManagerView } from './components/SdkManagerView';
import { SettingsView } from './components/SettingsView';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { usrApi } from './services/api';
import type { NavSection, UsrInfoResponse } from './types/usr';

export default function App() {
  const [activeSection, setActiveSection] = useState<NavSection>('dashboard');
  const [selectedProject, setSelectedProject] = useState<string | undefined>(undefined);
  const [info, setInfo] = useState<UsrInfoResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  const loadInfo = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const data = await usrApi.getInfo();
      setInfo(data);
    } catch (err) {
      setError((err as Error).message || 'Failed to connect to USR backend API.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadInfo(false);
  }, [loadInfo]);

  function handleNavigate(section: NavSection, project?: string) {
    if (project) setSelectedProject(project);
    setActiveSection(section);
  }

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <Sidebar
        active={activeSection}
        onSelect={(s) => setActiveSection(s)}
        hostLabel={info ? `${info.host.os} / ${info.host.architecture}` : 'Inspecting...'}
        swiftVersion={info?.toolchains[0]?.version || null}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          active={activeSection}
          refreshing={refreshing}
          onRefresh={() => void loadInfo(true)}
          onOpenMobile={() => setMobileOpen(true)}
        />

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          {loading && !info ? (
            <div className="bg-white border border-slate-200 rounded-lg p-8 space-y-4">
              <div className="h-5 w-56 bg-slate-200 rounded animate-pulse" />
              <div className="h-4 w-96 max-w-full bg-slate-100 rounded animate-pulse" />
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 pt-2">
                {[1, 2, 3, 4].map((n) => (
                  <div key={n} className="h-20 bg-slate-100 rounded animate-pulse" />
                ))}
              </div>
            </div>
          ) : error && !info ? (
            <div role="alert" className="bg-white border border-red-200 rounded-lg p-6 space-y-3">
              <h2 className="text-base font-semibold text-red-800">USR Backend Unavailable</h2>
              <p className="text-sm text-slate-700">{error}</p>
              <button
                type="button"
                onClick={() => void loadInfo(false)}
                className="px-4 py-2 text-xs font-medium text-white bg-slate-900 rounded-md hover:bg-slate-800"
              >
                Retry Connection
              </button>
            </div>
          ) : info ? (
            <>
              {activeSection === 'dashboard' && (
                <DashboardView info={info} onNavigate={handleNavigate} />
              )}
              {activeSection === 'projects' && (
                <ProjectsView
                  projects={info.projects}
                  onRefresh={() => loadInfo(true)}
                  onNavigate={handleNavigate}
                />
              )}
              {activeSection === 'compatibility' && (
                <CompatibilityView
                  projects={info.projects}
                  initialProject={selectedProject}
                />
              )}
              {activeSection === 'build' && (
                <BuildCenterView
                  projects={info.projects}
                  targets={info.targets}
                  profiles={info.optimization_profiles}
                  recentBuilds={info.recent_builds}
                  initialProject={selectedProject}
                  onRefresh={() => loadInfo(true)}
                />
              )}
              {activeSection === 'sdks' && (
                <SdkManagerView
                  sdks={info.sdks}
                  onRefresh={() => loadInfo(true)}
                />
              )}
              {activeSection === 'performance' && (
                <PerformanceView
                  projects={info.projects}
                  recentBenchmarks={info.recent_benchmarks}
                  onRefresh={() => loadInfo(true)}
                />
              )}
              {activeSection === 'settings' && (
                <SettingsView
                  config={info.config}
                  onRefresh={() => loadInfo(true)}
                />
              )}
            </>
          ) : null}
        </main>
      </div>
    </div>
  );
}
