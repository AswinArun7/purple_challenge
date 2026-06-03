import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import Sidebar from './components/Sidebar';
import Dashboard from './pages/Dashboard';
import LiveMonitoring from './pages/LiveMonitoring';
import HeatmapAnalytics from './pages/HeatmapAnalytics';
import CustomerJourney from './pages/CustomerJourney';
import AlertsAnomalies from './pages/AlertsAnomalies';
import AIInsights from './pages/AIInsights';

const App: React.FC = () => {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <div className="app-layout">
          <Sidebar />
          <div className="main-content">
            <Routes>
              <Route path="/"           element={<Dashboard />} />
              <Route path="/monitoring" element={<LiveMonitoring />} />
              <Route path="/heatmap"    element={<HeatmapAnalytics />} />
              <Route path="/journey"    element={<CustomerJourney />} />
              <Route path="/alerts"     element={<AlertsAnomalies />} />
              <Route path="/insights"   element={<AIInsights />} />
            </Routes>
          </div>
        </div>
      </BrowserRouter>
    </ThemeProvider>
  );
};

export default App;
