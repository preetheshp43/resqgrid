import React from 'react';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Clock } from 'lucide-react';
import { useEOC } from '../../context/EOCContext';
import { LiveGISMap } from '../../components/eoc/LiveGISMap';
import { Panel, PriorityBadge, SectionHeader, StatTile, StatusBadge } from '../../components/eoc/ui';

export const CommandDashboardPage: React.FC = () => {
  const { summary, incidents, resources, stations, hazards, apiHealthy, wsConnected } = useEOC();
  const navigate = useNavigate();

  const kpis = summary?.kpis || {
    active_incidents: 0,
    critical_incidents: 0,
    trapped_persons: 0,
    confirmed_extractions: 0,
    available_units: 0,
    dispatched_units: 0,
    total_units: 0,
    pending_approvals: 0,
  };

  const prioDist = summary?.priority_distribution || {};
  const totalActivePrio = Math.max(1, Object.values(prioDist).reduce((a, b) => a + b, 0));

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Command Dashboard"
        subtitle="Unified Emergency Operations overview backed by persistent FastAPI relational state."
        actions={
          <button
            onClick={() => navigate('/eoc/optimize')}
            className="px-3 py-1.5 rounded-md bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-medium flex items-center gap-1.5"
          >
            <span>Open Optimization Engine</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        }
      />

      {/* Top 7 Required Operational KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-7 gap-3 mb-5">
        <StatTile label="Active Incidents" value={kpis.active_incidents} sublabel="Non-resolved" accent="cyan" />
        <StatTile label="Critical (P1)" value={kpis.critical_incidents} sublabel="Immediate jeopardy" accent="red" />
        <StatTile label="Trapped Persons" value={kpis.trapped_persons} sublabel="Pending extraction" accent="red" />
        <StatTile label="Confirmed Rescues" value={kpis.confirmed_extractions} sublabel="Accounted safe" accent="emerald" />
        <StatTile label="Available Units" value={kpis.available_units} sublabel={`of ${kpis.total_units} total`} accent="emerald" />
        <StatTile label="Dispatched Units" value={kpis.dispatched_units} sublabel="Assigned / field" accent="amber" />
        <StatTile
          label="System Health"
          value={apiHealthy ? 'HEALTHY' : 'DEGRADED'}
          sublabel={wsConnected ? 'WS Live Sync' : 'HTTP Polling'}
          accent={apiHealthy ? 'emerald' : 'red'}
        />
      </div>

      {/* Main Operational Split: Map + Priority & Timeline */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Live Operational Map */}
        <Panel className="xl:col-span-8 p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-slate-200">Live Operational GIS Map</h2>
            <button
              onClick={() => navigate('/eoc/gis')}
              className="text-xs font-mono text-cyan-400 hover:underline"
            >
              Open Full GIS & Route Solver →
            </button>
          </div>
          <LiveGISMap
            incidents={incidents}
            resources={resources}
            stations={stations}
            hazards={hazards}
            heightClass="h-[430px]"
          />
        </Panel>

        {/* Right Stack: Priority Distribution + Activity Timeline */}
        <div className="xl:col-span-4 flex flex-col gap-4">
          {/* Incident Priority Distribution */}
          <Panel className="p-4">
            <h2 className="text-sm font-semibold text-slate-200 mb-3">Active Priority Distribution</h2>
            <div className="space-y-2.5">
              {(['P1_CRITICAL', 'P2_HIGH', 'P3_MODERATE', 'P4_LOW'] as const).map((prio) => {
                const count = prioDist[prio] || 0;
                const pct = Math.round((count / totalActivePrio) * 100);
                const barCls =
                  prio === 'P1_CRITICAL'
                    ? 'bg-rose-500'
                    : prio === 'P2_HIGH'
                    ? 'bg-amber-500'
                    : prio === 'P3_MODERATE'
                    ? 'bg-cyan-500'
                    : 'bg-slate-500';
                return (
                  <div key={prio}>
                    <div className="flex items-center justify-between text-xs mb-1">
                      <PriorityBadge priority={prio} />
                      <span className="font-mono text-slate-300">{count} ({pct}%)</span>
                    </div>
                    <div className="h-1.5 w-full rounded bg-slate-900 overflow-hidden">
                      <div className={`h-full ${barCls}`} style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </Panel>

          {/* Recent Activity Timeline */}
          <Panel className="p-4 flex-1 flex flex-col">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-slate-200">Recent Activity Timeline</h2>
              <Clock className="w-3.5 h-3.5 text-slate-500" />
            </div>
            <div className="space-y-2.5 max-h-[250px] overflow-y-auto pr-1">
              {(summary?.recent_timeline || []).map((ev) => (
                <div key={ev.id} className="p-2.5 rounded bg-[#080d18] border border-slate-800/80 text-xs">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-mono text-cyan-400 font-semibold">{ev.incident_id}</span>
                    <StatusBadge status={ev.to_status} />
                  </div>
                  <p className="text-slate-300 leading-snug">{ev.note}</p>
                  <div className="text-[10px] font-mono text-slate-500 mt-1">
                    {ev.actor_name} • {new Date(ev.created_at).toLocaleTimeString()}
                  </div>
                </div>
              ))}
              {(!summary?.recent_timeline || summary.recent_timeline.length === 0) && (
                <div className="text-xs text-slate-500 py-4 text-center">No recent events logged.</div>
              )}
            </div>
          </Panel>
        </div>
      </div>
    </motion.div>
  );
};

