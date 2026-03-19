import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import settings
from src.api.schemas import (
    ClassifyRequest, ClassifyResponse,
    ResolveRequest,
    BenchmarkRunRequest, BenchmarkRunResponse,
    QueuedRunInfo,
)
from src.classification.classifier import RuleBasedClassifier
from src.evaluation.harness import BenchmarkHarness, RunConfig
from src.resolution.engine import ResolutionEngine
from src.schemas.models import RegimeAvaliacao, ResolutionResponse, TipoQuestao
from src.storage.db import init_db, get_session, get_leaderboard, save_benchmark_result, BenchmarkRun

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    description="API MVP — Classificacao, Resolucao e Benchmark Juridico",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Init DB on startup
init_db()

_classifier = RuleBasedClassifier()


# ── Helpers ──────────────────────────────────────────────────────────────────

def _extract_api_keys(request: Request) -> Dict[str, str]:
    """Extract API keys from request headers, fallback to env vars."""
    return {
        "openai": request.headers.get("x-openai-key", "") or settings.openai_api_key,
        "anthropic": request.headers.get("x-anthropic-key", "") or settings.anthropic_api_key,
        "deepseek": request.headers.get("x-deepseek-key", "") or settings.deepseek_api_key,
    }


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.app_name, "env": settings.environment}


@app.get("/")
def read_root():
    return {"status": "ok", "app": settings.app_name, "env": settings.environment}


@app.post("/classify", response_model=ClassifyResponse)
def classify_question(body: ClassifyRequest):
    result = _classifier.classify(body.question_text)
    chain_type = _classifier.route(result)
    return ClassifyResponse(
        tipo=result["tipo"],
        ramo=result["ramo"],
        fonte=result["fonte_juridica"],
        nivel=result["nivel"],
        confidence_score=result["confidence_score"],
        needs_llm_fallback=result["needs_llm_fallback"],
        chain_type=chain_type,
    )


@app.post("/resolve", response_model=ResolutionResponse)
def resolve_question(body: ResolveRequest, request: Request):
    model_name = body.model_name or settings.default_model
    regime = RegimeAvaliacao.COM_RAG if body.use_rag else RegimeAvaliacao.SEM_RAG
    tipo_questao = TipoQuestao(body.tipo_questao) if body.tipo_questao else TipoQuestao.OBJETIVA
    api_keys = _extract_api_keys(request)

    engine = ResolutionEngine(
        default_model=model_name,
        model_version=body.model_version,
        api_keys=api_keys,
    )
    result: ResolutionResponse = engine.resolve(
        question_id=body.question_id,
        question_text=body.question_text,
        tipo_questao=tipo_questao,
        regime=regime,
    )
    return result


@app.post("/benchmark/run", response_model=BenchmarkRunResponse)
def run_benchmark(body: BenchmarkRunRequest, request: Request):
    """Execute benchmark synchronously — sufficient for local use."""
    run_id = str(uuid.uuid4())
    api_keys = _extract_api_keys(request)

    regimes = (
        ["sem_rag", "com_rag"] if body.regime == "both" else [body.regime]
    )

    queued_configs = []
    for model_name in body.model_names:
        for regime_str in regimes:
            try:
                regime_enum = RegimeAvaliacao(regime_str)
            except ValueError:
                raise HTTPException(
                    status_code=422,
                    detail=f"Regime invalido: '{regime_str}'. Use 'sem_rag' ou 'com_rag'.",
                )
            config = RunConfig(
                model_name=model_name,
                model_version=body.model_version,
                regime=regime_enum,
            )

            # Execute benchmark synchronously
            harness = BenchmarkHarness(config, api_keys=api_keys)
            result = harness.evaluate_model(harness.get_demo_dataset())

            # Persist to DB
            session = get_session()
            try:
                save_benchmark_result(
                    session=session,
                    run_id=run_id,
                    model_name=model_name,
                    model_version=body.model_version,
                    regime=regime_enum.value,
                    accuracy=result["scores"]["accuracy"],
                    avg_latency_ms=result["operacional"]["latencia_media_ms"] or 0.0,
                    avg_cost_usd=result["operacional"]["custo_total_usd"],
                    total_questions=result["n_amostras"],
                    failures_by_type=result["diagnostico_falhas"],
                    config_fingerprint=config.fingerprint(),
                )
            finally:
                session.close()

            queued_configs.append({
                "model_name": model_name,
                "model_version": body.model_version,
                "regime": regime_enum.value,
                "config_fingerprint": config.fingerprint(),
            })

    return BenchmarkRunResponse(
        run_id=run_id,
        status="completed",
        models_queued=body.model_names,
        regime=body.regime,
        estimated_samples=len(body.sample_ids) if body.sample_ids else -1,
        queued_configs=[QueuedRunInfo(**c) for c in queued_configs],
    )


@app.get("/leaderboard")
def leaderboard():
    """Return leaderboard data from DB, ordered by accuracy descending."""
    session = get_session()
    try:
        data = get_leaderboard(session)
        return data
    finally:
        session.close()
