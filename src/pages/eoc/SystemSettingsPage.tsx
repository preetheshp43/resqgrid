import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import { Activity, Shield } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { Panel, SectionHeader } from '../../components/eoc/ui';

const RBAC_MATRIX = [
  { role: 'SYSTEM_ADMIN', incidents: 'Full', optimize: 'Run + Approve', fleet: 'CRUD + Maint', audit: 'Full' },
  { role: 'INCIDENT_COMMANDER', incidents: 'Full', optimize: 'Run + Approve', fleet: 'CRUD + Maint', audit: 'Full' },
  { role: 'OPERATIONS_OFFICER', incidents: 'Create + Transition', optimize: 'Run Proposals Only', fleet: 'CRUD + Maint', audit: 'Read' },
  { role: 'FIELD_RESPONDER', incidents: 'Create + Field Status', optimize: 'Read Only', fleet: 'Update Telemetry', audit: 'Read' },
  { role: 'MEDICAL_OFFICER', incidents: 'Create + Triage Updates', optimize: 'Read Only', fleet: 'Read Only', audit: 'Read' },
  { role: 'OBSERVER', incidents: 'Read Only', optimize: 'Read Only', fleet: 'Read Only', audit: 'Read Only' },
];

export const SystemSettingsPage: React.FC = () => {
  const { user } = useEOC();
  const navigate = useNavigate();
  const [healthOut, setHealthOut] = useState<string | null>(null);

  const checkHealth = async () => {
    const res = await api.health();
    setHealthOut(`${res.status} • DB=${res.database} • v${res.version} (${res.timestamp})`);
  };

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="System Settings & Access Governance"
        subtitle="Session verification, RBAC permission matrix, database health diagnostics, and 3D presentation view toggle."
        actions={
          <button
            onClick={() => navigate('/overview')}
            className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-xs font-mono text-cyan-300 border border-slate-700"
          >
            Open 3D Overview Showcase
          </button>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel className="lg:col-span-5 p-4 space-y-3 text-xs">
          <div className="flex items-center gap-2 font-semibold text-white">
            <Shield className="w-4 h-4 text-cyan-400" />
            <span>Authenticated Operator Profile</span>
          </div>
          <div className="space-y-1.5 font-mono bg-[#080d18] p-3 rounded border border-slate-800">
            <div>Name: <span className="text-white">{user?.full_name}</span></div>
            <div>Username: <span className="text-cyan-300">{user?.username}</span></div>
            <div>Role: <span className="text-emerald-400">{user?.role}</span></div>
            <div>Badge ID: <span className="text-slate-300">{user?.badge_id || 'N/A'}</span></div>
            <div>Email: <span className="text-slate-300">{user?.email}</span></div>
          </div>

          <button
            onClick={checkHealth}
            className="px-3.5 py-2 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold flex items-center gap-1.5"
          >
            <Activity className="w-3.5 h-3.5" />
            <span>Verify Backend & Database Health</span>
          </button>
          {healthOut && (
            <div className="p-2.5 rounded bg-emerald-950/50 border border-emerald-700/60 font-mono text-[11px] text-emerald-300">
              {healthOut}
            </div>
          )}
        </Panel>

        <Panel className="lg:col-span-7 p-4">
          <h2 className="text-sm font-semibold text-white mb-3">Role-Based Access Control (RBAC) Matrix</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-800 text-[11px] font-mono text-slate-400 uppercase">
                  <th className="py-2 pr-3">Role</th>
                  <th className="py-2 pr-3">Incidents</th>
                  <th className="py-2 pr-3">Optimization / Dispatch</th>
                  <th className="py-2 pr-3">Fleet</th>
                  <th className="py-2">Audit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono text-[11px]">
                {RBAC_MATRIX.map((r) => (
                  <tr key={r.role} className={user?.role === r.role ? 'bg-cyan-950/30 text-cyan-200' : 'text-slate-300'}>
                    <td className="py-2 pr-3 font-bold">{r.role}</td>
                    <td className="py-2 pr-3">{r.incidents}</td>
                    <td className="py-2 pr-3">{r.optimize}</td>
                    <td className="py-2 pr-3">{r.fleet}</td>
                    <td className="py-2">{r.audit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </motion.div>
  );
};

