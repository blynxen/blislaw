"""Modelos de request/response da API — contrato público dos endpoints."""
from pydantic import BaseModel, Field
from typing import Optional, List
from src.schemas.models import TipoQuestao, RamoJuridico, FonteJuridica, NivelTarefa


class ClassifyRequest(BaseModel):
    question_text: str = Field(..., min_length=10, description="Texto da questão jurídica")


class ClassifyResponse(BaseModel):
    tipo: TipoQuestao
    ramo: RamoJuridico
    fonte: FonteJuridica
    nivel: NivelTarefa
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    needs_llm_fallback: bool
    chain_type: str


class ResolveRequest(BaseModel):
    question_id: str
    question_text: str = Field(..., min_length=10)
    tipo_questao: Optional[str] = None  # multipla_escolha | discursiva | objetiva
    use_rag: bool = True
    model_name: Optional[str] = None  # None → usa default do settings
    model_version: str = Field(..., min_length=1, description="Versão do modelo — obrigatório para rastreabilidade")

# ResolveResponse removido — domínio usa ResolutionResponse de src/schemas/models.py diretamente (Gate E / DDD)


class BenchmarkRunRequest(BaseModel):
    model_names: List[str] = Field(..., min_length=1)
    model_version: str = Field(..., min_length=1, description="Versão/tag do modelo — obrigatório para reprodutibilidade")
    regime: str = Field("both", pattern="^(sem_rag|com_rag|both)$")
    sample_ids: Optional[List[str]] = None  # None → roda conjunto completo


class QueuedRunInfo(BaseModel):
    """Informação de cada execução enfileirada — Gate B: serialização consistente."""
    model_name: str
    model_version: str
    regime: str
    config_fingerprint: str


class BenchmarkRunResponse(BaseModel):
    run_id: str
    status: str
    models_queued: List[str]
    regime: str
    estimated_samples: int
    queued_configs: List[QueuedRunInfo]  # Gate B: fingerprint + config por run
