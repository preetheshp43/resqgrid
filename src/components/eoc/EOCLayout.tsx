import React, { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  ClipboardList,
  Compass,
  Cpu,
  LayoutDashboard,
  LogOut,
  Menu,
  Radio,
  RefreshCw,
  Settings,
  ShieldAlert,
  Truck,
  Volume2,
  VolumeX,
  Waves,
  X,
} from 'lucide-react';
import { useEOC } from '../../context/EOCContext';
import { soundManager } from '../../utils/audio';

const NAV_ITEMS = [
  { to: '/eoc', label: 'Command Dashboard', icon: LayoutDashboard, end: true },
  { to: '/eoc/incidents', label: 'Incident Management', icon: ShieldAlert },
  { to: '/eoc/iap', label: 'Incident Action Plan', icon: ClipboardList },
  { to: '/eoc/optimize', label: 'Resource Optimization', icon: Cpu },
  { to: '/eoc/gis', label: 'Tactical GIS', icon: Compass },
  { to: '/eoc/flood', label: 'Flood Intelligence', icon: Waves },
  { to: '/eoc/uav', label: 'UAV Reconnaissance', icon: Radio },
  { to: '/eoc/fleet', label: 'Resource Inventory', icon: Truck },
  { to: '/eoc/analytics', label: 'Analytics & Reports', icon: BarChart3 },
  { to: '/eoc/settings', label: 'System Settings', icon: Settings },
];

export const EOCLayout: React.FC = () => {
  const { user, logout, wsConnected, apiHealthy, refreshAll, loadingData, summary } = useEOC();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [muted, setMuted] = useState(soundManager.getMuted());

  const toggleAudio = () => {
    setMuted(soundManager.toggleMute());
  };

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col lg:flex-row">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Left Sidebar Navigation */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-50 w-64 bg-[#080d18] border-r border-slate-800/90 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-14 px-4 border-b border-slate-800/90 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
              <Activity className="w-4 h-4" />
            </div>
            <div>
              <div className="font-mono font-bold text-sm tracking-wider text-white">
                RESQ<span className="text-cyan-400">GRID</span>
              </div>
              <div className="text-[10px] font-mono text-slate-500">EOC v3.0 • ICS</div>
            </div>
          </div>
          <button
            className="lg:hidden p-1 text-slate-400 hover:text-white"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors ${
                    isActive
                      ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                      : 'text-slate-400 hover:text-slate-100 hover:bg-slate-900/70 border border-transparent'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        {/* Operator Identity Footer */}
        <div className="p-3 border-t border-slate-800/90 bg-[#070b14]/80">
          <div className="text-xs font-medium text-slate-200 truncate">{user?.full_name}</div>
          <div className="flex items-center justify-between mt-1">
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-cyan-300">
              {user?.role}
            </span>
            <button
              onClick={logout}
              className="text-[11px] font-mono text-slate-400 hover:text-rose-400 flex items-center gap-1"
              title="Sign Out"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Logout</span>
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Operational Header */}
        <header className="h-14 px-4 bg-[#080d18] border-b border-slate-800/90 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-1.5 rounded bg-slate-900 border border-slate-800 text-slate-300"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-2 text-xs font-mono">
              <span className={`w-2 h-2 rounded-full ${apiHealthy ? 'bg-emerald-400' : 'bg-rose-500'}`} />
              <span className="text-slate-300 hidden sm:inline">
                API: {apiHealthy ? 'CONNECTED' : 'DEGRADED'}
              </span>
              <span className="text-slate-700 hidden sm:inline">|</span>
              <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-cyan-400' : 'bg-amber-500'}`} />
              <span className="text-slate-400 text-[11px]">
                WS: {wsConnected ? 'LIVE' : 'POLLING'}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {summary && (
              <div className="hidden md:flex items-center gap-2 text-[11px] font-mono">
                <span className="px-2 py-1 rounded bg-rose-950/60 border border-rose-800/60 text-rose-300">
                  P1 CRITICAL: {summary.kpis.critical_incidents}
                </span>
                <span className="px-2 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300">
                  TRAPPED: {summary.kpis.trapped_persons}
                </span>
                <span className="px-2 py-1 rounded bg-amber-950/60 border border-amber-800/60 text-amber-300">
                  PENDING APPROVALS: {summary.kpis.pending_approvals}
                </span>
              </div>
            )}

            <button
              onClick={refreshAll}
              className="p-2 rounded-md bg-slate-900 border border-slate-800 text-slate-300 hover:text-cyan-400"
              title="Refresh Operational Data"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loadingData ? 'animate-spin' : ''}`} />
            </button>

            <button
              onClick={toggleAudio}
              className="p-2 rounded-md bg-slate-900 border border-slate-800 text-slate-300 hover:text-cyan-400"
              title={muted ? 'Unmute audio alerts' : 'Mute audio alerts'}
            >
              {muted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5 text-cyan-400" />}
            </button>
          </div>
        </header>

        {/* Active Section Body */}
        <main className="flex-1 p-4 sm:p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

