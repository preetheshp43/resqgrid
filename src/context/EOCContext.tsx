import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, getStoredToken, getWebSocketUrl, setStoredToken } from '../api/client';
import {
  AnalyticsSummary,
  AssignmentRecord,
  AuthUser,
  HazardRecord,
  IncidentRecord,
  ResourceRecord,
  StationRecord,
} from '../types/eoc';

interface EOCContextValue {
  user: AuthUser | null;
  authLoading: boolean;
  authError: string | null;
  wsConnected: boolean;
  apiHealthy: boolean;
  loadingData: boolean;
  dataError: string | null;
  incidents: IncidentRecord[];
  resources: ResourceRecord[];
  stations: StationRecord[];
  hazards: HazardRecord[];
  assignments: AssignmentRecord[];
  summary: AnalyticsSummary | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  refreshAll: () => Promise<void>;
}

const EOCContext = createContext<EOCContextValue | undefined>(undefined);

export const EOCProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(true);
  const [authError, setAuthError] = useState<string | null>(null);

  const [wsConnected, setWsConnected] = useState<boolean>(false);
  const [apiHealthy, setApiHealthy] = useState<boolean>(true);
  const [loadingData, setLoadingData] = useState<boolean>(false);
  const [dataError, setDataError] = useState<string | null>(null);

  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [resources, setResources] = useState<ResourceRecord[]>([]);
  const [stations, setStations] = useState<StationRecord[]>([]);
  const [hazards, setHazards] = useState<HazardRecord[]>([]);
  const [assignments, setAssignments] = useState<AssignmentRecord[]>([]);
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);

  const wsRef = useRef<WebSocket | null>(null);

  const refreshAll = useCallback(async () => {
    if (!getStoredToken()) return;
    setLoadingData(true);
    setDataError(null);
    try {
      const [incData, resData, stnData, gisData, asnData, sumData, healthData] = await Promise.all([
        api.listIncidents(),
        api.listResources(),
        api.listStations(),
        api.gisOverview(),
        api.listAssignments(),
        api.analyticsSummary(),
        api.health(),
      ]);
      setIncidents(incData);
      setResources(resData);
      setStations(stnData);
      setHazards(gisData.hazards);
      setAssignments(asnData);
      setSummary(sumData);
      setApiHealthy(healthData.status === 'HEALTHY');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to synchronize EOC operational data.';
      setDataError(msg);
      if (msg.toLowerCase().includes('401') || msg.toLowerCase().includes('expired') || msg.toLowerCase().includes('authentication')) {
        setStoredToken(null);
        setUser(null);
      }
    } finally {
      setLoadingData(false);
    }
  }, []);

  // Verify stored token on mount
  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setAuthLoading(false);
      return;
    }
    api
      .me()
      .then((u) => {
        setUser(u);
      })
      .catch(() => {
        setStoredToken(null);
        setUser(null);
      })
      .finally(() => setAuthLoading(false));
  }, []);

  // Load operational datasets and maintain WebSocket live sync once authenticated
  useEffect(() => {
    if (!user) return;
    refreshAll();

    let closedIntentionally = false;
    let reconnectTimer: number | undefined;

    const connectWs = () => {
      try {
        const ws = new WebSocket(getWebSocketUrl());
        wsRef.current = ws;
        ws.onopen = () => setWsConnected(true);
        ws.onmessage = () => {
          refreshAll();
        };
        ws.onclose = () => {
          setWsConnected(false);
          if (!closedIntentionally) {
            reconnectTimer = window.setTimeout(connectWs, 4000);
          }
        };
        ws.onerror = () => {
          ws.close();
        };
      } catch {
        setWsConnected(false);
      }
    };

    connectWs();
    return () => {
      closedIntentionally = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      if (wsRef.current) wsRef.current.close();
    };
  }, [user, refreshAll]);

  const login = async (username: string, password: string) => {
    setAuthError(null);
    setAuthLoading(true);
    try {
      const resp = await api.login(username, password);
      setStoredToken(resp.access_token);
      setUser(resp.user);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Authentication failed.');
      throw err;
    } finally {
      setAuthLoading(false);
    }
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
    setIncidents([]);
    setResources([]);
    setAssignments([]);
    setSummary(null);
  };

  return (
    <EOCContext.Provider
      value={{
        user,
        authLoading,
        authError,
        wsConnected,
        apiHealthy,
        loadingData,
        dataError,
        incidents,
        resources,
        stations,
        hazards,
        assignments,
        summary,
        login,
        logout,
        refreshAll,
      }}
    >
      {children}
    </EOCContext.Provider>
  );
};

export function useEOC(): EOCContextValue {
  const ctx = useContext(EOCContext);
  if (!ctx) throw new Error('useEOC must be used within EOCProvider');
  return ctx;
}

