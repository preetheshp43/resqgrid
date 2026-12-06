import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, Waves } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { FloodIntelligenceResponse } from '../../types/eoc';
import { DataSourceBadge, Panel, SectionHeader } from '../../components/eoc/ui';

export const FloodIntelligencePage: React.FC = () => {
  const { user } = useEOC();
  const [data, setData] = useState<FloodIntelligenceResponse | null>(null);
  const [activeStation, setActiveStation] = useState('Netravati Bridge Gauge N-01');
  const [waterLvl, setWaterLvl] = useState('1.85');
  const [rain, setRain] = useState('64');
  const [sourceType, setSourceType] = useState<'SIMULATED' | 'LIVE_SENSOR' | 'HISTORICAL'>('SIMULATED');

  const canAdd = user && user.role !== 'OBSERVER';

  const loadFlood = async () => {
    const res = await api.floodReadings();
    setData(res);
    const keys = Object.keys(res.forecasts_by_station);
    if (keys.length && !keys.includes(activeStation)) {
      setActiveStation(keys[0]);
    }
  };

  useEffect(() => {
    loadFlood();
  }, []);

  const handleLogReading = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.addFloodReading({
      station_name: activeStation,
      sector: 'Sector Delta-4',
      water_level_m: parseFloat(waterLvl),
      rainfall_mm_hr: parseFloat(rain),
      source_type: sourceType,
      notes: `Logged via EOC Flood Console (${sourceType})`,
    });
    await loadFlood();
  };

  const forecast = data?.forecasts_by_station[activeStation];
  const allStations = data ? Object.keys(data.forecasts_by_station) : [];

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Flood Intelligence & Hydrological Monitoring"
        subtitle="Separates historical gauge logs, live sensor inputs, simulated test streams, and mathematical trend extrapolation."
        actions={
          <select
            value={activeStation}
            onChange={(e) => setActiveStation(e.target.value)}
            className="bg-[#0b1220] border border-slate-700 rounded px-3 py-1.5 text-xs font-mono text-white"
          >
            {allStations.map((st) => (
              <option key={st} value={st}>{st}</option>
            ))}
          </select>
        }
      />

      {forecast && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 mb-5">
          <Panel className="lg:col-span-8 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div>
                <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Waves className="w-4 h-4 text-cyan-400" />
                  <span>6-Hour Stage Forecast — {activeStation}</span>
                </h2>
                <p className="text-[11px] text-slate-400 mt-0.5">{forecast.method}</p>
              </div>
              <span
                className={`px-2.5 py-1 rounded text-xs font-mono font-bold border ${
                  forecast.road_inundated
                    ? 'bg-rose-950/70 text-rose-300 border-rose-700'
                    : 'bg-emerald-950/70 text-emerald-300 border-emerald-700'
                }`}
              >
                {forecast.road_inundated ? 'ROAD INUNDATION EXCEEDED' : 'BELOW CUTOFF'} ({forecast.current_level_m}m)
              </span>
            </div>

            {/* Clean SVG Forecast Chart */}
            <div className="bg-[#070b14] border border-slate-800 rounded p-3">
              <svg viewBox="0 0 600 180" className="w-full h-44">
                {/* Road Cutoff Threshold Line */}
                {(() => {
                  const maxY = Math.max(3.0, forecast.danger_threshold_m + 0.8, ...forecast.predictions.map((p) => p.predicted_water_level_m));
                  const toY = (v: number) => 155 - (v / maxY) * 130;
                  const cutoffY = toY(forecast.road_cutoff_threshold_m);
                  const pts = [
                    { x: 40, y: toY(forecast.current_level_m), lvl: forecast.current_level_m, lbl: 'Now' },
                    ...forecast.predictions.map((p, idx) => ({
                      x: 40 + (idx + 1) * 85,
                      y: toY(p.predicted_water_level_m),
                      lvl: p.predicted_water_level_m,
                      lbl: `+${p.hours_ahead}h`,
                    })),
                  ];
                  const pathD = pts.map((pt, i) => `${i === 0 ? 'M' : 'L'} ${pt.x} ${pt.y}`).join(' ');
                  return (
                    <>
                      <line x1="30" y1={cutoffY} x2="580" y2={cutoffY} stroke="#f43f5e" strokeDasharray="5,5" strokeWidth="1.5" />
                      <text x="36" y={cutoffY - 5} fill="#fda4af" fontSize="10" fontFamily="monospace">
                        Road Cutoff Threshold ({forecast.road_cutoff_threshold_m}m)
                      </text>
                      <path d={pathD} fill="none" stroke="#06b6d4" strokeWidth="2.5" />
                      {pts.map((pt) => (
                        <g key={pt.lbl}>
                          <circle cx={pt.x} cy={pt.y} r="4" fill="#22d3ee" />
                          <text x={pt.x - 10} y={pt.y - 8} fill="#cbd5e1" fontSize="10" fontFamily="monospace">
                            {pt.lvl}m
                          </text>
                          <text x={pt.x - 10} y="172" fill="#64748b" fontSize="10" fontFamily="monospace">
                            {pt.lbl}
                          </text>
                        </g>
                      ))}
                    </>
                  );
                })()}
              </svg>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs font-mono text-slate-400">
              <span>Estimated Trend Rate: {forecast.trend_m_per_hr >= 0 ? '+' : ''}{forecast.trend_m_per_hr} m/hr</span>
              <div className="flex items-center gap-1.5">
                <span>Inputs:</span>
                {forecast.source_types_used.map((s) => (
                  <DataSourceBadge key={s} source={s} />
                ))}
                <DataSourceBadge source="MODEL_PREDICTION" />
              </div>
            </div>
          </Panel>

          {canAdd && (
            <Panel className="lg:col-span-4 p-4">
              <h2 className="text-sm font-semibold text-white mb-3">Ingest Gauge Reading</h2>
              <form onSubmit={handleLogReading} className="space-y-3 text-xs">
                <div>
                  <label className="block text-slate-400 mb-1">Data Provenance</label>
                  <select
                    value={sourceType}
                    onChange={(e) => setSourceType(e.target.value as 'SIMULATED' | 'LIVE_SENSOR' | 'HISTORICAL')}
                    className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white font-mono"
                  >
                    <option value="SIMULATED">SIMULATED (Test/Drill)</option>
                    <option value="LIVE_SENSOR">LIVE_SENSOR (Field Telemetry)</option>
                    <option value="HISTORICAL">HISTORICAL (Archive)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Water Level (meters)</label>
                  <input
                    type="number"
                    step="0.05"
                    value={waterLvl}
                    onChange={(e) => setWaterLvl(e.target.value)}
                    className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white font-mono"
                  />
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Rainfall Intensity (mm/hr)</label>
                  <input
                    type="number"
                    step="1"
                    value={rain}
                    onChange={(e) => setRain(e.target.value)}
                    className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white font-mono"
                  />
                </div>
                <button type="submit" className="w-full py-2 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold">
                  Record Reading & Recompute Trend
                </button>
              </form>
              <div className="mt-3 p-2.5 rounded bg-amber-950/30 border border-amber-800/50 text-[11px] text-amber-200 flex items-start gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>Trend extrapolation is a mathematical demonstration curve, not a calibrated hydraulic model.</span>
              </div>
            </Panel>
          )}
        </div>
      )}

      {/* Separated Data Provenance Tables */}
      {data && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[
            { title: 'Historical Gauge Logs', rows: data.historical, tag: 'HISTORICAL' },
            { title: 'Live Sensor Readings', rows: data.live_sensor, tag: 'LIVE_SENSOR' },
            { title: 'Simulated Drill Readings', rows: data.simulated, tag: 'SIMULATED' },
          ].map((bucket) => (
            <Panel key={bucket.tag} className="p-4">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-xs font-semibold text-slate-200">{bucket.title} ({bucket.rows.length})</h3>
                <DataSourceBadge source={bucket.tag} />
              </div>
              <div className="space-y-1.5 max-h-56 overflow-y-auto text-xs">
                {bucket.rows.length === 0 ? (
                  <div className="text-slate-500 py-4 text-center font-mono text-[11px]">No {bucket.tag} records yet.</div>
                ) : (
                  bucket.rows.map((r) => (
                    <div key={r.id} className="p-2 rounded bg-[#080d18] border border-slate-800 flex justify-between font-mono text-[11px]">
                      <div>
                        <div className="text-slate-200">{r.station_name}</div>
                        <div className="text-[10px] text-slate-500">{new Date(r.recorded_at).toLocaleString()}</div>
                      </div>
                      <div className="text-right">
                        <div className="text-cyan-300 font-bold">{r.water_level_m}m</div>
                        <div className="text-[10px] text-slate-400">{r.rainfall_mm_hr} mm/h</div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </Panel>
          ))}
        </div>
      )}
    </motion.div>
  );
};

