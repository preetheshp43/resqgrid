import React, { Component, ErrorInfo, ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { RefreshCw, ShieldAlert } from 'lucide-react';
import { EOCProvider, useEOC } from './context/EOCContext';
import { EOCLayout } from './components/eoc/EOCLayout';
import { LoginScreen } from './components/eoc/LoginScreen';
import { CommandDashboardPage } from './pages/eoc/CommandDashboardPage';
import { IncidentManagementPage } from './pages/eoc/IncidentManagementPage';
import { IncidentActionPlanPage } from './pages/eoc/IncidentActionPlanPage';
import { ResourceOptimizationPage } from './pages/eoc/ResourceOptimizationPage';
import { TacticalGISPage } from './pages/eoc/TacticalGISPage';
import { FloodIntelligencePage } from './pages/eoc/FloodIntelligencePage';
import { UAVReconPage } from './pages/eoc/UAVReconPage';
import { ResourceInventoryPage } from './pages/eoc/ResourceInventoryPage';
import { AnalyticsReportsPage } from './pages/eoc/AnalyticsReportsPage';
import { SystemSettingsPage } from './pages/eoc/SystemSettingsPage';
import { Navbar } from './components/landing/Navbar';
import { HeroSection } from './components/landing/HeroSection';
import { GSAPWorkflowSection } from './components/landing/GSAPWorkflowSection';
import { ArchitectureSection } from './components/landing/ArchitectureSection';
import { ProjectCredits } from './components/landing/ProjectCredits';

interface ErrorBoundaryProps {
  children: ReactNode;
}
interface ErrorBoundaryState {
  hasError: boolean;
  error?: Error;
}

class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  public state: ErrorBoundaryState = { hasError: false };

  public static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('RESQGRID UI caught an error:', error, errorInfo);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col items-center justify-center p-6 text-center font-mono">
          <div className="p-4 rounded-full bg-rose-950/80 border border-rose-500/40 text-rose-400 mb-4">
            <ShieldAlert className="w-10 h-10" />
          </div>
          <h2 className="text-xl font-bold text-white mb-2">RESQGRID DIAGNOSTIC RECOVERY</h2>
          <p className="text-xs text-slate-400 max-w-md mb-6 leading-relaxed">
            {this.state.error?.message}
          </p>
          <button
            onClick={() => {
              this.setState({ hasError: false });
              window.location.reload();
            }}
            className="px-5 py-2.5 rounded-lg bg-cyan-600 text-white font-semibold text-xs uppercase flex items-center gap-2 hover:bg-cyan-500"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Reload Application</span>
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

const OverviewShowcase: React.FC = () => {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen bg-[#050811] text-slate-100">
      <Navbar
        onOpenDashboard={() => navigate('/eoc')}
        activeTab="landing"
        setActiveTab={(tab) => {
          if (tab === 'dashboard') navigate('/eoc');
        }}
      />
      <HeroSection onOpenDashboard={() => navigate('/eoc')} />
      <GSAPWorkflowSection />
      <ArchitectureSection />
      <ProjectCredits />
    </div>
  );
};

const ProtectedEOCGate: React.FC = () => {
  const { user, authLoading } = useEOC();
  const navigate = useNavigate();

  if (authLoading) {
    return (
      <div className="min-h-screen bg-[#070b14] text-slate-300 flex items-center justify-center font-mono text-xs">
        Verifying EOC session...
      </div>
    );
  }

  if (!user) {
    return <LoginScreen onViewOverview={() => navigate('/overview')} />;
  }

  return <EOCLayout />;
};

export const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <EOCProvider>
          <Routes>
            <Route path="/overview" element={<OverviewShowcase />} />
            <Route path="/eoc" element={<ProtectedEOCGate />}>
              <Route index element={<CommandDashboardPage />} />
              <Route path="incidents" element={<IncidentManagementPage />} />
              <Route path="iap" element={<IncidentActionPlanPage />} />
              <Route path="optimize" element={<ResourceOptimizationPage />} />
              <Route path="gis" element={<TacticalGISPage />} />
              <Route path="flood" element={<FloodIntelligencePage />} />
              <Route path="uav" element={<UAVReconPage />} />
              <Route path="fleet" element={<ResourceInventoryPage />} />
              <Route path="analytics" element={<AnalyticsReportsPage />} />
              <Route path="settings" element={<SystemSettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/eoc" replace />} />
          </Routes>
        </EOCProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
};

export default App;
