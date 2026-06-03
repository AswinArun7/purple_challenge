"""
Anomaly Detection Engine.

Monitors the event stream for operational anomalies:
  - Queue congestion (billing counter overload)
  - Footfall spikes (unusual surge in a zone)
  - Dwell anomalies (customers stuck unusually long)
  - Low activity zones (dead zones)
  - Zone overcrowding

Each anomaly generates a structured Alert with severity and recommendation.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from enum import Enum
from collections import deque
import statistics
import uuid
import logging

logger = logging.getLogger(__name__)


class AlertSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class AlertType(str, Enum):
    QUEUE_CONGESTION = "QUEUE_CONGESTION"
    FOOTFALL_SPIKE = "FOOTFALL_SPIKE"
    DWELL_ANOMALY = "DWELL_ANOMALY"
    LOW_ACTIVITY = "LOW_ACTIVITY"
    ZONE_OVERCROWDING = "ZONE_OVERCROWDING"
    SYSTEM_ALERT = "SYSTEM_ALERT"


@dataclass
class AnomalyAlert:
    """Structured alert from the anomaly detection engine."""
    alert_id: str = field(default_factory=lambda: f"alert_{uuid.uuid4().hex[:8]}")
    alert_type: AlertType = AlertType.SYSTEM_ALERT
    severity: AlertSeverity = AlertSeverity.LOW
    zone: Optional[str] = None
    message: str = ""
    recommendation: str = ""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    resolved: bool = False
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "alert_id": self.alert_id,
            "alert_type": self.alert_type.value,
            "severity": self.severity.value,
            "zone": self.zone,
            "message": self.message,
            "recommendation": self.recommendation,
            "timestamp": self.timestamp.isoformat(),
            "resolved": self.resolved,
            "metadata": self.metadata,
        }


class AnomalyDetector:
    """
    Real-time anomaly detection engine using statistical thresholds.

    Rules:
      - Queue > 8: CRITICAL queue alert
      - Queue > 5: HIGH queue alert
      - Footfall > mean + 2*std: FOOTFALL_SPIKE
      - Customer dwell in one zone > 12 min: DWELL_ANOMALY
      - Zone empty for > 20 min during store hours: LOW_ACTIVITY
      - Any zone count > 15: ZONE_OVERCROWDING
    """

    QUEUE_CRITICAL_THRESHOLD = 8
    QUEUE_HIGH_THRESHOLD = 5
    DWELL_ANOMALY_THRESHOLD = 12.0       # minutes
    LOW_ACTIVITY_THRESHOLD = 20.0        # minutes with 0 visitors
    OVERCROWDING_THRESHOLD = 15          # simultaneous customers in zone
    FOOTFALL_SPIKE_SIGMA = 2.0           # standard deviations above mean

    def __init__(self):
        self._alerts: List[AnomalyAlert] = []
        self._footfall_history: deque = deque(maxlen=24)  # 24 hourly samples
        self._zone_last_active: Dict[str, datetime] = {}
        logger.info("AnomalyDetector initialized")

    def check_queue(self, queue_length: int, zone: str = "Billing") -> Optional[AnomalyAlert]:
        if queue_length >= self.QUEUE_CRITICAL_THRESHOLD:
            alert = AnomalyAlert(
                alert_type=AlertType.QUEUE_CONGESTION,
                severity=AlertSeverity.CRITICAL,
                zone=zone,
                message=f"Critical queue congestion detected at {zone}. "
                        f"{queue_length} customers waiting.",
                recommendation="Immediately open an additional billing counter. "
                               "Deploy floor staff to guide customers.",
                metadata={"queue_length": queue_length},
            )
            self._alerts.append(alert)
            return alert

        elif queue_length >= self.QUEUE_HIGH_THRESHOLD:
            alert = AnomalyAlert(
                alert_type=AlertType.QUEUE_CONGESTION,
                severity=AlertSeverity.HIGH,
                zone=zone,
                message=f"Queue building up at {zone}. {queue_length} customers waiting.",
                recommendation="Alert cashier to expedite billing. Consider opening express lane.",
                metadata={"queue_length": queue_length},
            )
            self._alerts.append(alert)
            return alert

        return None

    def check_footfall_spike(
        self, current_count: int, zone: Optional[str] = None
    ) -> Optional[AnomalyAlert]:
        self._footfall_history.append(current_count)
        if len(self._footfall_history) < 3:
            return None

        mean = statistics.mean(self._footfall_history)
        std = statistics.stdev(self._footfall_history) if len(self._footfall_history) > 1 else 1
        threshold = mean + self.FOOTFALL_SPIKE_SIGMA * std

        if current_count > threshold:
            alert = AnomalyAlert(
                alert_type=AlertType.FOOTFALL_SPIKE,
                severity=AlertSeverity.HIGH,
                zone=zone,
                message=f"Footfall spike detected{' in ' + zone if zone else ''}. "
                        f"Current: {current_count}, Expected: ~{int(mean)}",
                recommendation="Ensure adequate staffing levels. Consider dynamic pricing or "
                               "promotional announcements to distribute traffic.",
                metadata={"current": current_count, "baseline": round(mean, 1)},
            )
            self._alerts.append(alert)
            return alert

        return None

    def check_dwell_anomaly(
        self, customer_id: str, zone: str, dwell_minutes: float
    ) -> Optional[AnomalyAlert]:
        if dwell_minutes > self.DWELL_ANOMALY_THRESHOLD:
            alert = AnomalyAlert(
                alert_type=AlertType.DWELL_ANOMALY,
                severity=AlertSeverity.MEDIUM,
                zone=zone,
                message=f"Customer {customer_id} has been in {zone} for "
                        f"{dwell_minutes:.1f} minutes (threshold: {self.DWELL_ANOMALY_THRESHOLD} min).",
                recommendation="Send a floor associate to assist the customer. "
                               "They may need product guidance.",
                metadata={"customer_id": customer_id, "dwell_minutes": round(dwell_minutes, 2)},
            )
            self._alerts.append(alert)
            return alert
        return None

    def check_low_activity(
        self, zone: str, current_count: int, timestamp: datetime
    ) -> Optional[AnomalyAlert]:
        if current_count > 0:
            self._zone_last_active[zone] = timestamp
            return None

        if zone not in self._zone_last_active:
            self._zone_last_active[zone] = timestamp
            return None

        idle_minutes = (timestamp - self._zone_last_active[zone]).total_seconds() / 60.0
        if idle_minutes > self.LOW_ACTIVITY_THRESHOLD:
            alert = AnomalyAlert(
                alert_type=AlertType.LOW_ACTIVITY,
                severity=AlertSeverity.LOW,
                zone=zone,
                message=f"Low activity detected in {zone}. "
                        f"No customers for {idle_minutes:.0f} minutes.",
                recommendation="Review product display and signage. "
                               "Consider promotional activity to drive traffic.",
                metadata={"idle_minutes": round(idle_minutes, 1)},
            )
            self._alerts.append(alert)
            self._zone_last_active[zone] = timestamp  # Reset timer
            return alert

        return None

    def get_active_alerts(self) -> List[AnomalyAlert]:
        return [a for a in self._alerts if not a.resolved]

    def get_all_alerts(self) -> List[AnomalyAlert]:
        return list(self._alerts)

    def resolve_alert(self, alert_id: str) -> bool:
        for alert in self._alerts:
            if alert.alert_id == alert_id:
                alert.resolved = True
                return True
        return False

    def clear_resolved(self):
        self._alerts = [a for a in self._alerts if not a.resolved]
