"""
Domain models — single source of truth for all Pydantic schemas.
Never duplicate these in api/schemas.py.
"""
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator


# ── Enums ────────────────────────────────────────────────────────────────────

class RegimeAvaliacao(str, Enum):
    SEM_RAG = "sem_rag"
    COM_RAG = "com_rag"


class TipoQuestao(str, Enum):
    OBJETIVA = "objetiva"
    MULTIPLA_ESCOLHA = "multipla_escolha"
    DISCURSIVA = "discursiva"


class RamoJuridico(str, Enum):
    PENAL = "Penal"
    CIVEL = "Cível"
    ADMINISTRATIVO = "Administrativo"
    CONSTITUCIONAL = "Constitucional"
    TRIBUTARIO = "Tributário"
    OUTROS = "Outros"


class FonteJuridica(str, Enum):
    LEGISLACAO = "legislacao"
    JURISPRUDENCIA = "jurisprudencia"
    DOUTRINA = "doutrina"
    INTERPRETACAO_JURIDICA = "interpretacao_juridica"


class NivelTarefa(str, Enum):
    COMPREENSAO = "compreensao"
    ANALISE = "analise"
    RACIOCINIO = "raciocinio"
    GERACAO = "geracao"


class TipoFonteCitada(str, Enum):
    LEGISLACAO = "LEGISLACAO"
    JURISPRUDENCIA = "JURISPRUDENCIA"
    DOUTRINA = "DOUTRINA"


# ── Domain models ────────────────────────────────────────────────────────────

class Questao(BaseModel):
    id: str
    tipo: TipoQuestao
    ramo: RamoJuridico
    nivel: NivelTarefa
    fonte_juridica: FonteJuridica
    enunciado: str
    gabarito: Optional[str] = None
    alternativas: Optional[List[Dict[str, Any]]] = None
    versao_schema: str = "1.0.0"

    @model_validator(mode="after")
    def validate_alternativas(self) -> "Questao":
        if self.tipo == TipoQuestao.MULTIPLA_ESCOLHA and not self.alternativas:
            raise ValueError("Múltipla escolha exige alternativas.")
        return self


class CriterioRubrica(BaseModel):
    nome: str
    descricao: str
    peso: float = Field(..., ge=0.0, le=1.0)
    pontuacao_maxima: float


class Rubrica(BaseModel):
    tarefa_tipo: TipoQuestao
    ramo: RamoJuridico
    criterios: List[CriterioRubrica]

    @model_validator(mode="after")
    def validate_pesos(self) -> "Rubrica":
        total = sum(c.peso for c in self.criterios)
        if abs(total - 1.0) > 0.01:
            raise ValueError(f"Soma dos pesos deve ser 1.0, obtido {total:.2f}.")
        return self


class ResultadoAvaliacao(BaseModel):
    questao_id: str
    modelo: str
    regime: RegimeAvaliacao
    score: float
    acerto: bool
    categoria_falha: Optional[str] = None
    avaliado_por: str = "automatico"


class RespostaModelo(BaseModel):
    questao_id: str
    modelo: str
    resposta_final: str
    fundamentacao: Optional[str] = None
    latencia_ms: Optional[float] = None


# ── Resolution trace models ─────────────────────────────────────────────────

class CitacaoFonte(BaseModel):
    tipo: TipoFonteCitada
    descricao: str
    trecho_relevante: Optional[str] = None
    url: Optional[str] = None


class ResolutionTrace(BaseModel):
    delimitacao_problema: str
    fundamento_normativo: str
    lindb_applicable: bool
    lindb_justification: Optional[str] = None
    aplicacao_lindb: Optional[str] = None
    justificativa_descarte: Optional[str] = None
    conclusao_objetiva: str

    @model_validator(mode="after")
    def validate_lindb_fields(self) -> "ResolutionTrace":
        if self.lindb_applicable and not self.aplicacao_lindb:
            raise ValueError("aplicacao_lindb obrigatoria quando lindb_applicable=True.")
        if not self.lindb_applicable and not self.lindb_justification:
            raise ValueError("lindb_justification obrigatoria quando lindb_applicable=False.")
        return self
    citacoes_fontes: List[CitacaoFonte] = Field(default_factory=list)
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)
    warnings: List[str] = Field(default_factory=list)


class ResolutionResponse(BaseModel):
    """
    Envelope operacional da resolucao — retornado pela API.
    Fonte unica de verdade: nunca duplicar em api/schemas.py.
    Falha interna do engine -> validation_passed=False (HTTP 200).
    422 reservado exclusivamente para payload invalido do cliente.

    Gate H: retrieved_metadata e retrieval_config_snapshot garantem
    cadeia de custodia auditavel do contexto RAG injetado no modelo.
    """
    question_id: str
    model_name: str
    model_version: str
    regime: RegimeAvaliacao
    trace: Optional[ResolutionTrace] = None
    retrieved_context: List[str] = Field(
        default_factory=list,
        description="Chunks de texto recuperados pelo RAG (Gate G)."
    )
    retrieved_metadata: List[Dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "Gate H — metadados por chunk recuperado: source_id, source_type, "
            "document_id, chunk_id, relevance_score, data_fonte, tribunal, url. "
            "Vazio quando regime=sem_rag."
        )
    )
    retrieval_config_snapshot: Optional[Dict[str, Any]] = Field(
        None,
        description=(
            "Gate H — snapshot imutavel da configuracao do retriever: "
            "top_k, chunk_size, chunk_overlap, reranking, index_path, embedding_model. "
            "None quando regime=sem_rag."
        )
    )
    validation_passed: bool
    failure_reasons: List[str] = Field(default_factory=list)
    latencia_ms: Optional[float] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}
        use_enum_values = True
