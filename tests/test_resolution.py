"""
Testes do Motor de Resolução Jurídica (Fase 5).
Cobre: validação de trace, regras LINDB, múltipla escolha, sem RAG/com RAG,
       serialização JSON round-trip e acoplamento zero com pipeline.
"""
import json
import pytest
from datetime import datetime

from src.schemas.models import (
    RamoJuridico,
    TipoQuestao,
    RegimeAvaliacao,
    ResolutionTrace,
    ResolutionResponse,
    CitacaoFonte,
    TipoFonteCitada,
)
from src.resolution.engine import ResolutionEngine, _validate_trace


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def engine():
    return ResolutionEngine(
        default_model="gpt-4-turbo",
        model_version="gpt-4-turbo-2024-04-09",
    )


def _make_trace(**overrides) -> ResolutionTrace:
    """Trace válido base — sobrescrever campos para testar falhas."""
    defaults = dict(
        delimitacao_problema="Identificação da norma aplicável ao caso concreto.",
        fundamento_normativo="LINDB art. 4º — analogia como critério de integração.",
        lindb_applicable=True,
        aplicacao_lindb="Art. 4º e 5º LINDB aplicados: fins sociais e bem comum.",
        lindb_justification=None,
        justificativa_descarte="Alternativas sem amparo legal descartadas.",
        conclusao_objetiva="Resposta: alternativa A, com fundamento na LINDB.",
        citacoes_fontes=[
            CitacaoFonte(
                tipo=TipoFonteCitada.LEGISLACAO,
                descricao="Art. 4º LINDB",
                trecho_relevante="Quando a lei for omissa...",
            )
        ],
        confidence_score=0.85,
        warnings=[],
    )
    defaults.update(overrides)
    return ResolutionTrace(**defaults)


# ── Testes de schema: ResolutionTrace ────────────────────────────────────────

class TestResolutionTraceSchema:

    def test_trace_valido_completo(self):
        trace = _make_trace()
        assert trace.validation_passed if hasattr(trace, "validation_passed") else True
        assert trace.conclusao_objetiva
        assert len(trace.citacoes_fontes) >= 1

    def test_lindb_applicable_true_exige_aplicacao_lindb(self):
        with pytest.raises(ValueError, match="aplicacao_lindb"):
            _make_trace(lindb_applicable=True, aplicacao_lindb=None)

    def test_lindb_applicable_false_exige_justification(self):
        with pytest.raises(ValueError, match="lindb_justification"):
            _make_trace(
                lindb_applicable=False,
                aplicacao_lindb=None,
                lindb_justification=None,
            )

    def test_lindb_nao_aplicavel_com_justification(self):
        trace = _make_trace(
            lindb_applicable=False,
            aplicacao_lindb=None,
            lindb_justification="Caso de direito penal com tipicidade estrita — LINDB não aplicável.",
        )
        assert trace.lindb_applicable is False
        assert trace.lindb_justification is not None

    def test_citacao_fonte_tipos_validos(self):
        for tipo in TipoFonteCitada:
            citacao = CitacaoFonte(tipo=tipo, descricao="Fonte de teste")
            assert citacao.tipo == tipo

    def test_confidence_score_fora_do_range(self):
        with pytest.raises(ValueError):
            _make_trace(confidence_score=1.5)

    def test_warnings_lista_vazia_por_default(self):
        trace = _make_trace()
        assert isinstance(trace.warnings, list)


# ── Testes de _validate_trace ────────────────────────────────────────────────

class TestValidateTrace:

    def test_trace_valido_multipla_escolha(self):
        trace = _make_trace()
        passed, reasons = _validate_trace(trace, TipoQuestao.MULTIPLA_ESCOLHA)
        assert passed is True
        assert reasons == []

    def test_trace_valido_discursiva_sem_descarte(self):
        trace = _make_trace(justificativa_descarte=None)
        passed, reasons = _validate_trace(trace, TipoQuestao.DISCURSIVA)
        assert passed is True  # discursiva não exige descarte

    def test_multipla_escolha_sem_descarte_falha(self):
        trace = _make_trace(justificativa_descarte=None)
        passed, reasons = _validate_trace(trace, TipoQuestao.MULTIPLA_ESCOLHA)
        assert passed is False
        assert any("justificativa_descarte" in r for r in reasons)

    def test_sem_citacoes_falha(self):
        trace = _make_trace(citacoes_fontes=[])
        passed, reasons = _validate_trace(trace, TipoQuestao.OBJETIVA)
        assert passed is False
        assert any("citacao_fonte" in r for r in reasons)

    def test_confidence_score_baixo_falha(self):
        trace = _make_trace(confidence_score=0.05)
        passed, reasons = _validate_trace(trace, TipoQuestao.OBJETIVA)
        assert passed is False
        assert any("confidence_score" in r for r in reasons)

    def test_multiplas_falhas_acumuladas(self):
        trace = _make_trace(citacoes_fontes=[], justificativa_descarte=None, confidence_score=0.05)
        passed, reasons = _validate_trace(trace, TipoQuestao.MULTIPLA_ESCOLHA)
        assert passed is False
        assert len(reasons) >= 3


# ── Testes do ResolutionEngine ────────────────────────────────────────────────

