import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, Compass, ShieldAlert } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { RouteAnalysisResult } from '../../types/eoc';
import { LiveGISMap } from '../../components/eoc/LiveGISMap';
import { DataSourceBadge, Panel, SectionHeader } from '../../components/eoc/ui';

export const TacticalGISPage: React.FC = () => {
  const { incidents, resources, stations, hazards, user, refreshAll } = useEOC();
  const [prioFilter, setPrioFilter] = useState('ALL');
  const [selectedIncId, setSelectedIncId] = useState<string>(incidents[0]?.id || '');
  const [selectedResId, setSelectedResId] = useState<string>(resources[0]?.id || '');
  const [floodOverride, setFloodOverride] = useState<string>('1.8');
  const [routeResult, setRouteResult] = useState<RouteAnalysisResult | null>(null);
  const [routeError, setRouteError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Add hazard form
  const [hazName, setHazName] = useState('');
  const [hazType, setHazType] = useState('flooded_road');
  const [hazLat, setHazLat] = useState('12.8685');
  const [hazLng, setHazLng] = useState('74.8655');

  const canModifyHazards = user && ['SYSTEM_ADMIN', 'INCIDENT_COMMANDER', 'OPERATIONS_OFFICER', 'FIELD_RESPONDER'].includes(user.role);

  const visibleIncidents = incidents.filter((i) => prioFilter === 'ALL' || i.priority === prioFilter);

  const routeModeLabel = (mode?: string) => {
    if (mode === 'WATER_SIMULATED') return 'Simulated Water Route';
    if (mode === 'AERIAL_SIMULATED') return 'Simulated Aerial Route';
    return 'Ground Road Route';
  };

  const handleComputeRoute = async () => {
    const inc = incidents.find((i) => i.id === selectedIncId);
    const res = resources.find((r) => r.id === selectedResId);
    if (!inc || !res) return;
    setBusy(true);
    setRouteError(null);
    try {
      const parsedFlood = floodOverride.trim() !== '' ? parseFloat(floodOverride) : undefined;
      const out = await api.routeAnalysis({
        start_lat: res.lat,
        start_lng: res.lng,
        dest_lat: inc.lat,
        dest_lng: inc.lng,
        vehicle_category: res.category,
        flood_level_override_m: parsedFlood !== undefined && !Number.isNaN(parsedFlood) ? parsedFlood : undefined,
      });
      setRouteResult(out);
    } catch (err) {
      setRouteError(err instanceof Error ? err.message : 'Unable to compute route analysis.');
    } finally {
      setBusy(false);
    }
  };

  const handleCreateHazard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!hazName.trim()) return;
    const latNum = parseFloat(hazLat);
    const lngNum = parseFloat(hazLng);
    await api.createHazard({
      name: hazName,
      hazard_type: hazType,
      coordinates: [
        [latNum, lngNum],
        [latNum + 0.001, lngNum + 0.002],
      ],
      risk_level: 'impassable',
      severity: 85,
      data_source: 'MANUAL_FIELD_REPORT',
    });
    setHazName('');
    await refreshAll();
  };

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Tactical GIS & NetworkX Route Optimization"
        subtitle="Multi-layer situational map with hazard zones, station locations, road closures, and graph-based bypass routing."
        actions={
          <select
            value={prioFilter}
            onChange={(e) => setPrioFilter(e.target.value)}
            className="bg-[#0b1220] border border-slate-700 rounded px-2.5 py-1.5 text-xs font-mono text-slate-200"
          >
            <option value="ALL">ALL PRIORITIES</option>
            <option value="P1_CRITICAL">P1 CRITICAL</option>
            <option value="P2_HIGH">P2 HIGH</option>
            <option value="P3_MODERATE">P3 MODERATE</option>
          </select>
        }
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <Panel className="xl:col-span-8 p-4">
          <LiveGISMap
            incidents={visibleIncidents}
            resources={resources}
            stations={stations}
            hazards={hazards}
            activeRoute={routeResult}
            selectedIncidentId={selectedIncId}
            onSelectIncident={(inc) => setSelectedIncId(inc.id)}
            heightClass="h-[520px]"
          />
        </Panel>

        <div className="xl:col-span-4 space-y-4">
          {/* Graph Route Calculator */}
          <Panel className="p-4 space-y-3 text-xs">
            <div className="flex items-center gap-2 font-semibold text-white">
              <Compass className="w-4 h-4 text-cyan-400" />
              <span>Hazard-Aware Route Solver (NetworkX)</span>
            </div>

            <div>
              <label className="block text-slate-400 mb-1">Origin Rescue Unit</label>
              <select
                value={selectedResId}
                onChange={(e) => setSelectedResId(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              >
                {resources.map((r) => (
                  <option key={r.id} value={r.id}>{r.id} — {r.name} ({r.category})</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-slate-400 mb-1">Target Incident</label>
              <select
                value={selectedIncId}
                onChange={(e) => setSelectedIncId(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              >
                {incidents.map((i) => (
                  <option key={i.id} value={i.id}>{i.id} — {i.title}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-slate-400 mb-1">River / Road Water Level (m)</label>
              <input
                type="number"
                step="0.1"
                value={floodOverride}
                onChange={(e) => setFloodOverride(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white font-mono"
              />
            </div>

            <button
              onClick={handleComputeRoute}
              disabled={busy}
              className="w-full py-2 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
            >
              {busy ? 'Analyzing Tactical Route...' : 'Analyze Tactical Route'}
            </button>

            {routeError && (
              <div className="p-2.5 rounded bg-rose-950/60 border border-rose-700/60 text-[11px] text-rose-200">
                {routeError}
              </div>
            )}

            {routeResult && (
              <div className="p-3 rounded bg-[#080d18] border border-slate-800 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 font-mono text-[10px] text-slate-200 font-semibold">
                    {routeModeLabel(routeResult.route_mode)}
                  </span>
                  <span className="font-mono text-[10px] text-slate-400">
                    {routeResult.safety_verified ? 'SENSOR BACKED' : 'UNVERIFIED'}
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-cyan-300">{routeResult.route_status}</span>
                  <span className="font-mono text-slate-300">
                    {routeResult.safe_distance_km} km {routeResult.safe_eta_mins !== null ? `• ${routeResult.safe_eta_mins}m` : ''}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1">
                  {routeResult.data_provenance.map((src) => (
                    <DataSourceBadge key={src} source={src} />
                  ))}
                </div>

                <div
                  className={`p-2 rounded border text-[11px] flex items-start gap-1.5 ${
                    routeResult.safety_verified
                      ? 'bg-slate-900/80 border-slate-700 text-slate-200'
                      : 'bg-amber-950/50 border-amber-800/60 text-amber-200'
                  }`}
                >
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  <span>{routeResult.safety_disclaimer}</span>
                </div>

                {routeResult.blocked_segments.length > 0 && (
                  <div className="text-[11px] text-rose-300">
                    <strong>Blocked Segments:</strong>{' '}
                    {routeResult.blocked_segments.map((b) => b.road).join(', ')}
                  </div>
                )}

                {routeResult.road_segments.length > 0 ? (
                  <div className="text-[11px] text-slate-300">
                    <strong>Road Path:</strong>{' '}
                    {routeResult.road_segments.map((s) => s.road).join(' → ')}
                  </div>
                ) : (
                  routeResult.route_segments &&
                  routeResult.route_segments.length > 0 && (
                    <div className="text-[11px] text-slate-300">
                      <strong>Corridor:</strong>{' '}
                      {routeResult.route_segments.map((s) => s.label).join(' → ')}
                    </div>
                  )
                )}

                {routeResult.caution_notes && routeResult.caution_notes.length > 0 && (
                  <ul className="text-[11px] text-slate-400 space-y-0.5 pt-1 border-t border-slate-800/80">
                    {routeResult.caution_notes.map((n, idx) => (
                      <li key={idx}>• {n}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </Panel>

          {/* Active Hazards List & Manual Input */}
          <Panel className="p-4 space-y-3 text-xs">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldAlert className="w-4 h-4 text-rose-400" />
              <span>Road Hazards ({hazards.length})</span>
            </div>
            <div className="space-y-1.5 max-h-40 overflow-y-auto">
              {hazards.map((h) => (
                <div key={h.id} className="p-2 rounded bg-[#080d18] border border-slate-800 flex items-center justify-between gap-2">
                  <div>
                    <div className="text-slate-200 font-medium">{h.name}</div>
                    <div className="flex items-center gap-1.5 mt-0.5">
                      <DataSourceBadge source={h.data_source} />
                      <span className="text-[10px] font-mono text-slate-500">{h.risk_level}</span>
                    </div>
                  </div>
                  {canModifyHazards && (
                    <button
                      onClick={async () => {
                        await api.toggleHazard(h.id);
                        await refreshAll();
                      }}
                      className={`px-2 py-1 rounded text-[10px] font-mono border ${
                        h.is_active
                          ? 'bg-rose-950/60 border-rose-700 text-rose-300'
                          : 'bg-slate-900 border-slate-700 text-slate-400'
                      }`}
                    >
                      {h.is_active ? 'ACTIVE' : 'CLEARED'}
                    </button>
                  )}
                </div>
              ))}
            </div>

            {canModifyHazards && (
              <form onSubmit={handleCreateHazard} className="pt-2 border-t border-slate-800 space-y-2">
                <input
                  value={hazName}
                  onChange={(e) => setHazName(e.target.value)}
                  placeholder="Report new road blockage..."
                  className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
                />
                <div className="grid grid-cols-3 gap-1.5">
                  <select
                    value={hazType}
                    onChange={(e) => setHazType(e.target.value)}
                    className="bg-[#070b14] border border-slate-700 rounded px-1.5 py-1 text-white"
                  >
                    <option value="flooded_road">Flooded</option>
                    <option value="debris_blockage">Debris</option>
                    <option value="bridge_collapse">Bridge</option>
                    <option value="road_closure">Closure</option>
                  </select>
                  <input value={hazLat} onChange={(e) => setHazLat(e.target.value)} className="bg-[#070b14] border border-slate-700 rounded px-1.5 py-1 text-white font-mono" />
                  <input value={hazLng} onChange={(e) => setHazLng(e.target.value)} className="bg-[#070b14] border border-slate-700 rounded px-1.5 py-1 text-white font-mono" />
                </div>
                <button type="submit" className="w-full py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium">
                  + Log Manual Field Hazard
                </button>
              </form>
            )}
          </Panel>
        </div>
      </div>
    </motion.div>
  );
};

