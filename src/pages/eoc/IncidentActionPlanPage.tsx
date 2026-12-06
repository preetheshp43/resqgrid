import React from 'react';
import { motion } from 'framer-motion';
import { ShieldCheck } from 'lucide-react';
import { useEOC } from '../../context/EOCContext';
import { Panel, PriorityBadge, SectionHeader, StatusBadge } from '../../components/eoc/ui';

export const IncidentActionPlanPage: React.FC = () => {
  const { incidents, assignments } = useEOC();
  const active = incidents.filter((i) => i.status !== 'CLOSED');

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Incident Action Plan (ICS-201 / ICS-204)"
        subtitle="Operational tactical objectives, required resource capabilities, and signed commander dispatch orders."
      />

      <div className="space-y-4">
        {active.map((inc) => {
          const incAssignments = assignments.filter((a) => a.incident_id === inc.id && a.status !== 'CANCELLED');
          return (
            <Panel key={inc.id} className="p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-800">
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-xs font-bold text-cyan-400">{inc.id}</span>
                  <h3 className="text-sm font-bold text-white">{inc.title}</h3>
                </div>
                <div className="flex items-center gap-2">
                  <PriorityBadge priority={inc.priority} />
                  <StatusBadge status={inc.status} />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-3 text-xs">
                <div>
                  <div className="text-[11px] font-mono uppercase text-slate-500 mb-1.5">Recommended Actions</div>
                  <ul className="space-y-1 text-slate-300">
                    {inc.recommended_actions.map((act, i) => (
                      <li key={i}>• {act}</li>
                    ))}
                  </ul>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {inc.required_resource_types.map((rt) => (
                      <span key={rt} className="px-2 py-0.5 rounded bg-slate-900 border border-slate-800 font-mono text-[10px] text-cyan-300">
                        req: {rt}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="md:col-span-2">
                  <div className="text-[11px] font-mono uppercase text-slate-500 mb-1.5">ICS-204 Unit Assignments</div>
                  {incAssignments.length === 0 ? (
                    <div className="p-3 rounded bg-[#080d18] border border-slate-800 text-slate-500 font-mono text-xs">
                      No units currently assigned or proposed. Run Resource Optimization to generate matches.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {incAssignments.map((a) => (
                        <div key={a.id} className="p-2.5 rounded bg-[#080d18] border border-slate-800 flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <div className="font-semibold text-slate-100">
                              {a.resource_name || a.resource_id} <span className="font-mono text-cyan-400">({a.resource_id})</span>
                            </div>
                            <div className="text-[11px] text-slate-400 mt-0.5">
                              ETA: {a.estimated_eta_mins}m • Dist: {a.distance_km} km • Cost: {a.cost_score}
                            </div>
                            {a.audit_signature && (
                              <div className="text-[10px] font-mono text-emerald-400 flex items-center gap-1 mt-1">
                                <ShieldCheck className="w-3 h-3" />
                                <span>SHA-256: {a.audit_signature.slice(0, 24)}... ({a.approved_by_name})</span>
                              </div>
                            )}
                          </div>
                          <StatusBadge status={a.status} />
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </Panel>
          );
        })}
      </div>
    </motion.div>
  );
};