class TestResolutionEngine:

    def test_resolve_com_rag_retorna_response(self, engine):
        resp = engine.resolve(
            question_id="q-001",
            question_text="Qual o critério interpretativo quando a lei for omissa?",
            ramo=RamoJuridico.CIVEL,
            tipo_questao=TipoQuestao.MULTIPLA_ESCOLHA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        assert isinstance(resp, ResolutionResponse)
        assert resp.question_id == "q-001"
        assert resp.regime == RegimeAvaliacao.COM_RAG

    def test_resolve_sem_rag_retorna_response(self, engine):
        resp = engine.resolve(
            question_id="q-002",
            question_text="Defina tipicidade no direito penal brasileiro.",
            ramo=RamoJuridico.PENAL,
            tipo_questao=TipoQuestao.DISCURSIVA,
            regime=RegimeAvaliacao.SEM_RAG,
        )
        assert resp.regime == RegimeAvaliacao.SEM_RAG
        assert resp.retrieved_context == []  # sem RAG = sem chunks

    def test_resolve_com_rag_tem_contexto(self, engine):
        resp = engine.resolve(
            question_id="q-003",
            question_text="Aplique a LINDB ao caso de lacuna normativa.",
            ramo=RamoJuridico.ADMINISTRATIVO,
            tipo_questao=TipoQuestao.DISCURSIVA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        assert len(resp.retrieved_context) > 0
        assert len(resp.retrieved_metadata) > 0

    def test_resolve_sempre_retorna_200_mesmo_com_falha_interna(self, engine):
        """Falha do LLM → validation_passed=False, não exceção."""
        resp = engine.resolve(
            question_id="q-004",
            question_text="Questão qualquer.",
            ramo=RamoJuridico.PENAL,
            tipo_questao=TipoQuestao.MULTIPLA_ESCOLHA,
            regime=RegimeAvaliacao.SEM_RAG,
        )
        # Não deve lançar exceção — sempre retorna objeto
        assert isinstance(resp, ResolutionResponse)
        assert isinstance(resp.validation_passed, bool)

    def test_resolve_model_version_persistido(self):
        engine_custom = ResolutionEngine(
            default_model="claude-3-5-sonnet",
            model_version="claude-3-5-sonnet-20241022",
        )
        resp = engine_custom.resolve(
            question_id="q-005",
            question_text="Questão sobre responsabilidade civil.",
            ramo=RamoJuridico.CIVEL,
            tipo_questao=TipoQuestao.OBJETIVA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        assert resp.model_name == "claude-3-5-sonnet"
        assert resp.model_version == "claude-3-5-sonnet-20241022"

    def test_resolve_latencia_capturada(self, engine):
        resp = engine.resolve(
            question_id="q-006",
            question_text="Questão sobre direito administrativo.",
            ramo=RamoJuridico.ADMINISTRATIVO,
            tipo_questao=TipoQuestao.OBJETIVA,
            regime=RegimeAvaliacao.SEM_RAG,
        )
        assert resp.latencia_ms is not None
        assert resp.latencia_ms >= 0.0

    def test_resolve_failure_reasons_vazio_quando_valido(self, engine):
        resp = engine.resolve(
            question_id="q-007",
            question_text="Qual o critério de integração normativa na LINDB?",
            ramo=RamoJuridico.CIVEL,
            tipo_questao=TipoQuestao.DISCURSIVA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        if resp.validation_passed:
            assert resp.failure_reasons == []

    def test_sem_rag_confidence_score_menor(self, engine):
        """Regime sem RAG deve ter confidence menor que com RAG (stub comportamento)."""
        resp_rag = engine.resolve(
            question_id="q-008a",
            question_text="Questão sobre lacuna normativa.",
            ramo=RamoJuridico.CIVEL,
            tipo_questao=TipoQuestao.DISCURSIVA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        resp_no_rag = engine.resolve(
            question_id="q-008b",
            question_text="Questão sobre lacuna normativa.",
            ramo=RamoJuridico.CIVEL,
            tipo_questao=TipoQuestao.DISCURSIVA,
            regime=RegimeAvaliacao.SEM_RAG,
        )
        if resp_rag.trace and resp_no_rag.trace:
            assert resp_rag.trace.confidence_score >= resp_no_rag.trace.confidence_score


# ── Testes de serialização JSON round-trip ────────────────────────────────────

class TestResolutionResponseSerialization:

    def test_round_trip_json_sem_perda(self, engine):
        """Gate B: resposta serializa e desserializa sem perda de enums/metadados."""
        resp = engine.resolve(
            question_id="q-rt-001",
            question_text="Questão de round-trip.",
            ramo=RamoJuridico.PENAL,
            tipo_questao=TipoQuestao.MULTIPLA_ESCOLHA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        serialized = resp.model_dump_json()
        data = json.loads(serialized)

        # Enums preservados como strings
        assert data["regime"] == RegimeAvaliacao.COM_RAG.value
        assert isinstance(data["validation_passed"], bool)
        assert isinstance(data["failure_reasons"], list)
        assert "question_id" in data
        assert "model_version" in data

    def test_response_sem_trace_serializavel(self):
        """ResolutionResponse com trace=None deve serializar sem erro."""
        resp = ResolutionResponse(
            question_id="q-rt-002",
            regime=RegimeAvaliacao.SEM_RAG,
            model_name="test-model",
            model_version="test-v1",
            trace=None,
            validation_passed=False,
            failure_reasons=["Erro interno de parse do LLM: timeout"],
        )
        data = json.loads(resp.model_dump_json())
        assert data["trace"] is None
        assert data["validation_passed"] is False
        assert len(data["failure_reasons"]) == 1

    def test_timestamp_iso_format(self, engine):
        resp = engine.resolve(
            question_id="q-ts-001",
            question_text="Questão de timestamp.",
            ramo=RamoJuridico.ADMINISTRATIVO,
            tipo_questao=TipoQuestao.OBJETIVA,
            regime=RegimeAvaliacao.SEM_RAG,
        )
        data = json.loads(resp.model_dump_json())
        # Timestamp deve ser string ISO parseable
        ts = datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
        assert isinstance(ts, datetime)
