import axios from 'axios';
import type {
  DashboardData, FootfallData, CustomersData,
  AlertsData, HeatmapData, InsightsData
} from '../types';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const api = axios.create({
  baseURL: BASE_URL,
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
});

// Request interceptor
api.interceptors.request.use(config => {
  return config;
});

// Response interceptor
api.interceptors.response.use(
  response => response,
  error => {
    console.error('[API Error]', error.message);
    return Promise.reject(error);
  }
);

export const dashboardApi = {
  getDashboard: () => api.get<DashboardData>('/api/dashboard'),
  getFootfall: () => api.get<FootfallData>('/api/footfall'),
  getCustomers: (page = 1, pageSize = 20) =>
    api.get<CustomersData>(`/api/customers?page=${page}&page_size=${pageSize}`),
  getAlerts: () => api.get<AlertsData>('/api/alerts'),
  getHeatmap: () => api.get<HeatmapData>('/api/heatmap'),
  getInsights: () => api.get<InsightsData>('/api/insights'),
};

export default dashboardApi;
