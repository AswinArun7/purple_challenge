// ─── Dashboard Types ───────────────────────────────────────────────────────
export interface KPIData {
  total_footfall_today: number;
  footfall_change_pct: number;
  active_customers: number;
  avg_dwell_time: number;
  dwell_change_pct: number;
  queue_length: number;
  queue_threshold: number;
  total_alerts: number;
  critical_alerts: number;
  conversion_rate: number;
  revenue_estimate: number;
}

export interface FootfallPoint {
  hour: string;
  today: number;
  yesterday: number;
}

export interface ZoneOccupancy {
  zone: string;
  current_count: number;
  capacity: number;
  color: string;
}

export interface ZoneDwell {
  zone: string;
  avg_dwell: number;
  visits: number;
  color: string;
}

export interface DashboardData {
  store_name: string;
  date: string;
  timestamp: string;
  kpis: KPIData;
  footfall_trend: FootfallPoint[];
  zone_occupancy: ZoneOccupancy[];
  dwell_by_zone: ZoneDwell[];
}

// ─── Footfall Types ─────────────────────────────────────────────────────────
export interface HourlyFootfall {
  hour: string;
  entries: number;
  exits: number;
  yesterday: number;
}

export interface FootfallData {
  total_today: number;
  total_yesterday: number;
  peak_hour: string;
  peak_count: number;
  avg_hourly: number;
  hourly_data: HourlyFootfall[];
  weekly_trend: { day: string; count: number }[];
}

// ─── Customer Types ─────────────────────────────────────────────────────────
export interface Customer {
  customer_id: string;
  track_id: number;
  entry_time: string;
  exit_time: string | null;
  dwell_time: number;
  journey_path: string[];
  current_zone: string | null;
  status: 'IN_STORE' | 'EXITED';
  zones_visited: number;
}

export interface CustomersData {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  active_count: number;
  customers: Customer[];
}

// ─── Alert Types ─────────────────────────────────────────────────────────────
export type AlertSeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
export type AlertType =
  | 'QUEUE_CONGESTION'
  | 'FOOTFALL_SPIKE'
  | 'DWELL_ANOMALY'
  | 'LOW_ACTIVITY'
  | 'ZONE_OVERCROWDING'
  | 'SYSTEM_ALERT';

export interface Alert {
  alert_id: string;
  alert_type: AlertType;
  severity: AlertSeverity;
  zone: string | null;
  message: string;
  recommendation: string;
  timestamp: string;
  resolved: boolean;
  time_ago: string;
}

export interface AlertsData {
  total: number;
  active: number;
  resolved: number;
  by_severity: Record<AlertSeverity, number>;
  alerts: Alert[];
}

// ─── Heatmap Types ───────────────────────────────────────────────────────────
export interface ZoneDensity {
  zone: string;
  x: number;
  y: number;
  w: number;
  h: number;
  intensity: number;
  count: number;
  color: string;
}

export interface ZoneEngagement {
  zone: string;
  engagement_score: number;
  visits: number;
  avg_dwell: number;
  peak_hour: string;
}

export interface HeatmapData {
  store_dimensions: { width: number; height: number };
  zones: ZoneDensity[];
  most_visited: ZoneDensity[];
  least_visited: ZoneDensity[];
  engagement_by_zone: ZoneEngagement[];
}

// ─── Insights Types ──────────────────────────────────────────────────────────
export interface ZoneInsight {
  zone: string;
  icon: string;
  insight: string;
  action: string;
  visits: number;
  avg_dwell: number;
  trend: 'up' | 'down' | 'stable';
  trend_pct: number;
  performance: 'excellent' | 'good' | 'needs_attention';
}

export interface Recommendation {
  priority: AlertSeverity;
  icon: string;
  title: string;
  description: string;
  estimated_impact: string;
}

export interface InsightsData {
  generated_at: string;
  model: string;
  store_summary: {
    title: string;
    date: string;
    highlights: string[];
    overall_rating: string;
    sentiment: string;
  };
  zone_intelligence: ZoneInsight[];
  operational_recommendations: Recommendation[];
  customer_journey_insights: {
    most_common_path: string[];
    avg_zones_per_visit: number;
    single_zone_visitors_pct: number;
    multi_zone_visitors_pct: number;
    popular_sequences: { path: string; count: number; pct: number }[];
  };
  pipeline_status: Record<string, string | number>;
}

// ─── API State ───────────────────────────────────────────────────────────────
export interface ApiState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
}
