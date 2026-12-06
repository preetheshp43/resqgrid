import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { ShieldCheck } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { Panel, SectionHeader } from '../../components/eoc/ui';

export const AnalyticsReportsPage: React.FC = () => {
  const { summary } = useEOC();
  const [auditEvents, setAuditEvents] = useState<
    { id: number; event_type: string; entity_type: string; entity_id: string; actor_username: string; actor_role: string; summary: string; sha256_digest: string; created_at: string }[]
  >([]);

  useEffect(() => {
    api.auditLog(60).then((res) => setAuditEvents(res.events));
  }, []);

  const catDist = summary?.category_distribution || {};
  const statusDist = summary?.status_distribution || {};

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Operational Analytics & Cryptographic Audit Ledger"
        subtitle="Incident distributions across categories & lifecycle stages alongside SHA-256 chained audit records."
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-5">
        <Panel className="p-4">
          <h2 className="text-sm font-semibold text-white mb-3">Incidents by Disaster Category</h2>
          <div className="space-y-2 text-xs">
            {Object.entries(catDist).map(([k, v]) => (
              <div key={k} className="flex items-center justify-between p-2 rounded bg-[#080d18] border border-slate-800 font-mono">
                <span className="uppercase text-slate-300">{k}</span>
                <span className="text-cyan-400 font-bold">{v}</span>
              </div>
            ))}
          </div>
        </Panel>

        <Panel className="p-4">
          <h2 className="text-sm font-semibold text-white mb-3">Incidents by Lifecycle Stage</h2>
          <div className="space-y-2 text-xs">
            {Object.entries(statusDist).map(([k, v]) => (
              <div key={k} className="flex items-center justify-between p-2 rounded bg-[#080d18] border border-slate-800 font-mono">
                <span className="text-slate-300">{k}</span>
                <span className="text-emerald-400 font-bold">{v}</span>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <Panel className="p-4">
        <div className="flex items-center gap-2 mb-3">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-white">Tamper-Evident SHA-256 Audit Log ({auditEvents.length})</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-800 text-[11px] font-mono text-slate-400 uppercase">
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Event</th>
                <th className="py-2 pr-3">Actor / Role</th>
                <th className="py-2 pr-3">Summary</th>
                <th className="py-2">SHA-256 Digest</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {auditEvents.map((ev) => (
                <tr key={ev.id} className="text-slate-300">
                  <td className="py-2 pr-3 font-mono text-[11px] whitespace-nowrap">{new Date(ev.created_at).toLocaleString()}</td>
                  <td className="py-2 pr-3 font-mono text-[11px] text-cyan-300">{ev.event_type}</td>
                  <td className="py-2 pr-3 font-mono text-[11px]">{ev.actor_username} ({ev.actor_role})</td>
                  <td className="py-2 pr-3">{ev.summary}</td>
                  <td className="py-2 font-mono text-[10px] text-emerald-400">{ev.sha256_digest.slice(0, 20)}...</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </motion.div>
  );
};

