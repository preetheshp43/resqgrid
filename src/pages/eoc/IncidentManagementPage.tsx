import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { AlertCircle, Camera, CheckCircle2, FilePlus, History, Search } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { IncidentRecord } from '../../types/eoc';
import { Panel, PriorityBadge, SectionHeader, StatusBadge } from '../../components/eoc/ui';

const ALLOWED_TRANSITIONS: Record<string, string[]> = {
  REPORTED: ['VERIFIED', 'PRIORITIZED', 'CLOSED'],
  VERIFIED: ['PRIORITIZED', 'ASSIGNED', 'CLOSED'],
  PRIORITIZED: ['ASSIGNED', 'DISPATCHED', 'RESOLVED', 'CLOSED'],
  ASSIGNED: ['DISPATCHED', 'PRIORITIZED', 'RESOLVED'],
  DISPATCHED: ['EN_ROUTE', 'ON_SCENE', 'RESOLVED'],
  EN_ROUTE: ['ON_SCENE', 'RESOLVED'],
  ON_SCENE: ['RESOLVED'],
  RESOLVED: ['CLOSED', 'VERIFIED'],
  CLOSED: [],
};

export const IncidentManagementPage: React.FC = () => {
  const { incidents, user, refreshAll } = useEOC();
  const [selectedId, setSelectedId] = useState<string | null>(incidents[0]?.id || null);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [showIntake, setShowIntake] = useState(false);

  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [transitionNote, setTransitionNote] = useState('');
  const [rescuedDelta, setRescuedDelta] = useState(0);

  // New Incident Form
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('flood');
  const [description, setDescription] = useState('');
  const [address, setAddress] = useState('Ullal Coastal Ward, Mangaluru');
  const [sector, setSector] = useState('Sector South-1');
  const [lat, setLat] = useState('12.8120');
  const [lng, setLng] = useState('74.8450');
  const [severity, setSeverity] = useState(82);
  const [affected, setAffected] = useState(12);
  const [trapped, setTrapped] = useState(4);
  const [waterLevel, setWaterLevel] = useState(1.65);
  const [rainfall, setRainfall] = useState(52);
  const [isSimulated, setIsSimulated] = useState(true);

  // Real OpenCV Upload State
  const [cvResult, setCvResult] = useState<Record<string, unknown> | null>(null);
  const [cvBusy, setCvBusy] = useState(false);

  const canEdit = user && user.role !== 'OBSERVER';

  const filtered = incidents.filter((i) => {
    const matchQ =
      i.title.toLowerCase().includes(search.toLowerCase()) ||
      i.id.toLowerCase().includes(search.toLowerCase()) ||
      i.address.toLowerCase().includes(search.toLowerCase());
    const matchS = statusFilter === 'ALL' || i.status === statusFilter;
    return matchQ && matchS;
  });

  const selected: IncidentRecord | undefined =
    incidents.find((i) => i.id === selectedId) || filtered[0] || incidents[0];

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCvBusy(true);
    setActionError(null);
    try {
      const res = await api.analyzeIncidentImage(file);
      setCvResult(res.analysis);
      const heuristicSev = Number((res.analysis as { heuristic_visual_severity?: number }).heuristic_visual_severity);
      if (!Number.isNaN(heuristicSev)) {
        setSeverity(Math.round(heuristicSev));
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Image analysis failed');
    } finally {
      setCvBusy(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionError(null);
    setActionSuccess(null);
    try {
      const created = await api.createIncident({
        title,
        category,
        description,
        lat: parseFloat(lat),
        lng: parseFloat(lng),
        address,
        sector,
        reported_severity: severity,
        affected_persons: affected,
        injured_persons: Math.max(0, Math.floor(affected * 0.25)),
        trapped_persons: trapped,
        access_window_hours: 0.8,
        environmental_conditions: {
          water_level_m: waterLevel,
          rainfall_mm_hr: rainfall,
          wind_kmh: 32,
          temp_c: 26,
          hazard_index: waterLevel >= 1.4 ? 'EXTREME' : 'HIGH',
        },
        is_simulated: isSimulated,
      });
      await refreshAll();
      setSelectedId(created.id);
      setShowIntake(false);
      setTitle('');
      setCvResult(null);
      setActionSuccess(`Logged incident ${created.id} (${created.priority}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to create incident.');
    }
  };

  const handleTransition = async (targetStatus: string) => {
    if (!selected) return;
    setActionError(null);
    setActionSuccess(null);
    try {
      await api.updateIncidentStatus(
        selected.id,
        targetStatus,
        transitionNote || `Status updated to ${targetStatus}`,
        rescuedDelta
      );
      setTransitionNote('');
      setRescuedDelta(0);
      await refreshAll();
      setActionSuccess(`Incident ${selected.id} transitioned to ${targetStatus}.`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Status transition rejected.');
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Incident Management & Triage"
        subtitle="Full 9-stage ICS lifecycle, transparent mathematical risk triage, OpenCV imagery intake, and timestamped audit history."
        actions={
          canEdit && (
            <button
              onClick={() => setShowIntake(!showIntake)}
              className="px-3.5 py-1.5 rounded-md bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <FilePlus className="w-3.5 h-3.5" />
              <span>{showIntake ? 'Close Intake Form' : 'Log New Incident'}</span>
            </button>
          )
        }
      />

      {actionError && (
        <div className="mb-4 p-3 rounded-md bg-rose-950/60 border border-rose-700/60 text-xs text-rose-200 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}
      {actionSuccess && (
        <div className="mb-4 p-3 rounded-md bg-emerald-950/60 border border-emerald-700/60 text-xs text-emerald-200 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {showIntake && canEdit && (
        <Panel className="p-4 mb-5 border-cyan-500/40">
          <h2 className="text-sm font-semibold text-white mb-3">Emergency Incident Intake & Triage Scoring</h2>
          <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div>
              <label className="block text-slate-400 mb-1">Incident Title</label>
              <input
                required
                placeholder="e.g. Submersion in Sector 4"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              >
                <option value="flood">Flood</option>
                <option value="fire">Fire</option>
                <option value="hazmat">Hazmat</option>
                <option value="landslide">Landslide</option>
                <option value="collapse">Collapse</option>
                <option value="cyclone">Cyclone</option>
                <option value="earthquake">Earthquake</option>
              </select>
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Address / Location</label>
              <input
                required
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Sector</label>
              <input
                required
                value={sector}
                onChange={(e) => setSector(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-slate-400 mb-1">Lat</label>
                <input
                  value={lat}
                  onChange={(e) => setLat(e.target.value)}
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Lng</label>
                <input
                  value={lng}
                  onChange={(e) => setLng(e.target.value)}
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white font-mono"
                />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="block text-slate-400 mb-1">Severity %</label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={severity}
                  onChange={(e) => setSeverity(Number(e.target.value))}
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2 py-1.5 text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Affected</label>
                <input
                  type="number"
                  min={0}
                  value={affected}
                  onChange={(e) => setAffected(Number(e.target.value))}
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2 py-1.5 text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Trapped</label>
                <input
                  type="number"
                  min={0}
                  max={affected}
                  value={trapped}
                  onChange={(e) => setTrapped(Number(e.target.value))}
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2 py-1.5 text-white font-mono"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-slate-400 mb-1">Water Level (m)</label>
                <input
                  type="number"
                  step="0.1"
                  value={waterLevel}
                  onChange={(e) => setWaterLevel(Number(e.target.value))}
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2 py-1.5 text-white font-mono"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Rain (mm/hr)</label>
                <input
                  type="number"
                  value={rainfall}
                  onChange={(e) => setRainfall(Number(e.target.value))}
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2 py-1.5 text-white font-mono"
                />
              </div>
            </div>

            <div className="md:col-span-2">
              <label className="block text-slate-400 mb-1">Description</label>
              <input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Situation report details..."
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              />
            </div>

            {/* Real OpenCV Image Upload Analyzer */}
            <div className="md:col-span-3 p-3 rounded bg-[#080d18] border border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="font-semibold text-cyan-300 flex items-center gap-1.5">
                  <Camera className="w-4 h-4" />
                  <span>Optional OpenCV Image Feature Extractor (Deterministic Pixel & Edge Heuristic)</span>
                </div>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Upload a JPG/PNG scene photo to measure edge density, water coverage, and warm flame color ratios with OpenCV. Not a trained neural network.
                </p>
                {cvResult && (
                  <div className="mt-2 font-mono text-[11px] text-slate-200 flex flex-wrap gap-3">
                    <span>Water Ratio: {(cvResult as { water_coverage_ratio_pct?: number }).water_coverage_ratio_pct}%</span>
                    <span>Flame Ratio: {(cvResult as { warm_flame_ratio_pct?: number }).warm_flame_ratio_pct}%</span>
                    <span>Edge Density: {(cvResult as { edge_density_pct?: number }).edge_density_pct}%</span>
                    <span>Visual Severity Index: {(cvResult as { heuristic_visual_severity?: number }).heuristic_visual_severity}%</span>
                  </div>
                )}
              </div>
              <label className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 cursor-pointer font-mono text-xs">
                {cvBusy ? 'Analyzing...' : 'Upload Photo for OpenCV'}
                <input type="file" accept="image/*" onChange={handleImageUpload} className="hidden" />
              </label>
            </div>

            <div className="md:col-span-3 flex items-center justify-between pt-2">
              <label className="flex items-center gap-2 text-slate-300 cursor-pointer">
                <input type="checkbox" checked={isSimulated} onChange={(e) => setIsSimulated(e.target.checked)} />
                <span>Mark as simulated drill / test incident</span>
              </label>
              <button
                type="submit"
                className="px-4 py-2 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
              >
                Submit & Compute Triage Score
              </button>
            </div>
          </form>
        </Panel>
      )}

      {/* Split List + Detail Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel className="lg:col-span-5 p-3 flex flex-col max-h-[680px]">
          <div className="flex gap-2 mb-3">
            <div className="relative flex-1">
              <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2.5" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search ID, title, address..."
                className="w-full bg-[#070b14] border border-slate-800 rounded pl-8 pr-2.5 py-1.5 text-xs text-white"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-[#070b14] border border-slate-800 rounded px-2 py-1.5 text-xs text-slate-200 font-mono"
            >
              <option value="ALL">ALL STATUS</option>
              {Object.keys(ALLOWED_TRANSITIONS).map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div className="space-y-2 overflow-y-auto pr-1">
            {filtered.map((inc) => (
              <div
                key={inc.id}
                onClick={() => setSelectedId(inc.id)}
                className={`p-3 rounded-md border cursor-pointer transition-colors ${
                  selected?.id === inc.id
                    ? 'bg-cyan-950/30 border-cyan-500/60'
                    : 'bg-[#080d18] border-slate-800 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="font-mono text-xs font-bold text-cyan-400">{inc.id}</span>
                  <div className="flex items-center gap-1.5">
                    <PriorityBadge priority={inc.priority} />
                    <StatusBadge status={inc.status} />
                  </div>
                </div>
                <div className="text-xs font-semibold text-slate-100">{inc.title}</div>
                <div className="text-[11px] text-slate-400 mt-1">
                  {inc.address} • Trapped: <span className="text-rose-400 font-mono">{inc.trapped_persons}</span> • Risk:{' '}
                  <span className="font-mono text-slate-200">{inc.risk_score}</span>
                </div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel className="lg:col-span-7 p-4">
          {selected ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2 pb-3 border-b border-slate-800">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-cyan-400 font-bold">{selected.id}</span>
                    <PriorityBadge priority={selected.priority} />
                    <StatusBadge status={selected.status} />
                    {selected.is_simulated && (
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-950/70 text-amber-300 border border-amber-700/50">
                        DEMO / SIMULATED
                      </span>
                    )}
                  </div>
                  <h2 className="text-base font-bold text-white mt-1">{selected.title}</h2>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {selected.address} ({selected.sector}) • {selected.lat.toFixed(4)}, {selected.lng.toFixed(4)}
                  </p>
                </div>
              </div>

              <p className="text-xs text-slate-300 leading-relaxed">{selected.description || 'No narrative notes provided.'}</p>

              {/* Transparent Risk & Triage Breakdown */}
              <div className="p-3 rounded bg-[#080d18] border border-slate-800">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold text-cyan-300">Explainable Mathematical Triage Breakdown</span>
                  <span className="text-[10px] font-mono text-slate-500">Formula Heuristic (Human Verification Required)</span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-3 text-xs font-mono">
                  <div className="p-2 rounded bg-[#0b1220] border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Risk Score</span>
                    <span className="font-bold text-white">{selected.risk_score} / 100</span>
                  </div>
                  <div className="p-2 rounded bg-[#0b1220] border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Urgency</span>
                    <span className="font-bold text-amber-300">{selected.urgency_score} / 100</span>
                  </div>
                  <div className="p-2 rounded bg-[#0b1220] border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Trapped / Aff.</span>
                    <span className="font-bold text-rose-400">{selected.trapped_persons} / {selected.affected_persons}</span>
                  </div>
                  <div className="p-2 rounded bg-[#0b1220] border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Rescued</span>
                    <span className="font-bold text-emerald-400">{selected.rescued_persons}</span>
                  </div>
                </div>
                <ul className="space-y-1 text-xs text-slate-300">
                  {selected.triage_reasons.map((r, idx) => (
                    <li key={idx}>• {r}</li>
                  ))}
                </ul>
              </div>

              {/* Valid Lifecycle State Transitions */}
              {canEdit && (
                <div className="p-3 rounded bg-[#080d18] border border-slate-800 space-y-2.5">
                  <div className="text-xs font-semibold text-slate-200">Lifecycle State Transition</div>
                  <div className="grid grid-cols-1 sm:grid-cols-4 gap-2">
                    <input
                      value={transitionNote}
                      onChange={(e) => setTransitionNote(e.target.value)}
                      placeholder="Transition note..."
                      className="sm:col-span-3 bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-xs text-white"
                    />
                    <input
                      type="number"
                      min={0}
                      value={rescuedDelta}
                      onChange={(e) => setRescuedDelta(Number(e.target.value))}
                      placeholder="Rescued +"
                      title="Additional persons rescued"
                      className="bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-xs text-white font-mono"
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(ALLOWED_TRANSITIONS[selected.status] || []).map((nextStatus) => (
                      <button
                        key={nextStatus}
                        onClick={() => handleTransition(nextStatus)}
                        className="px-3 py-1.5 rounded bg-slate-800 hover:bg-cyan-700 text-xs font-mono text-white border border-slate-700 transition-colors"
                      >
                        Transition → {nextStatus}
                      </button>
                    ))}
                    {(ALLOWED_TRANSITIONS[selected.status] || []).length === 0 && (
                      <span className="text-xs text-slate-500 font-mono">Terminal state reached (CLOSED).</span>
                    )}
                  </div>
                </div>
              )}

              {/* Timestamped History Timeline */}
              <div>
                <div className="text-xs font-semibold text-slate-200 flex items-center gap-1.5 mb-2">
                  <History className="w-3.5 h-3.5 text-cyan-400" />
                  <span>Incident State History ({selected.history.length})</span>
                </div>
                <div className="space-y-1.5 max-h-48 overflow-y-auto">
                  {selected.history.map((h) => (
                    <div key={h.id} className="p-2 rounded bg-[#080d18] border border-slate-800/80 text-xs flex justify-between gap-2">
                      <div>
                        <span className="font-mono text-cyan-300">{h.from_status || 'START'} → {h.to_status}</span>
                        <div className="text-slate-300 mt-0.5">{h.note}</div>
                      </div>
                      <div className="text-right text-[10px] font-mono text-slate-500 shrink-0">
                        <div>{h.actor_name}</div>
                        <div>{new Date(h.created_at).toLocaleString()}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-400 py-12 text-center">Select an incident to inspect details.</div>
          )}
        </Panel>
      </div>
    </motion.div>
  );
};

