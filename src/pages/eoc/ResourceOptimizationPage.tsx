import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, CheckCircle2, Cpu, ShieldCheck, XCircle } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { OptimizationRunResult } from '../../types/eoc';
import { Panel, PriorityBadge, SectionHeader, StatusBadge } from '../../components/eoc/ui';
import { soundManager } from '../../utils/audio';

export const ResourceOptimizationPage: React.FC = () => {
  const { incidents, resources, assignments, user, refreshAll } = useEOC();
  const [optOutput, setOptOutput] = useState<OptimizationRunResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  // Manual Proposal state
  const [manualInc, setManualInc] = useState(incidents[0]?.id || '');
  const [manualRes, setManualRes] = useState(resources.find((r) => r.status === 'AVAILABLE')?.id || '');
  const [manualNote, setManualNote] = useState('');

  const canOptimize = user && ['SYSTEM_ADMIN', 'INCIDENT_COMMANDER', 'OPERATIONS_OFFICER'].includes(user.role);
  const canApprove = user && ['SYSTEM_ADMIN', 'INCIDENT_COMMANDER'].includes(user.role);

  const proposedAssignments = assignments.filter((a) => a.status === 'PROPOSED');
  const activeAssignments = assignments.filter((a) => a.status === 'ACTIVE');

  const handleRunHungarian = async () => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await api.runOptimization();
      setOptOutput(res);
      soundManager.playTelemetrySweep();
      await refreshAll();
      setMsg(res.summary);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Optimization failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleDecide = async (asnId: string, decision: 'APPROVE' | 'REJECT') => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const updated = await api.decideAssignment(
        asnId,
        decision,
        decision === 'APPROVE' ? 'Commander authorized via Optimization Console' : 'Rejected by Command'
      );
      if (decision === 'APPROVE') soundManager.playApprovedChime();
      await refreshAll();
      setMsg(`Assignment ${updated.id} -> ${updated.status}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Decision failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleManualPropose = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const created = await api.proposeManualAssignment(manualInc, manualRes, manualNote);
      setManualNote('');
      await refreshAll();
      setMsg(`Created manual proposal ${created.id} awaiting Commander authorization.`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Manual assignment rejected.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Combinatorial Resource Optimization (Hungarian Solver)"
        subtitle="Kuhn-Munkres bipartite optimization checking category compatibility, readiness, fuel reserves, flood access, and double-allocation prevention."
        actions={
          canOptimize && (
            <button
              disabled={busy}
              onClick={handleRunHungarian}
              className="px-4 py-2 rounded-md bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white text-xs font-semibold flex items-center gap-2"
            >
              <Cpu className="w-4 h-4" />
              <span>{busy ? 'Solving...' : 'Run Hungarian Optimization'}</span>
            </button>
          )
        }
      />

      {err && <div className="mb-4 p-3 rounded bg-rose-950/60 border border-rose-700/60 text-xs text-rose-200">{err}</div>}
      {msg && <div className="mb-4 p-3 rounded bg-emerald-950/60 border border-emerald-700/60 text-xs text-emerald-200">{msg}</div>}

      {/* Unassigned Diagnostic Warnings */}
      {optOutput && optOutput.unassigned_incidents.length > 0 && (
        <Panel className="p-4 mb-4 border-amber-700/60 bg-amber-950/15">
          <div className="flex items-center gap-2 text-xs font-semibold text-amber-300 mb-2">
            <AlertTriangle className="w-4 h-4" />
            <span>Unassigned Incidents ({optOutput.unassigned_incidents.length}) — No Suitable Available Asset</span>
          </div>
          <div className="space-y-1.5 text-xs">
            {optOutput.unassigned_incidents.map((u) => (
              <div key={u.incident_id} className="p-2 rounded bg-[#080d18] border border-slate-800 flex flex-wrap justify-between gap-2">
                <div>
                  <span className="font-mono text-amber-300 font-bold">{u.incident_id}</span> — {u.title}
                </div>
                <span className="text-slate-400">{u.reason}</span>
              </div>
            ))}
          </div>
        </Panel>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Pending Approval Queue */}
        <Panel className="lg:col-span-7 p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-white">Proposed Assignments Awaiting Commander Sign-Off ({proposedAssignments.length})</h2>
            {!canApprove && (
              <span className="text-[10px] font-mono text-amber-300">Command Approval requires INCIDENT_COMMANDER</span>
            )}
          </div>

          <div className="space-y-3">
            {proposedAssignments.length === 0 ? (
              <div className="text-xs text-slate-500 py-8 text-center">
                No pending proposals. Click "Run Hungarian Optimization" or create a manual proposal.
              </div>
            ) : (
              proposedAssignments.map((asn) => {
                const inc = incidents.find((i) => i.id === asn.incident_id);
                return (
                  <div key={asn.id} className="p-3.5 rounded-md bg-[#080d18] border border-slate-800 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-cyan-400">{asn.id}</span>
                        {inc && <PriorityBadge priority={inc.priority} />}
                        <StatusBadge status={asn.status} />
                      </div>
                      <span className="font-mono text-[11px] text-slate-400">
                        ETA: {asn.estimated_eta_mins} min • Cost: {asn.cost_score}
                      </span>
                    </div>

                    <div className="text-xs text-slate-200">
                      Assign <strong className="text-emerald-300">{asn.resource_name || asn.resource_id}</strong> ({asn.resource_id}) →{' '}
                      <strong>{inc?.title || asn.incident_id}</strong>
                    </div>

                    <ul className="text-[11px] text-slate-400 space-y-0.5">
                      {asn.selection_reasons.map((r, idx) => (
                        <li key={idx}>• {r}</li>
                      ))}
                    </ul>

                    {canApprove && (
                      <div className="pt-2 border-t border-slate-800/80 flex items-center justify-end gap-2">
                        <button
                          disabled={busy}
                          onClick={() => handleDecide(asn.id, 'REJECT')}
                          className="px-3 py-1 rounded bg-slate-900 hover:bg-rose-950 border border-slate-700 text-rose-300 text-xs font-mono flex items-center gap-1"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          <span>Reject</span>
                        </button>
                        <button
                          disabled={busy}
                          onClick={() => handleDecide(asn.id, 'APPROVE')}
                          className="px-3.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-mono font-semibold flex items-center gap-1"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          <span>Authorize Dispatch</span>
                        </button>
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </Panel>

        {/* Right Side: Manual Assignment + Active Dispatches */}
        <div className="lg:col-span-5 space-y-4">
          {canOptimize && (
            <Panel className="p-4">
              <h2 className="text-sm font-semibold text-white mb-3">Propose Manual Unit Assignment</h2>
              <form onSubmit={handleManualPropose} className="space-y-3 text-xs">
                <div>
                  <label className="block text-slate-400 mb-1">Open Incident</label>
                  <select
                    value={manualInc}
                    onChange={(e) => setManualInc(e.target.value)}
                    className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
                  >
                    {incidents
                      .filter((i) => !['RESOLVED', 'CLOSED'].includes(i.status))
                      .map((i) => (
                        <option key={i.id} value={i.id}>
                          {i.id} — {i.title}
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Available Rescue Unit</label>
                  <select
                    value={manualRes}
                    onChange={(e) => setManualRes(e.target.value)}
                    className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
                  >
                    {resources
                      .filter((r) => r.status === 'AVAILABLE')
                      .map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.id} — {r.name} ({r.category})
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Rationale / Notes</label>
                  <input
                    value={manualNote}
                    onChange={(e) => setManualNote(e.target.value)}
                    placeholder="Operational note..."
                    className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
                  />
                </div>
                <button
                  type="submit"
                  disabled={busy}
                  className="w-full py-2 rounded bg-slate-800 hover:bg-cyan-700 text-white font-semibold"
                >
                  Validate Compatibility & Propose
                </button>
              </form>
            </Panel>
          )}

          <Panel className="p-4">
            <h2 className="text-sm font-semibold text-white mb-3">Active Fielded Assignments ({activeAssignments.length})</h2>
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {activeAssignments.map((a) => (
                <div key={a.id} className="p-2.5 rounded bg-[#080d18] border border-slate-800 text-xs">
                  <div className="flex justify-between">
                    <span className="font-mono text-emerald-400 font-semibold">{a.resource_id}</span>
                    <span className="font-mono text-slate-400">→ {a.incident_id}</span>
                  </div>
                  <div className="text-[10px] font-mono text-slate-500 mt-1 flex items-center gap-1">
                    <ShieldCheck className="w-3 h-3 text-emerald-400" />
                    <span>Sig: {a.audit_signature?.slice(0, 20)}...</span>
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </motion.div>
  );
};

