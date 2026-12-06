import React from 'react';

export const Panel: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div className={`bg-[#0b1220] border border-slate-800/90 rounded-lg shadow-sm ${className}`}>
    {children}
  </div>
);

export const SectionHeader: React.FC<{
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <div className="flex flex-wrap items-center justify-between gap-3 mb-5 pb-3.5 border-b border-slate-800/80">
    <div>
      <h1 className="text-lg sm:text-xl font-bold tracking-tight text-slate-100">{title}</h1>
      {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
    </div>
    {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
  </div>
);

export const StatTile: React.FC<{
  label: string;
  value: string | number;
  sublabel?: string;
  accent?: 'cyan' | 'red' | 'amber' | 'emerald' | 'slate';
}> = ({ label, value, sublabel, accent = 'cyan' }) => {
  const barColor = {
    cyan: 'border-t-cyan-500',
    red: 'border-t-rose-500',
    amber: 'border-t-amber-500',
    emerald: 'border-t-emerald-500',
    slate: 'border-t-slate-500',
  }[accent];

  const valColor = {
    cyan: 'text-slate-100',
    red: 'text-rose-400',
    amber: 'text-amber-300',
    emerald: 'text-emerald-400',
    slate: 'text-slate-200',
  }[accent];

  return (
    <div className={`bg-[#0b1220] border border-slate-800 border-t-2 ${barColor} rounded-lg p-3.5`}>
      <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">{label}</div>
      <div className={`text-2xl font-mono font-bold mt-1 ${valColor}`}>{value}</div>
      {sublabel && <div className="text-[11px] text-slate-500 mt-1">{sublabel}</div>}
    </div>
  );
};

export const PriorityBadge: React.FC<{ priority: string }> = ({ priority }) => {
  const styles: Record<string, string> = {
    P1_CRITICAL: 'bg-rose-950/80 text-rose-300 border-rose-700/70',
    P2_HIGH: 'bg-amber-950/80 text-amber-300 border-amber-700/70',
    P3_MODERATE: 'bg-cyan-950/80 text-cyan-300 border-cyan-700/70',
    P4_LOW: 'bg-slate-900 text-slate-300 border-slate-700',
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono font-semibold border ${styles[priority] || styles.P4_LOW}`}>
      {priority.replace('_', ' ')}
    </span>
  );
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = status.toUpperCase();
  let cls = 'bg-slate-900 text-slate-300 border-slate-700';
  if (['AVAILABLE', 'RESOLVED', 'ACTIVE', 'OPTIMAL', 'HEALTHY'].includes(s)) {
    cls = 'bg-emerald-950/70 text-emerald-300 border-emerald-700/60';
  } else if (['DISPATCHED', 'EN_ROUTE', 'ON_SCENE', 'ASSIGNED', 'SURVEYING', 'LAUNCHED'].includes(s)) {
    cls = 'bg-cyan-950/70 text-cyan-300 border-cyan-700/60';
  } else if (['PROPOSED', 'PRIORITIZED', 'VERIFIED', 'REPORTED', 'GOOD'].includes(s)) {
    cls = 'bg-amber-950/70 text-amber-300 border-amber-700/60';
  } else if (['MAINTENANCE', 'REJECTED', 'DEGRADED', 'OUT_OF_SERVICE'].includes(s)) {
    cls = 'bg-rose-950/70 text-rose-300 border-rose-700/60';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono font-semibold border ${cls}`}>
      {s.replace(/_/g, ' ')}
    </span>
  );
};

export const DataSourceBadge: React.FC<{ source: string }> = ({ source }) => {
  const s = source.toUpperCase();
  const isSim = s.includes('SIMULATED');
  const isLive = s.includes('LIVE');
  const cls = isLive
    ? 'bg-emerald-950/70 text-emerald-300 border-emerald-700/60'
    : isSim
    ? 'bg-amber-950/70 text-amber-300 border-amber-700/60'
    : 'bg-slate-900 text-slate-300 border-slate-700';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono border ${cls}`}>
      {s.replace(/_/g, ' ')}
    </span>
  );
};

