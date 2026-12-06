import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Camera, Play, Plus, Radio } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { UAVMissionRecord } from '../../types/eoc';
import { DataSourceBadge, Panel, SectionHeader, StatusBadge } from '../../components/eoc/ui';

export const UAVReconPage: React.FC = () => {
  const { resources, incidents, user } = useEOC();
  const [missions, setMissions] = useState<UAVMissionRecord[]>([]);
  const [telemetry, setTelemetry] = useState<
    { id: number; drone_id: string; lat: number; lng: number; altitude_m: number; speed_kmh: number; battery_pct: number; source_type: string; recorded_at: string }[]
  >([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const canOperate = user && ['SYSTEM_ADMIN', 'INCIDENT_COMMANDER', 'OPERATIONS_OFFICER', 'FIELD_RESPONDER'].includes(user.role);
  const drones = resources.filter((r) => r.category === 'uav_recon');

  const loadMissions = async () => {
    const res = await api.uavMissions();
    setMissions(res.missions);
    setTelemetry(res.recent_telemetry);
  };

  useEffect(() => {
    loadMissions();
  }, []);

  const handleLaunchSim = async () => {
    if (!drones[0]) return;
    setBusy(true);
    setErr(null);
    try {
      await api.createUavMission({
        drone_id: drones[0].id,
        incident_id: incidents[0]?.id || null,
        altitude_m: 120,
        sensor_mode: 'OPTICAL_AND_IR_SIMULATED',
        is_simulated: true,
      });
      await loadMissions();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Unable to launch UAV mission');
    } finally {
      setBusy(false);
    }
  };

  const handleStepSim = async (id: string) => {
    setBusy(true);
    try {
      await api.tickUavMission(id);
      await loadMissions();
    } finally {
      setBusy(false);
    }
  };

  const handleUploadFrame = async (missionId: string, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setErr(null);
    try {
      await api.uploadUavImage(missionId, file);
      await loadMissions();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : 'Upload failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="UAV Reconnaissance & Aerial Imagery Adapter"
        subtitle="Modular drone mission control supporting simulated orbital telemetry and OpenCV analysis on uploaded aerial/thermal imagery."
        actions={
          canOperate && drones[0] && (
            <button
              onClick={handleLaunchSim}
              disabled={busy}
              className="px-3.5 py-1.5 rounded-md bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Launch Simulated Recon Mission</span>
            </button>
          )
        }
      />

      {err && <div className="mb-4 p-3 rounded bg-rose-950/60 border border-rose-700/60 text-xs text-rose-200">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel className="lg:col-span-7 p-4 space-y-3">
          <h2 className="text-sm font-semibold text-white">Active & Recent UAV Missions ({missions.length})</h2>
          {missions.map((m) => (
            <div key={m.id} className="p-3.5 rounded bg-[#080d18] border border-slate-800 space-y-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Radio className="w-4 h-4 text-cyan-400" />
                  <span className="font-mono font-bold text-cyan-300">{m.id}</span>
                  <StatusBadge status={m.mission_status} />
                  <DataSourceBadge source={m.is_simulated ? 'SIMULATED' : 'UPLOADED_IMAGERY'} />
                </div>
                <span className="font-mono text-slate-400">
                  Alt: {m.altitude_m}m • Batt: {m.battery_pct}% • Progress: {m.progress_pct}%
                </span>
              </div>

              <div className="text-[11px] font-mono text-slate-400">
                Drone: {m.drone_id} • Coord: {m.lat.toFixed(4)}, {m.lng.toFixed(4)} • Incident: {m.incident_id || 'General Patrol'}
              </div>

              {/* Detection / OpenCV Result Box */}
              <div className="p-2.5 rounded bg-[#0b1220] border border-slate-800 font-mono text-[11px] text-slate-300">
                {JSON.stringify(m.detection_results)}
              </div>

              {canOperate && (
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    onClick={() => handleStepSim(m.id)}
                    disabled={busy}
                    className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 flex items-center gap-1"
                  >
                    <Play className="w-3 h-3 text-cyan-400" />
                    <span>Step Simulated Telemetry</span>
                  </button>

                  <label className="px-3 py-1.5 rounded bg-cyan-950/60 hover:bg-cyan-900 border border-cyan-700/60 text-cyan-200 cursor-pointer flex items-center gap-1.5">
                    <Camera className="w-3.5 h-3.5" />
                    <span>Upload Aerial/IR Frame (OpenCV)</span>
                    <input type="file" accept="image/*" className="hidden" onChange={(e) => handleUploadFrame(m.id, e)} />
                  </label>
                </div>
              )}
            </div>
          ))}
        </Panel>

        <Panel className="lg:col-span-5 p-4">
          <h2 className="text-sm font-semibold text-white mb-3">Recent Telemetry Packets ({telemetry.length})</h2>
          <div className="space-y-1.5 max-h-[520px] overflow-y-auto text-[11px] font-mono">
            {telemetry.map((t) => (
              <div key={t.id} className="p-2 rounded bg-[#080d18] border border-slate-800 flex justify-between gap-2">
                <div>
                  <div className="text-cyan-300">{t.drone_id}</div>
                  <div className="text-slate-400">{t.lat.toFixed(4)}, {t.lng.toFixed(4)} • {t.altitude_m}m</div>
                </div>
                <div className="text-right">
                  <DataSourceBadge source={t.source_type} />
                  <div className="text-slate-500 mt-0.5">{t.battery_pct}% batt</div>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </motion.div>
  );
};

