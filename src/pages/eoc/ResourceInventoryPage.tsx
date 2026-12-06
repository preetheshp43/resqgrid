import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Plus, Truck, Wrench } from 'lucide-react';
import { api } from '../../api/client';
import { useEOC } from '../../context/EOCContext';
import { Panel, SectionHeader, StatusBadge } from '../../components/eoc/ui';

export const ResourceInventoryPage: React.FC = () => {
  const { resources, stations, user, refreshAll } = useEOC();
  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState('');
  const [category, setCategory] = useState('ndrf_boat');
  const [stationId, setStationId] = useState(stations[0]?.id || 'STN-PANAMBUR');
  const [capacity, setCapacity] = useState(8);
  const [crew, setCrew] = useState(5);
  const [err, setErr] = useState<string | null>(null);

  const canManage = user && ['SYSTEM_ADMIN', 'INCIDENT_COMMANDER', 'OPERATIONS_OFFICER'].includes(user.role);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    const stn = stations.find((s) => s.id === stationId);
    try {
      await api.createResource({
        name,
        category,
        station_id: stationId,
        lat: stn?.lat || 12.882,
        lng: stn?.lng || 74.851,
        crew_size: crew,
        rescue_capacity: capacity,
        speed_kmh: category === 'uav_recon' ? 85 : 48,
        equipment: ['Standard Field Kit'],
      });
      setName('');
      setShowAdd(false);
      await refreshAll();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : 'Unable to register resource');
    }
  };

  const toggleMaintenance = async (resId: string, currentlyMaint: boolean) => {
    setErr(null);
    try {
      await api.updateResource(resId, {
        maintenance_status: currentlyMaint ? 'NONE' : 'IN_MAINTENANCE',
      });
      await refreshAll();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : 'Maintenance transition rejected');
    }
  };

  const refuel = async (resId: string) => {
    setErr(null);
    try {
      await api.updateResource(resId, { fuel_battery_pct: 100, equipment_readiness_pct: 98 });
      await refreshAll();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : 'Update failed');
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
      <SectionHeader
        title="Emergency Resource Fleet Inventory"
        subtitle="Database-backed asset readiness, fuel/battery monitoring, maintenance lockouts, and transactional assignment tracking."
        actions={
          canManage && (
            <button
              onClick={() => setShowAdd(!showAdd)}
              className="px-3.5 py-1.5 rounded-md bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>{showAdd ? 'Cancel' : 'Register New Asset'}</span>
            </button>
          )
        }
      />

      {err && <div className="mb-4 p-3 rounded bg-rose-950/60 border border-rose-700/60 text-xs text-rose-200">{err}</div>}

      {showAdd && canManage && (
        <Panel className="p-4 mb-5 border-cyan-500/40">
          <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-5 gap-3 text-xs items-end">
            <div className="sm:col-span-2">
              <label className="block text-slate-400 mb-1">Asset Name</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. NDRF Boat Beta"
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
                <option value="ndrf_boat">Water Rescue Boat</option>
                <option value="fire_unit">Fire & Hazmat Tender</option>
                <option value="ambulance">Medical Ambulance</option>
                <option value="heavy_extrication">Heavy Extrication</option>
                <option value="sdrf_ndrf">SDRF / NDRF Team</option>
                <option value="uav_recon">UAV Recon Drone</option>
                <option value="sar_team">Search & Rescue Team</option>
              </select>
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Station</label>
              <select
                value={stationId}
                onChange={(e) => setStationId(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              >
                {stations.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
            <button type="submit" className="py-1.5 px-3 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
              Save Asset
            </button>
            <div className="flex gap-2 sm:col-span-2">
              <input type="number" min={1} value={crew} onChange={(e) => setCrew(Number(e.target.value))} placeholder="Crew" className="w-1/2 bg-[#070b14] border border-slate-700 rounded px-2 py-1 text-white font-mono" />
              <input type="number" min={0} value={capacity} onChange={(e) => setCapacity(Number(e.target.value))} placeholder="Capacity" className="w-1/2 bg-[#070b14] border border-slate-700 rounded px-2 py-1 text-white font-mono" />
            </div>
          </form>
        </Panel>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {resources.map((res) => {
          const isMaint = res.status === 'MAINTENANCE';
          return (
            <Panel key={res.id} className="p-4 flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="font-mono text-xs font-bold text-cyan-400 flex items-center gap-1.5">
                    <Truck className="w-3.5 h-3.5" />
                    {res.id}
                  </span>
                  <StatusBadge status={res.status} />
                </div>
                <h3 className="text-sm font-bold text-white">{res.name}</h3>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Category: <span className="font-mono text-slate-300">{res.category}</span> • Station: {res.station_name || res.station_id}
                </p>

                <div className="grid grid-cols-3 gap-2 mt-3 text-[11px] font-mono">
                  <div className="p-2 rounded bg-[#080d18] border border-slate-800">
                    <span className="text-slate-500 block">Fuel/Batt</span>
                    <span className={res.fuel_battery_pct < 30 ? 'text-rose-400 font-bold' : 'text-emerald-400 font-bold'}>
                      {res.fuel_battery_pct}%
                    </span>
                  </div>
                  <div className="p-2 rounded bg-[#080d18] border border-slate-800">
                    <span className="text-slate-500 block">Readiness</span>
                    <span className="text-slate-200 font-bold">{res.equipment_readiness_pct}%</span>
                  </div>
                  <div className="p-2 rounded bg-[#080d18] border border-slate-800">
                    <span className="text-slate-500 block">Crew / Cap</span>
                    <span className="text-slate-200 font-bold">{res.crew_size} / {res.rescue_capacity}</span>
                  </div>
                </div>

                {res.current_incident_id && (
                  <div className="mt-2.5 text-[11px] font-mono text-cyan-300">
                    Assigned Incident: <strong>{res.current_incident_id}</strong>
                  </div>
                )}
              </div>

              {canManage && (
                <div className="pt-2 border-t border-slate-800 flex items-center justify-between gap-2 text-[11px] font-mono">
                  <button
                    onClick={() => refuel(res.id)}
                    className="px-2.5 py-1 rounded bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300"
                  >
                    Restock 100%
                  </button>
                  <button
                    onClick={() => toggleMaintenance(res.id, isMaint)}
                    className={`px-2.5 py-1 rounded border flex items-center gap-1 ${
                      isMaint
                        ? 'bg-emerald-950/60 border-emerald-700 text-emerald-300'
                        : 'bg-slate-900 hover:bg-rose-950 border-slate-700 text-slate-300'
                    }`}
                  >
                    <Wrench className="w-3 h-3" />
                    <span>{isMaint ? 'End Maintenance' : 'Maintenance'}</span>
                  </button>
                </div>
              )}
            </Panel>
          );
        })}
      </div>
    </motion.div>
  );
};

