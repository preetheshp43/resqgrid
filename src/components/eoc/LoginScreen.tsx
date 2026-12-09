import React, { useState } from 'react';
import { Lock, Shield, AlertCircle, ArrowRight } from 'lucide-react';
import { API_BASE } from '../../api/client';
import { useEOC } from '../../context/EOCContext';

const DEMO_ROLES = [
  { label: 'Incident Commander', user: 'commander', pass: 'Cmdr@ResQ2026', desc: 'Approve dispatches & command operations' },
  { label: 'Operations Officer', user: 'ops', pass: 'Ops@ResQ2026', desc: 'Run optimization, triage & GIS hazards' },
  { label: 'Field Responder', user: 'responder', pass: 'Field@ResQ2026', desc: 'Field status updates & UAV uploads' },
  { label: 'System Admin', user: 'admin', pass: 'Admin@ResQ2026', desc: 'Full administrative & fleet control' },
  { label: 'Medical Officer', user: 'medical', pass: 'Med@ResQ2026', desc: 'Incident updates & triage support' },
  { label: 'Read-Only Observer', user: 'observer', pass: 'Obs@ResQ2026', desc: 'Audit & read-only monitoring' },
];

export const LoginScreen: React.FC<{ onViewOverview?: () => void }> = ({ onViewOverview }) => {
  const { login, authError, authLoading } = useEOC();
  const [username, setUsername] = useState('commander');
  const [password, setPassword] = useState('Cmdr@ResQ2026');
  const [localErr, setLocalErr] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalErr(null);
    try {
      await login(username, password);
    } catch (err) {
      setLocalErr(err instanceof Error ? err.message : 'Unable to reach FastAPI server.');
    }
  };

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden shadow-2xl">
        {/* Left Info Panel */}
        <div className="lg:col-span-5 bg-[#080d18] p-6 sm:p-8 border-b lg:border-b-0 lg:border-r border-slate-800 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2.5 mb-5">
              <div className="w-9 h-9 rounded-lg bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
                <Shield className="w-5 h-5" />
              </div>
              <div>
                <div className="font-mono font-bold text-base tracking-wide text-white">
                  RESQ<span className="text-cyan-400">GRID</span>
                </div>
                <div className="text-[11px] text-slate-400">Emergency Operations Command</div>
              </div>
            </div>

            <h2 className="text-lg font-semibold text-slate-100 mb-2">
              Role-Based Incident Command Access
            </h2>
            <p className="text-xs text-slate-400 leading-relaxed mb-5">
              Authenticate against the FastAPI backend to access live relational incident tracking, Hungarian fleet allocation, NetworkX hazard routing, flood telemetry, and SHA-256 audited command dispatch.
            </p>

            <div className="text-[11px] font-mono uppercase text-slate-400 mb-2">
              Development Seed Accounts (Demo Only)
            </div>
            <div className="space-y-1.5">
              {DEMO_ROLES.map((r) => (
                <button
                  key={r.user}
                  type="button"
                  onClick={() => {
                    setUsername(r.user);
                    setPassword(r.pass);
                  }}
                  className={`w-full text-left px-3 py-2 rounded-md border text-xs transition-colors ${
                    username === r.user
                      ? 'bg-cyan-950/40 border-cyan-500/50 text-cyan-200'
                      : 'bg-slate-900/50 border-slate-800 text-slate-300 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between font-medium">
                    <span>{r.label}</span>
                    <span className="font-mono text-[10px] text-cyan-400">{r.user}</span>
                  </div>
                  <div className="text-[10px] text-slate-500">{r.desc}</div>
                </button>
              ))}
            </div>
          </div>

          {onViewOverview && (
            <button
              type="button"
              onClick={onViewOverview}
              className="mt-6 text-xs font-mono text-slate-400 hover:text-cyan-400 flex items-center gap-1.5"
            >
              <span>View 3D System Overview</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Right Form Panel */}
        <div className="lg:col-span-7 p-6 sm:p-10 flex flex-col justify-center">
          <div className="mb-6">
            <span className="text-[11px] font-mono uppercase tracking-wider text-cyan-400">
              JWT + RBAC Secured Session
            </span>
            <h1 className="text-2xl font-bold text-white mt-1">Operator Sign In</h1>
          </div>

          {(localErr || authError) && (
            <div className="mb-4 p-3 rounded-lg bg-rose-950/60 border border-rose-700/60 text-xs text-rose-200 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <div>
                <div>{localErr || authError}</div>
                <div className="text-[11px] text-rose-300/80 mt-1">
                  Ensure the FastAPI backend is reachable at <code className="font-mono">{API_BASE}</code>.
                </div>
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Operator Username</label>
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-white font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full bg-[#070b14] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-white font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>

            <button
              type="submit"
              disabled={authLoading}
              className="w-full py-2.5 px-4 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white font-semibold text-sm flex items-center justify-center gap-2 transition-colors"
            >
              <Lock className="w-4 h-4" />
              <span>{authLoading ? 'Authenticating...' : 'Authenticate & Enter EOC'}</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};

