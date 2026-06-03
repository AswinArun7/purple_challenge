"""
backend/app/services/pos_correlation.py
========================================
POS Transaction Correlation Engine

Links point-of-sale transactions to visitor sessions.

Challenge Rule:
  A visitor is counted as "converted" if they were present in the
  BILLING zone within 5 minutes BEFORE the transaction timestamp.

Input:
  - pos_transactions.csv (columns: transaction_id, store_id, timestamp, amount_inr)
  - SessionRecord objects from SessionEngine

Output:
  - SessionRecord.purchase_completed = True for matched sessions
  - ConversionStats summary

CSV Format (expected):
  transaction_id,store_id,timestamp,amount_inr
  TXN_001,STORE_BLR_002,2026-06-01T10:15:00Z,850.00
  TXN_002,STORE_BLR_002,2026-06-01T10:22:00Z,1200.00

Matching algorithm:
  For each POS transaction T at time t:
    - Find all sessions S where:
        billing_reached=True
        AND S.zone entered BILLING in range [t - 5min, t]
    - If multiple sessions match → assign to session with billing closest to t
    - Mark S.purchase_completed = True
    - Remove matched session from candidate pool (1 transaction → 1 session)

If pos_transactions.csv is not available, ConversionStats reflects 0 purchases
and conversion_rate comes from billing_reached sessions (proxy conversion).
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.services.session_engine import SessionRecord, _parse_ts

logger = logging.getLogger(__name__)

# Correlation window: visitor must have been in billing within N minutes before purchase
BILLING_WINDOW_MINUTES: int = 5

DEFAULT_POS_CSV: str = "dataset_new/pos/pos_transactions.csv"
import os
if not os.path.exists(DEFAULT_POS_CSV):
    DEFAULT_POS_CSV = "data/pos_transactions.csv"


# ─── POS Transaction ──────────────────────────────────────────────────────────

@dataclass
class POSTransaction:
    transaction_id: str
    store_id: str
    timestamp: datetime
    amount_inr: float


# ─── Conversion Stats ─────────────────────────────────────────────────────────

@dataclass
class ConversionStats:
    total_transactions:     int = 0
    matched_transactions:   int = 0
    unmatched_transactions: int = 0
    converted_visitors:     int = 0
    unique_visitors:        int = 0
    conversion_rate_pct:    float = 0.0
    total_revenue_inr:      float = 0.0
    avg_basket_inr:         float = 0.0
    pos_file_loaded:        bool = False
    pos_file_path:          str = ""
    correlation_confidence: str = "NO_DATA"  # HIGH/MEDIUM/LOW/NO_DATA
    correlation_assumptions: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "total_transactions": self.total_transactions,
            "matched_transactions": self.matched_transactions,
            "unmatched_transactions": self.unmatched_transactions,
            "converted_visitors": self.converted_visitors,
            "unique_visitors": self.unique_visitors,
            "conversion_rate_pct": round(self.conversion_rate_pct, 2),
            "total_revenue_inr": round(self.total_revenue_inr, 2),
            "avg_basket_inr": round(self.avg_basket_inr, 2),
            "pos_file_loaded": self.pos_file_loaded,
            "pos_file_path": self.pos_file_path,
            "correlation_confidence": self.correlation_confidence,
            "correlation_assumptions": self.correlation_assumptions,
        }


# ─── POS Loader ──────────────────────────────────────────────────────────────

def load_pos_transactions(
    csv_path: str = DEFAULT_POS_CSV,
    store_id_filter: Optional[str] = None,
) -> List[POSTransaction]:
    """
    Load POS transactions from CSV file.
    Supports both traditional and new schemas.
    Returns empty list if file not found (graceful degradation).
    """
    path = Path(csv_path)
    if not path.exists():
        logger.warning("POS CSV not found at %s — conversion will use billing proxy", csv_path)
        return []

    transactions: List[POSTransaction] = []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                store = (row.get("store_id") or "").strip()
                if store_id_filter and store != store_id_filter:
                    continue
                
                # Resolve transaction_id / order_id
                tx_id = (row.get("transaction_id") or row.get("order_id") or row.get("invoice_number") or "").strip()
                if not tx_id:
                    continue

                # Resolve amount
                amount_str = row.get("amount_inr") or row.get("total_amount") or row.get("amount") or "0"
                try:
                    amount = float(amount_str.strip())
                except ValueError:
                    amount = 0.0

                # Resolve timestamp
                ts = None
                try:
                    if "timestamp" in row and row["timestamp"]:
                        ts = _parse_ts(row["timestamp"].strip())
                    elif "order_date" in row and "order_time" in row:
                        date_str = row["order_date"].strip()
                        time_str = row["order_time"].strip()
                        # try various formats
                        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
                            try:
                                dt = datetime.strptime(date_str, fmt)
                                break
                            except ValueError:
                                continue
                        else:
                            logger.warning("Could not parse order_date format: %s", date_str)
                            continue

                        # Parse time format HH:MM:SS
                        t_parts = time_str.split(":")
                        h, m, s = 0, 0, 0
                        if len(t_parts) >= 2:
                            h, m = int(t_parts[0]), int(t_parts[1])
                        if len(t_parts) >= 3:
                            s = int(t_parts[2])
                        
                        ts = datetime(dt.year, dt.month, dt.day, h, m, s, tzinfo=timezone.utc)
                except Exception as exc:
                    logger.warning("Failed to parse timestamp for row %s: %s", row, exc)
                    continue

                if ts is not None:
                    transactions.append(POSTransaction(
                        transaction_id=tx_id,
                        store_id=store,
                        timestamp=ts,
                        amount_inr=amount,
                    ))

        logger.info("Loaded %d POS transactions from %s", len(transactions), csv_path)
    except Exception as exc:
        logger.error("Failed to read POS CSV %s: %s", csv_path, exc)

    return transactions


# ─── Correlation Engine ──────────────────────────────────────────────────────

class POSCorrelationEngine:
    """
    Correlates POS transactions with visitor sessions.

    Call correlate() after sessions are built to mark purchase_completed.
    """

    def __init__(
        self,
        billing_window_minutes: int = BILLING_WINDOW_MINUTES,
        pos_csv_path: str = DEFAULT_POS_CSV,
    ):
        self.billing_window = timedelta(minutes=billing_window_minutes)
        self.pos_csv_path = pos_csv_path

    def correlate(
        self,
        sessions: List[SessionRecord],
        transactions: Optional[List[POSTransaction]] = None,
        store_id: str = "STORE_BLR_002",
    ) -> ConversionStats:
        """Match POS transactions to visitor sessions. Mutates session.purchase_completed = True for matched sessions.

        If no POS data available, uses billing_reached as proxy conversion.
        """
        stats = ConversionStats(
            unique_visitors=len({s.visitor_id for s in sessions}),
        )

        # Load transactions if not provided
        if transactions is None:
            # Try to load with store_id filter first
            transactions = load_pos_transactions(self.pos_csv_path, store_id)
            # If no transactions match this store_id filter, but the POS CSV exists, load all transactions to perform ambiguous correlation
            if not transactions and Path(self.pos_csv_path).exists():
                transactions = load_pos_transactions(self.pos_csv_path, None)
            stats.pos_file_loaded = bool(transactions)
            stats.pos_file_path = self.pos_csv_path
        else:
            stats.pos_file_loaded = bool(transactions)

        if not transactions:
            # Fallback: use billing_reached as proxy conversion
            stats.correlation_confidence = "NO_DATA"
            stats.correlation_assumptions.append(
                "POS CSV missing or empty; using billing proxy conversion."
            )
            return self._proxy_conversion(sessions, stats)

        stats.total_transactions = len(transactions)
        stats.total_revenue_inr = sum(t.amount_inr for t in transactions)

        # Determine confidence based on store ID mapping
        pos_store_ids = set(t.store_id for t in transactions)
        if store_id in pos_store_ids:
            stats.correlation_confidence = "HIGH"
        else:
            stats.correlation_confidence = "LOW"
            stats.correlation_assumptions.append(
                f"POS store IDs {pos_store_ids} do not match requested store_id '{store_id}'."
            )
        # Date overlap check (POS dates vs session timestamps)
        pos_dates = {t.timestamp.date() for t in transactions}
        session_dates = {s.session_start.date() for s in sessions}
        if not pos_dates.intersection(session_dates):
            stats.correlation_assumptions.append(
                "No date overlap between POS transactions and session timestamps."
            )

        # Filter sessions: only those that reached billing
        billing_sessions = [s for s in sessions if s.billing_reached and not s.is_staff]

        # For each transaction, find the best matching session
        available_sessions = list(billing_sessions)
        matched = 0
        total_delta = 0.0

        for txn in sorted(transactions, key=lambda t: t.timestamp):
            window_start = txn.timestamp - self.billing_window
            window_end   = txn.timestamp

            # Candidate sessions: billing was entered within [t-5min, t]
            candidates: List[Tuple[float, SessionRecord]] = []
            for session in available_sessions:
                billing_ts = self._get_billing_entry_time(session, transactions=None)
                if billing_ts is None:
                    # Fallback: use session_start if billing time unknown
                    billing_ts = session.session_start
                if window_start <= billing_ts <= window_end:
                    # Score: how close billing entry was to transaction time
                    delta = abs((txn.timestamp - billing_ts).total_seconds())
                    candidates.append((delta, session))

            if candidates:
                # Closest billing time wins
                candidates.sort(key=lambda x: x[0])
                delta, best_session = candidates[0]
                best_session.purchase_completed = True
                available_sessions.remove(best_session)
                matched += 1
                total_delta += delta
                logger.debug(
                    "POS match: txn=%s → visitor=%s (delta=%.0fs)",
                    txn.transaction_id, best_session.visitor_id, delta,
                )
            else:
                logger.debug(
                    "Unmatched POS transaction: %s at %s",
                    txn.transaction_id, txn.timestamp,
                )

        stats.matched_transactions   = matched
        stats.unmatched_transactions = stats.total_transactions - matched
        stats.converted_visitors     = sum(1 for s in sessions if s.purchase_completed)
        stats.conversion_rate_pct    = (
            stats.converted_visitors / max(stats.unique_visitors, 1) * 100
        )
        stats.avg_basket_inr = (
            stats.total_revenue_inr / matched if matched else 0.0
        )
        logger.info(
            "POS correlation: txns=%d matched=%d converted=%d/%d rate=%.1f%%",
            stats.total_transactions,
            stats.matched_transactions,
            stats.converted_visitors,
            stats.unique_visitors,
            stats.conversion_rate_pct,
        )
        return stats

    def _proxy_conversion(
        self, sessions: List[SessionRecord], stats: ConversionStats
    ) -> ConversionStats:
        """
        When POS data is unavailable, use billing_reached as proxy conversion.
        Clearly marked as proxy in the response.
        """
        converted = sum(1 for s in sessions if s.billing_reached and not s.is_staff)
        stats.converted_visitors  = converted
        stats.conversion_rate_pct = (
            converted / max(stats.unique_visitors, 1) * 100
        )
        logger.info(
            "Using billing proxy conversion: %d/%d = %.1f%%",
            converted, stats.unique_visitors, stats.conversion_rate_pct,
        )
        return stats

    @staticmethod
    def _get_billing_entry_time(
        session: SessionRecord,
        transactions=None,
    ) -> Optional[datetime]:
        """
        Return the timestamp when this visitor entered the BILLING zone.
        Currently inferred from session_start (approximation).
        In production, store zone_enter_timestamps in SessionRecord.
        """
        # If session has precise billing entry time (from zone events), use it.
        # For now: use session_start as proxy (session_engine tracks zones but
        # not per-zone entry timestamps — future enhancement).
        if "BILLING" in session.zones_visited:
            return session.session_start  # conservative: earliest possible billing time
        return None


# ─── Singleton ────────────────────────────────────────────────────────────────

_pos_engine = POSCorrelationEngine()


def get_pos_engine() -> POSCorrelationEngine:
    return _pos_engine
