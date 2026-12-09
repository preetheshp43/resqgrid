import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import { HazardRecord, IncidentRecord, ResourceRecord, RouteAnalysisResult, StationRecord } from '../../types/eoc';

interface LiveGISMapProps {
  incidents: IncidentRecord[];
  resources: ResourceRecord[];
  stations?: StationRecord[];
  hazards: HazardRecord[];
  activeRoute?: RouteAnalysisResult | null;
  selectedIncidentId?: string | null;
  onSelectIncident?: (inc: IncidentRecord) => void;
  heightClass?: string;
}

export const LiveGISMap: React.FC<LiveGISMapProps> = ({
  incidents,
  resources,
  stations = [],
  hazards,
  activeRoute = null,
  selectedIncidentId = null,
  onSelectIncident,
  heightClass = 'h-[420px]',
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [12.895, 74.855],
      zoom: 12,
      zoomControl: true,
      attributionControl: true,
    });
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      subdomains: ['a', 'b', 'c'],
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
    layerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerRef.current;
    if (!map || !group) return;
    group.clearLayers();

    // Stations
    stations.forEach((stn) => {
      const icon = L.divIcon({
        html: `<div style="width:20px;height:20px;border-radius:4px;background:#0f172a;border:1.5px solid #64748b;color:#cbd5e1;font-size:10px;display:flex;align-items:center;justify-content:center;font-family:monospace;">HQ</div>`,
        className: '',
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      });
      L.marker([stn.lat, stn.lng], { icon })
        .bindTooltip(`<b>${stn.name}</b><br/>${stn.station_type.toUpperCase()} • ${stn.contact_channel}`)
        .addTo(group);
    });

    // Active Hazards
    hazards
      .filter((h) => h.is_active)
      .forEach((h) => {
        const col = h.risk_level === 'impassable' ? '#f43f5e' : '#f59e0b';
        L.polyline(h.coordinates, { color: col, weight: 5, dashArray: '6,6', opacity: 0.85 })
          .bindPopup(
            `<div style="font-family:monospace;font-size:11px;"><strong>${h.name}</strong><br/>Risk: ${h.risk_level.toUpperCase()}<br/>Source: ${h.data_source}</div>`
          )
          .addTo(group);
        if (h.coordinates[0]) {
          L.circle(h.coordinates[0], { radius: 350, color: col, fillColor: col, fillOpacity: 0.12, weight: 1 }).addTo(group);
        }
      });

    // Computed Route Waypoints (never draw failed/unavailable routes)
    const unavailableStatuses = new Set([
      'NO_PASSABLE_GROUND_ROUTE',
      'WATER_ROUTE_UNAVAILABLE',
      'AERIAL_ROUTE_UNAVAILABLE',
      'INVALID_COORDINATES',
      'UNSUPPORTED_VEHICLE_CATEGORY',
    ]);
    if (activeRoute && !unavailableStatuses.has(activeRoute.route_status) && activeRoute.waypoints.length >= 2) {
      const isWater = activeRoute.route_mode === 'WATER_SIMULATED';
      const isAerial = activeRoute.route_mode === 'AERIAL_SIMULATED';
      const routeColor = isWater ? '#38bdf8' : isAerial ? '#a78bfa' : '#10b981';
      const routeDash = isWater ? '8, 6' : isAerial ? '4, 6' : undefined;
      const routeLabel = isWater
        ? 'Simulated Water Route (Unverified)'
        : isAerial
        ? 'Simulated Aerial Route (Unverified)'
        : 'Ground Road Route';

      L.polyline(activeRoute.waypoints, {
        color: routeColor,
        weight: isAerial ? 3.5 : 4,
        dashArray: routeDash,
        opacity: 0.95,
      })
        .bindTooltip(`<div style="font-family:monospace;font-size:11px;"><strong>${routeLabel}</strong><br/>${activeRoute.safe_distance_km} km</div>`)
        .addTo(group);
    }

    // Incidents
    incidents.forEach((inc) => {
      const isCrit = inc.priority === 'P1_CRITICAL';
      const isHigh = inc.priority === 'P2_HIGH';
      const isResolved = inc.status === 'RESOLVED' || inc.status === 'CLOSED';
      const color = isResolved ? '#64748b' : isCrit ? '#f43f5e' : isHigh ? '#f59e0b' : '#06b6d4';
      const isSelected = selectedIncidentId === inc.id;

      const icon = L.divIcon({
        html: `<div style="width:26px;height:26px;border-radius:50%;background:#080d18;border:2.5px solid ${color};display:flex;align-items:center;justify-content:center;box-shadow:0 0 0 ${isSelected ? '4px rgba(6,182,212,0.35)' : '0'};color:#fff;font-size:10px;font-family:monospace;font-weight:700;">${inc.priority.slice(0, 2)}</div>`,
        className: '',
        iconSize: [26, 26],
        iconAnchor: [13, 13],
      });

      const marker = L.marker([inc.lat, inc.lng], { icon }).addTo(group);
      marker.bindTooltip(
        `<div style="font-family:monospace;font-size:11px;"><b>${inc.id}</b> [${inc.priority}]<br/>${inc.title}<br/>Status: ${inc.status} • Trapped: ${inc.trapped_persons}</div>`
      );
      if (onSelectIncident) {
        marker.on('click', () => onSelectIncident(inc));
      }
    });

    // Resources
    resources.forEach((res) => {
      const isAvail = res.status === 'AVAILABLE';
      const col = isAvail ? '#10b981' : res.status === 'MAINTENANCE' ? '#f43f5e' : '#06b6d4';
      const icon = L.divIcon({
        html: `<div style="width:20px;height:20px;border-radius:4px;background:#0b1220;border:2px solid ${col};color:${col};font-size:9px;display:flex;align-items:center;justify-content:center;font-family:monospace;font-weight:700;">U</div>`,
        className: '',
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      });
      L.marker([res.lat, res.lng], { icon })
        .bindTooltip(`<div style="font-family:monospace;font-size:11px;"><b>${res.id}</b>: ${res.name}<br/>Status: ${res.status} • Fuel: ${res.fuel_battery_pct}%</div>`)
        .addTo(group);
    });
  }, [incidents, resources, stations, hazards, activeRoute, selectedIncidentId, onSelectIncident]);

  return (
    <div className={`relative w-full ${heightClass} rounded-lg overflow-hidden border border-slate-800 bg-[#070b14]`}>
      <div ref={containerRef} className="w-full h-full z-0" />
      <div className="absolute bottom-2.5 left-2.5 z-10 px-2.5 py-1.5 rounded bg-slate-950/90 border border-slate-800 text-[10px] font-mono text-slate-300 flex flex-wrap gap-3">
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-rose-500" /> P1 Critical</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-amber-500" /> P2 High</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-cyan-500" /> P3 Mod</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-sm bg-emerald-500" /> Available Unit</span>
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-rose-500" /> Hazard</span>
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-emerald-400" /> Ground Route</span>
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 border-b-2 border-dashed border-sky-400" /> Sim Water (Unverified)</span>
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 border-b-2 border-dotted border-violet-400" /> Sim Aerial (Unverified)</span>
      </div>
    </div>
  );
};

