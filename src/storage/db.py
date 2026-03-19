"""
Persistence layer — SQLAlchemy models + session management.
SQLite for local use; swap database_url for Postgres in production.
"""
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, DateTime, Float, Integer, JSON, String, Text, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from src.config.settings import settings

Base = declarative_base()


class BenchmarkRun(Base):
    __tablename__ = "benchmark_runs"

    id = Column(String, primary_key=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    status = Column(String, default="running")  # running | completed | failed


class BenchmarkResult(Base):
    __tablename__ = "benchmark_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String, index=True)
    model_name = Column(String, nullable=False)
    model_version = Column(String, nullable=False)
    regime = Column(String, nullable=False)
    accuracy = Column(Float, default=0.0)
    avg_latency_ms = Column(Float, default=0.0)
    avg_cost_usd = Column(Float, default=0.0)
    total_questions = Column(Integer, default=0)
    failures_by_type = Column(JSON, default=dict)
    config_fingerprint = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ── Engine + Session ─────────────────────────────────────────────────────────

_engine = create_engine(settings.database_url, echo=False)
_SessionLocal = sessionmaker(bind=_engine)


def init_db() -> None:
    """Create all tables if they don't exist."""
    Base.metadata.create_all(bind=_engine)


def get_session() -> Session:
    return _SessionLocal()


# ── Query helpers ────────────────────────────────────────────────────────────

def save_benchmark_result(
    session: Session,
    run_id: str,
    model_name: str,
    model_version: str,
    regime: str,
    accuracy: float,
    avg_latency_ms: float,
    avg_cost_usd: float,
    total_questions: int,
    failures_by_type: Dict[str, int],
    config_fingerprint: Optional[str] = None,
) -> BenchmarkResult:
    result = BenchmarkResult(
        run_id=run_id,
        model_name=model_name,
        model_version=model_version,
        regime=regime,
        accuracy=accuracy,
        avg_latency_ms=avg_latency_ms,
        avg_cost_usd=avg_cost_usd,
        total_questions=total_questions,
        failures_by_type=failures_by_type,
        config_fingerprint=config_fingerprint,
    )
    session.add(result)
    session.commit()
    return result


def get_leaderboard(session: Session) -> List[Dict[str, Any]]:
    """Return all benchmark results ordered by accuracy descending.
    Each row maps directly to ModelLeaderboardEntry on the frontend."""
    results = (
        session.query(BenchmarkResult)
        .order_by(BenchmarkResult.accuracy.desc())
        .all()
    )
    return [
        {
            "model_name": r.model_name,
            "model_version": r.model_version,
            "regime": r.regime,
            "accuracy": r.accuracy,
            "avg_latency_ms": r.avg_latency_ms,
            "avg_cost_usd": r.avg_cost_usd,
            "total_questions": r.total_questions,
            "failures_by_type": r.failures_by_type or {},
        }
        for r in results
    ]
