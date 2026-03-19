import time
import uuid
from fastapi import FastAPI, HTTPException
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

app = FastAPI(
    title=settings.app_name,
    description="API MVP — Classificação, Resolução e Benchmark Jurídico",
    version="1.0.0",
)

_classifier = RuleBasedClassifier()
# Harness não é instanciado globalmente — cada /benchmark/run cria sua própria config


@app.get("/")
def read_root():
    return {"status": "ok", "app": settings.app_name, "env": settings.environment}


@app.post("/classify", response_model=ClassifyResponse)
def classify_question(body: ClassifyRequest):
    """Fase 4 — Classificador híbrido por regras com fallback LLM."""
    result = _classifier.classify(body.question_text)
    return ClassifyResponse(**result)


@app.post("/resolve", response_model=ResolutionResponse)
def resolve_question(body: ResolveRequest):
    """Fase 5 — Motor de resolução jurídica (sem RAG / com RAG).

    Falha interna do engine → HTTP 200 com validation_passed=False.
    422 reservado exclusivamente para payload inválido do cliente.
    """
    model_name = body.model_name or settings.default_model
    regime = RegimeAvaliacao.COM_RAG if body.use_rag else RegimeAvaliacao.SEM_RAG
    tipo_questao = TipoQuestao(body.tipo_questao) if body.tipo_questao else TipoQuestao.OBJETIVA

    engine = ResolutionEngine(
        model_name=model_name,
        model_version=body.model_version,
    )
    # engine.resolve() nunca lança exceção ao cliente — falhas viram validation_passed=False
    result: ResolutionResponse = engine.resolve(
        question_id=body.question_id,
        question_text=body.question_text,
        tipo_questao=tipo_questao,
        regime=regime,
        use_rag=body.use_rag,
    )
    return result


@app.post("/benchmark/run", response_model=BenchmarkRunResponse)
def run_benchmark(body: BenchmarkRunRequest):
    """Fase 6/8 — Dispara execução do harness para um ou mais modelos."""
    run_id = str(uuid.uuid4())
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
                    detail=f"Regime inválido: '{regime_str}'. Use 'sem_rag' ou 'com_rag'.",
                )
            config = RunConfig(
                model_name=model_name,
                model_version=body.model_version,   # obrigatório — Gate A
                regime=regime_enum,                  # enum correto — Gate A
            )
            queued_configs.append({
                "model_name": model_name,
                "model_version": body.model_version,
                "regime": regime_enum.value,
                "config_fingerprint": config.fingerprint(),  # Gate B
            })
            # TODO: enfileirar execução assíncrona (Celery/ARQ)
            # _harness.run(config, samples=body.sample_ids)

    return BenchmarkRunResponse(
        run_id=run_id,
        status="queued",
        models_queued=body.model_names,
        regime=body.regime,
        estimated_samples=len(body.sample_ids) if body.sample_ids else -1,
        queued_configs=[QueuedRunInfo(**c) for c in queued_configs],  # Gate B
    )
