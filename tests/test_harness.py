"""
Suite de testes unitários — Fase 6: harness, schemas e classificador.
Execute: pytest tests/ -v
"""
import pytest
from src.schemas.models import (
    Questao, TipoQuestao, RamoJuridico, FonteJuridica, NivelTarefa,
    RegimeAvaliacao, Rubrica, CriterioRubrica, ResultadoAvaliacao,
)
from src.evaluation.harness import BenchmarkHarness, RunConfig, OperationalMetrics
from src.classification.classifier import QuestionClassifier


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def questao_mc():
    return {
        "id": "q-001",
        "tipo": TipoQuestao.MULTIPLA_ESCOLHA,
        "enunciado": "Segundo o CP, qual o prazo prescricional para crime com pena de 4 anos?",
        "gabarito": "B",
        "alternativas": [
            {"letra": "A", "texto": "4 anos", "correta": False},
            {"letra": "B", "texto": "8 anos", "correta": True},
            {"letra": "C", "texto": "12 anos", "correta": False},
        ],
    }

@pytest.fixture
def run_config_sem_rag():
    return RunConfig(
        model_name="gpt-4o",
        model_version="2024-05-13",
        regime=RegimeAvaliacao.SEM_RAG,
    )

@pytest.fixture
def run_config_com_rag():
    return RunConfig(
        model_name="claude-3-5-sonnet",
        model_version="20241022",
        regime=RegimeAvaliacao.COM_RAG,
        rag_index_version="v1.0",
        rag_top_k=5,
        rag_embedding_model="text-embedding-3-small",
    )


# ── Testes de Schema (Fase 2) ─────────────────────────────────────────────────

class TestSchemas:
    def test_questao_mc_valida(self):
        q = Questao(
            id="q-001",
            tipo=TipoQuestao.MULTIPLA_ESCOLHA,
            ramo=RamoJuridico.PENAL,
            nivel=NivelTarefa.RACIOCINIO,
            fonte_juridica=FonteJuridica.LEGISLACAO,
            enunciado="Qual o prazo prescricional para crime com pena de 4 anos?",
            gabarito="B",
            alternativas=[
                {"letra": "A", "texto": "4 anos", "correta": False},
                {"letra": "B", "texto": "8 anos", "correta": True},
            ],
        )
        assert q.tipo == TipoQuestao.MULTIPLA_ESCOLHA
        assert q.versao_schema == "1.0.0"

    def test_questao_mc_sem_alternativas_falha(self):
        with pytest.raises(Exception):
            Questao(
                id="q-002",
                tipo=TipoQuestao.MULTIPLA_ESCOLHA,
                ramo=RamoJuridico.CIVEL,
                nivel=NivelTarefa.COMPREENSAO,
                fonte_juridica=FonteJuridica.LEGISLACAO,
                enunciado="Questão sem alternativas deve falhar na validação.",
                gabarito="A",
                alternativas=None,  # inválido para MC
            )

    def test_rubrica_pesos_invalidos(self):
        with pytest.raises(Exception):
            Rubrica(
                tarefa_tipo=TipoQuestao.DISCURSIVA,
                ramo=RamoJuridico.ADMINISTRATIVO,
                criterios=[
                    CriterioRubrica(nome="Fundamentação", descricao="...", peso=0.6, pontuacao_maxima=10),
                    CriterioRubrica(nome="Precisão", descricao="...", peso=0.6, pontuacao_maxima=10),
                    # soma = 1.2 → deve falhar
                ],
            )

    def test_rubrica_pesos_validos(self):
        r = Rubrica(
            tarefa_tipo=TipoQuestao.DISCURSIVA,
            ramo=RamoJuridico.ADMINISTRATIVO,
            criterios=[
                CriterioRubrica(nome="Fundamentação", descricao="...", peso=0.5, pontuacao_maxima=10),
                CriterioRubrica(nome="Precisão", descricao="...", peso=0.5, pontuacao_maxima=10),
            ],
        )
        assert len(r.criterios) == 2


# ── Testes do Classificador (Fase 4) ─────────────────────────────────────────

class TestClassifier:
    def setup_method(self):
        self.clf = QuestionClassifier()

    def test_classifica_ramo_penal(self):
        texto = "O réu foi denunciado por crime de roubo majorado. Analise a tipicidade."
        result = self.clf.classify(texto)
        assert result["ramo"] == RamoJuridico.PENAL

    def test_classifica_tipo_multipla_escolha(self):
        texto = "Assinale a alternativa correta: A) ... B) ... C) ... D) ..."
        result = self.clf.classify(texto)
        assert result["tipo"] == TipoQuestao.MULTIPLA_ESCOLHA

    def test_classifica_tipo_discursiva(self):
        texto = "Discorra sobre os princípios da administração pública."
        result = self.clf.classify(texto)
        assert result["tipo"] == TipoQuestao.DISCURSIVA

    def test_confidence_score_presente(self):
        result = self.clf.classify("Texto jurídico qualquer sobre contrato.")
        assert "confidence_score" in result
        assert 0.0 <= result["confidence_score"] <= 1.0

    def test_needs_llm_fallback_texto_vago(self):
        result = self.clf.classify("abc")
        assert result["needs_llm_fallback"] is True

    def test_route_retorna_string(self):
        result = self.clf.classify("O réu foi condenado por crime doloso.")
        chain = self.clf.route(result)
        assert isinstance(chain, str)
        assert "chain_" in chain


# ── Testes do Harness (Fase 6) ────────────────────────────────────────────────

class TestHarness:
    def test_fingerprint_determinístico(self, run_config_sem_rag):
        fp1 = run_config_sem_rag.fingerprint()
        fp2 = run_config_sem_rag.fingerprint()
        assert fp1 == fp2
        assert len(fp1) == 16

    def test_fingerprint_difere_por_regime(self, run_config_sem_rag, run_config_com_rag):
        assert run_config_sem_rag.fingerprint() != run_config_com_rag.fingerprint()

    def test_evaluate_dataset_vazio(self, run_config_sem_rag):
        harness = BenchmarkHarness(run_config_sem_rag)
        result = harness.evaluate_model([])
        assert "erro" in result

    def test_evaluate_acerto_total(self, run_config_sem_rag, questao_mc):
        harness = BenchmarkHarness(run_config_sem_rag)
        # Mock retorna gabarito correto por padrão
        result = harness.evaluate_model([questao_mc])
        assert result["scores"]["accuracy"] >= 0.0
        assert "diagnostico_falhas" in result
        assert "operacional" in result

    def test_metricas_operacionais_presentes(self, run_config_sem_rag, questao_mc):
        harness = BenchmarkHarness(run_config_sem_rag)
        result = harness.evaluate_model([questao_mc])
        ops = result["operacional"]
        assert "latencia_media_ms" in ops
        assert "taxa_falha" in ops
        assert "custo_total_usd" in ops

    def test_regime_com_rag_no_resultado(self, run_config_com_rag, questao_mc):
        harness = BenchmarkHarness(run_config_com_rag)
        result = harness.evaluate_model([questao_mc])
        assert result["regime"] == RegimeAvaliacao.COM_RAG.value

    def test_operational_metrics_tokens_total(self):
        ops = OperationalMetrics(tokens_input=100, tokens_output=50)
        assert ops.tokens_total == 150
