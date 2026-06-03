"""
Mock Data Service for Purplle Store Intelligence System.

Provides rich, realistic mock data for all API endpoints.
This simulates a full day's worth of store operation data.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any
import random
import uuid

# ─── Store Configuration ──────────────────────────────────────────────────────
STORE_NAME = "Purplle Beauty Store — MG Road, Bengaluru"
ZONES = ["Skincare", "Makeup", "Haircare", "Fragrance", "Personal Care", "Billing"]

# Realistic zone visit stats based on a typical beauty retail store
ZONE_CONFIG = {
    "Skincare":      {"visits": 284, "avg_dwell": 3.4, "peak_hour": 17, "color": "#8B5CF6"},
    "Makeup":        {"visits": 165, "avg_dwell": 2.1, "peak_hour": 16, "color": "#EC4899"},
    "Haircare":      {"visits": 120, "avg_dwell": 1.8, "peak_hour": 11, "color": "#06B6D4"},
    "Fragrance":     {"visits": 98,  "avg_dwell": 2.8, "peak_hour": 18, "color": "#F59E0B"},
    "Personal Care": {"visits": 75,  "avg_dwell": 1.5, "peak_hour": 14, "color": "#10B981"},
    "Billing":       {"visits": 847, "avg_dwell": 4.2, "peak_hour": 18, "color": "#EF4444"},
}

# Hourly footfall pattern (realistic for a retail store 9am-10pm)
HOURLY_FOOTFALL = {
    9: 42, 10: 78, 11: 112, 12: 134, 13: 98,
    14: 156, 15: 143, 16: 98, 17: 165, 18: 187,
    19: 152, 20: 89, 21: 45, 22: 20
}

YESTERDAY_FOOTFALL = {
    9: 38, 10: 65, 11: 98, 12: 118, 13: 85,
    14: 142, 15: 135, 16: 88, 17: 148, 18: 165,
    19: 138, 20: 75, 21: 38, 22: 15
}


def get_today_date() -> datetime:
    return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)


def get_dashboard_data() -> Dict[str, Any]:
    """Main dashboard KPI data."""
    total_footfall = sum(HOURLY_FOOTFALL.values())
    yesterday_total = sum(YESTERDAY_FOOTFALL.values())
    footfall_change = round(((total_footfall - yesterday_total) / yesterday_total) * 100, 1)

    current_hour = datetime.now().hour
    hours_so_far = list(HOURLY_FOOTFALL.keys())
    past_hours = [h for h in hours_so_far if h <= current_hour]

    return {
        "store_name": STORE_NAME,
        "date": datetime.now().strftime("%A, %d %B %Y"),
        "timestamp": datetime.now().isoformat(),
        "kpis": {
            "total_footfall_today": sum(HOURLY_FOOTFALL[h] for h in past_hours),
            "footfall_change_pct": footfall_change,
            "active_customers": random.randint(18, 32),
            "avg_dwell_time": 8.4,
            "dwell_change_pct": 12.5,
            "queue_length": random.randint(3, 9),
            "queue_threshold": 8,
            "total_alerts": 4,
            "critical_alerts": 1,
            "conversion_rate": 73.2,
            "revenue_estimate": 142800,
        },
        "footfall_trend": [
            {
                "hour": f"{h:02d}:00",
                "today": HOURLY_FOOTFALL[h],
                "yesterday": YESTERDAY_FOOTFALL[h],
            }
            for h in sorted(HOURLY_FOOTFALL.keys())
            if h <= current_hour
        ],
        "zone_occupancy": [
            {
                "zone": zone,
                "current_count": random.randint(2, 18),
                "capacity": 25,
                "color": ZONE_CONFIG[zone]["color"],
            }
            for zone in ZONES
        ],
        "dwell_by_zone": [
            {
                "zone": zone,
                "avg_dwell": ZONE_CONFIG[zone]["avg_dwell"],
                "visits": ZONE_CONFIG[zone]["visits"],
                "color": ZONE_CONFIG[zone]["color"],
            }
            for zone in ZONES
        ],
    }


def get_footfall_data() -> Dict[str, Any]:
    """Detailed footfall analytics."""
    current_hour = datetime.now().hour
    return {
        "total_today": sum(v for h, v in HOURLY_FOOTFALL.items() if h <= current_hour),
        "total_yesterday": sum(YESTERDAY_FOOTFALL.values()),
        "peak_hour": "18:00",
        "peak_count": 187,
        "avg_hourly": round(sum(HOURLY_FOOTFALL.values()) / len(HOURLY_FOOTFALL), 1),
        "hourly_data": [
            {
                "hour": f"{h:02d}:00",
                "entries": HOURLY_FOOTFALL[h],
                "exits": max(0, HOURLY_FOOTFALL[h] - random.randint(5, 15)),
                "yesterday": YESTERDAY_FOOTFALL[h],
            }
            for h in sorted(HOURLY_FOOTFALL.keys())
        ],
        "weekly_trend": [
            {"day": day, "count": random.randint(600, 980)}
            for day in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        ],
    }


def get_customers_data(page: int = 1, page_size: int = 20) -> Dict[str, Any]:
    """Customer tracking data with journey paths."""
    random.seed(42)  # reproducible mock
    now = datetime.now()
    today_start = now.replace(hour=9, minute=0, second=0, microsecond=0)

    customers = []
    total = 87

    for i in range(1, total + 1):
        entry_offset = random.randint(0, 8 * 60)  # 0-8 hours after opening
        entry_time = today_start + timedelta(minutes=entry_offset)
        dwell = random.uniform(4, 35)
        exit_time = entry_time + timedelta(minutes=dwell)
        is_active = exit_time > now

        num_zones = random.randint(1, 4)
        journey = random.sample(ZONES[:-1], min(num_zones, len(ZONES) - 1))
        if not is_active:
            journey.append("Billing")
        current_zone = journey[-1] if is_active else None

        customers.append({
            "customer_id": f"CUST-{i:04d}",
            "track_id": 1000 + i,
            "entry_time": entry_time.isoformat(),
            "exit_time": None if is_active else exit_time.isoformat(),
            "dwell_time": round(dwell, 1),
            "journey_path": journey,
            "current_zone": current_zone,
            "status": "IN_STORE" if is_active else "EXITED",
            "zones_visited": len(journey),
        })

    customers.sort(key=lambda x: x["entry_time"], reverse=True)
    start = (page - 1) * page_size
    end = start + page_size

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "active_count": sum(1 for c in customers if c["status"] == "IN_STORE"),
        "customers": customers[start:end],
    }


def get_alerts_data() -> Dict[str, Any]:
    """Active and historical alerts."""
    now = datetime.now()

    alerts = [
        {
            "alert_id": "alert_001",
            "alert_type": "QUEUE_CONGESTION",
            "severity": "CRITICAL",
            "zone": "Billing",
            "message": "Critical queue congestion at Billing Counter. 12 customers waiting.",
            "recommendation": "Immediately open additional billing counter. Deploy floor staff.",
            "timestamp": (now - timedelta(minutes=8)).isoformat(),
            "resolved": False,
            "time_ago": "8 minutes ago",
        },
        {
            "alert_id": "alert_002",
            "alert_type": "FOOTFALL_SPIKE",
            "severity": "HIGH",
            "zone": "Skincare",
            "message": "Footfall spike detected in Skincare. 47 customers in last 30 min (2.3σ above mean).",
            "recommendation": "Ensure adequate staffing in Skincare. Check product availability.",
            "timestamp": (now - timedelta(minutes=22)).isoformat(),
            "resolved": False,
            "time_ago": "22 minutes ago",
        },
        {
            "alert_id": "alert_003",
            "alert_type": "DWELL_ANOMALY",
            "severity": "MEDIUM",
            "zone": "Fragrance",
            "message": "Customer CUST-0042 has been in Fragrance for 14.3 minutes.",
            "recommendation": "Send floor associate to assist. Customer may need product guidance.",
            "timestamp": (now - timedelta(minutes=14)).isoformat(),
            "resolved": False,
            "time_ago": "14 minutes ago",
        },
        {
            "alert_id": "alert_004",
            "alert_type": "LOW_ACTIVITY",
            "severity": "LOW",
            "zone": "Haircare",
            "message": "Low activity in Haircare zone for 24 minutes.",
            "recommendation": "Review product display and signage. Consider promotional activity.",
            "timestamp": (now - timedelta(minutes=24)).isoformat(),
            "resolved": False,
            "time_ago": "24 minutes ago",
        },
        {
            "alert_id": "alert_005",
            "alert_type": "QUEUE_CONGESTION",
            "severity": "HIGH",
            "zone": "Billing",
            "message": "Queue at Billing exceeded 6 customers.",
            "recommendation": "Alert cashier to expedite billing.",
            "timestamp": (now - timedelta(hours=1, minutes=15)).isoformat(),
            "resolved": True,
            "time_ago": "1h 15m ago",
        },
        {
            "alert_id": "alert_006",
            "alert_type": "FOOTFALL_SPIKE",
            "severity": "HIGH",
            "zone": None,
            "message": "Store-wide footfall spike. 187 customers in peak hour (18:00-19:00).",
            "recommendation": "All stations on high alert. Ensure checkout efficiency.",
            "timestamp": (now - timedelta(hours=2)).isoformat(),
            "resolved": True,
            "time_ago": "2 hours ago",
        },
    ]

    return {
        "total": len(alerts),
        "active": sum(1 for a in alerts if not a["resolved"]),
        "resolved": sum(1 for a in alerts if a["resolved"]),
        "by_severity": {
            "CRITICAL": sum(1 for a in alerts if a["severity"] == "CRITICAL" and not a["resolved"]),
            "HIGH": sum(1 for a in alerts if a["severity"] == "HIGH" and not a["resolved"]),
            "MEDIUM": sum(1 for a in alerts if a["severity"] == "MEDIUM" and not a["resolved"]),
            "LOW": sum(1 for a in alerts if a["severity"] == "LOW" and not a["resolved"]),
        },
        "alerts": alerts,
    }


def get_heatmap_data() -> Dict[str, Any]:
    """Zone heatmap and spatial analytics data."""
    zone_density = [
        {"zone": "Skincare",      "x": 0,   "y": 0,   "w": 40, "h": 50, "intensity": 0.89, "count": 284, "color": "#8B5CF6"},
        {"zone": "Makeup",        "x": 40,  "y": 0,   "w": 30, "h": 50, "intensity": 0.65, "count": 165, "color": "#EC4899"},
        {"zone": "Haircare",      "x": 70,  "y": 0,   "w": 30, "h": 50, "intensity": 0.47, "count": 120, "color": "#06B6D4"},
        {"zone": "Fragrance",     "x": 0,   "y": 50,  "w": 25, "h": 50, "intensity": 0.38, "count": 98,  "color": "#F59E0B"},
        {"zone": "Personal Care", "x": 25,  "y": 50,  "w": 45, "h": 50, "intensity": 0.29, "count": 75,  "color": "#10B981"},
        {"zone": "Billing",       "x": 70,  "y": 50,  "w": 30, "h": 50, "intensity": 1.00, "count": 847, "color": "#EF4444"},
    ]

    return {
        "store_dimensions": {"width": 100, "height": 100},  # percentage units
        "zones": zone_density,
        "most_visited": sorted(zone_density, key=lambda z: z["count"], reverse=True)[:3],
        "least_visited": sorted(zone_density, key=lambda z: z["count"])[:2],
        "engagement_by_zone": [
            {
                "zone": zone,
                "engagement_score": round(
                    min(ZONE_CONFIG[zone]["visits"] / 200.0, 1.0) * 40 +
                    min(ZONE_CONFIG[zone]["avg_dwell"] / 5.0, 1.0) * 60, 1
                ),
                "visits": ZONE_CONFIG[zone]["visits"],
                "avg_dwell": ZONE_CONFIG[zone]["avg_dwell"],
                "peak_hour": f"{ZONE_CONFIG[zone]['peak_hour']:02d}:00",
            }
            for zone in ZONES
        ],
    }


def get_insights_data() -> Dict[str, Any]:
    """AI Store Manager insights — rule-based, LLM-ready."""
    now = datetime.now()
    total_footfall = sum(HOURLY_FOOTFALL.values())
    yesterday_total = sum(YESTERDAY_FOOTFALL.values())
    change_pct = round(((total_footfall - yesterday_total) / yesterday_total) * 100, 1)

    return {
        "generated_at": now.isoformat(),
        "model": "PurplleAI-StoreManager v1.0 (Rule Engine)",
        "store_summary": {
            "title": "📊 Daily Store Performance Summary",
            "date": now.strftime("%A, %d %B %Y"),
            "highlights": [
                f"Footfall {'increased' if change_pct > 0 else 'decreased'} {abs(change_pct)}% vs yesterday — {total_footfall} total visitors",
                "Peak hour: 18:00–19:00 with 187 customers",
                "Queue congestion detected twice at Billing — resolved within 12 minutes each time",
                "Skincare section attracted maximum engagement — 284 visits, avg dwell 3.4 min",
                "Fragrance zone showing high purchase intent — avg dwell 2.8 min",
                "Haircare underperforming — only 120 visits vs 180 target",
            ],
            "overall_rating": "B+",
            "sentiment": "positive",
        },
        "zone_intelligence": [
            {
                "zone": "Skincare",
                "icon": "✨",
                "insight": "Top-performing zone. 284 visits with 3.4 min avg dwell indicates strong product engagement. Consider expanding display area or adding a beauty advisor.",
                "action": "Schedule a product demonstration event this weekend.",
                "visits": 284,
                "avg_dwell": 3.4,
                "trend": "up",
                "trend_pct": 18,
                "performance": "excellent",
            },
            {
                "zone": "Makeup",
                "icon": "💄",
                "insight": "Good traffic but dwell time (2.1 min) is below optimal. Customers may not be finding what they need quickly.",
                "action": "Improve product categorization and add 'New Arrivals' signage.",
                "visits": 165,
                "avg_dwell": 2.1,
                "trend": "stable",
                "trend_pct": 3,
                "performance": "good",
            },
            {
                "zone": "Haircare",
                "icon": "💇",
                "insight": "Zone is underperforming vs target. Low traffic (120 visits) and short dwell (1.8 min) suggests low product appeal or poor visibility.",
                "action": "Revamp display and run a promotional offer this week.",
                "visits": 120,
                "avg_dwell": 1.8,
                "trend": "down",
                "trend_pct": -8,
                "performance": "needs_attention",
            },
            {
                "zone": "Fragrance",
                "icon": "🌸",
                "insight": "High dwell time (2.8 min) relative to visit count suggests customers are spending quality time but overall traffic is low.",
                "action": "Increase zone visibility with end-cap displays and sampling stations.",
                "visits": 98,
                "avg_dwell": 2.8,
                "trend": "up",
                "trend_pct": 12,
                "performance": "good",
            },
        ],
        "operational_recommendations": [
            {
                "priority": "CRITICAL",
                "icon": "🚨",
                "title": "Open Additional Billing Counter During Peak Hours",
                "description": "Queue congestion was detected at 17:45 and 18:30. Opening a second counter during 17:00–20:00 will reduce wait times by ~60%.",
                "estimated_impact": "Reduce customer wait time from 8 min to 3 min",
            },
            {
                "priority": "HIGH",
                "icon": "👥",
                "title": "Deploy Dedicated Beauty Advisor to Skincare",
                "description": "High traffic zone (284 visits) with strong engagement. A dedicated advisor could increase conversion by an estimated 15–20%.",
                "estimated_impact": "+₹18,000 estimated daily revenue uplift",
            },
            {
                "priority": "MEDIUM",
                "icon": "🎯",
                "title": "Haircare Zone Promotional Campaign",
                "description": "Zone traffic is 33% below target. A 15% discount or product bundle offer could drive traffic.",
                "estimated_impact": "+40 visitors estimated, +₹8,500 revenue",
            },
            {
                "priority": "LOW",
                "icon": "💡",
                "title": "Fragrance Sampling Station",
                "description": "High dwell time indicates interest. A sampling station can convert browsers to buyers.",
                "estimated_impact": "+10% conversion rate in Fragrance zone",
            },
        ],
        "customer_journey_insights": {
            "most_common_path": ["Skincare", "Makeup", "Billing"],
            "avg_zones_per_visit": 2.4,
            "single_zone_visitors_pct": 28.5,
            "multi_zone_visitors_pct": 71.5,
            "popular_sequences": [
                {"path": "Skincare → Makeup → Billing", "count": 89, "pct": 18.2},
                {"path": "Makeup → Skincare → Billing", "count": 67, "pct": 13.7},
                {"path": "Fragrance → Skincare → Billing", "count": 45, "pct": 9.2},
                {"path": "Skincare → Billing", "count": 38, "pct": 7.8},
            ],
        },
        "pipeline_status": {
            "yolo_detector": "ACTIVE (mock)",
            "bytetrack": "ACTIVE (mock)",
            "event_engine": "RUNNING",
            "anomaly_detector": "RUNNING",
            "database": "CONNECTED",
            "last_frame_processed": now.isoformat(),
            "fps": 25,
            "total_events_today": 4821,
        },
    }
