import React from 'react';
import { BrowserRouter, Routes, Route, useLocation } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import Sidebar from './components/Sidebar';
import Dashboard from './pages/Dashboard';
import LiveMonitoring from './pages/LiveMonitoring';
import HeatmapAnalytics from './pages/HeatmapAnalytics';
import CustomerJourney from './pages/CustomerJourney';
import AlertsAnomalies from './pages/AlertsAnomalies';
import AIInsights from './pages/AIInsights';
import LandingPage from './pages/LandingPage';

const AppShell: React.FC = () => {
  const location = useLocation();
  const isLanding = location.pathname === '/';

  return (
    <div className="app-layout">
      {!isLanding && <Sidebar />}
      <div className="main-content">
        <Routes>
          <Route path="/"            element={<LandingPage />} />
          <Route path="/dashboard"   element={<Dashboard />} />
          <Route path="/monitoring"  element={<LiveMonitoring />} />
          <Route path="/heatmap"     element={<HeatmapAnalytics />} />
          <Route path="/journey"     element={<CustomerJourney />} />
          <Route path="/alerts"      element={<AlertsAnomalies />} />
          <Route path="/insights"    element={<AIInsights />} />
        </Routes>
      </div>
    </div>
  );
};

const App: React.FC = () => {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AppShell />
      </BrowserRouter>
    </ThemeProvider>
  );
};

export default App;
