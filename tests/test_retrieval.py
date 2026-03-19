# ── Gate G/H/I — FAISSRetriever e auditoria do contexto recuperado ───────────
from unittest.mock import MagicMock, patch
import json
import numpy as np

from src.retrieval.faiss_retriever import FAISSRetriever
from src.resolution.engine import ResolutionEngine
from src.schemas.models import RamoJuridico, TipoQuestao, RegimeAvaliacao, ResolutionResponse


# ── Gate G — recuperação com fallback controlado ──────────────────────────────

def test_retrieve_sem_indice_retorna_listas_vazias():
    """Índice ausente → ([], []) sem exceção."""
    retriever = FAISSRetriever(index_path="/caminho/inexistente")
    chunks, metadata = retriever.retrieve("prazo prescricional", RamoJuridico.CIVEL)
    assert chunks == []
    assert metadata == []


def test_retrieve_sem_indice_nao_propaga_excecao():
    """Índice ausente nunca levanta exceção para o engine."""
    retriever = FAISSRetriever(index_path="/caminho/inexistente")
    try:
        retriever.retrieve("qualquer query", RamoJuridico.PENAL)
    except Exception as exc:
        raise AssertionError(f"FAISSRetriever propagou exceção indevida: {exc}")


def test_is_available_false_sem_indice():
    """Retriever em modo degradado → _available=False."""
    retriever = FAISSRetriever(index_path="/caminho/inexistente")
    retriever._load_index()
    assert retriever._available is False


def test_config_snapshot_tem_parametros_oficiais():
    """config_snapshot deve refletir os parâmetros v1 oficiais."""
    retriever = FAISSRetriever()
    snap = retriever.config_snapshot()
    assert snap["top_k"] == 5
    assert snap["chunk_size"] == 1000
    assert snap["chunk_overlap"] == 150
    assert snap["reranking"] is False


def test_config_snapshot_serializavel():
    """config_snapshot deve ser serializável para JSON sem perda."""
    retriever = FAISSRetriever()
    snap = retriever.config_snapshot()
    raw = json.dumps(snap)
    parsed = json.loads(raw)
    assert parsed["top_k"] == snap["top_k"]
    assert parsed["chunk_size"] == snap["chunk_size"]


def test_engine_sem_rag_nao_chama_retrieval():
    """sem_rag → retriever não deve ser invocado."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    with patch.object(engine._retriever, "retrieve") as mock_retrieve:
        engine.resolve(
            question_id="q-g-1",
            question_text="O que é dolo eventual?",
            ramo=RamoJuridico.PENAL,
            tipo_questao=TipoQuestao.OBJETIVA,
            regime=RegimeAvaliacao.SEM_RAG,
        )
        mock_retrieve.assert_not_called()


def test_engine_com_rag_chama_retrieval():
    """com_rag → retriever deve ser invocado."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    with patch.object(engine._retriever, "retrieve", return_value=([], [])) as mock_retrieve:
        engine.resolve(
            question_id="q-g-2",
            question_text="O que é dolo eventual?",
            ramo=RamoJuridico.PENAL,
            tipo_questao=TipoQuestao.OBJETIVA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        mock_retrieve.assert_called_once()


def test_engine_com_rag_contexto_vazio_nao_quebra_api():
    """com_rag + contexto vazio (índice ausente) → engine continua sem exceção."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    try:
        resp = engine.resolve(
            question_id="q-g-3",
            question_text="Explique o princípio da legalidade.",
            ramo=RamoJuridico.PENAL,
            tipo_questao=TipoQuestao.DISCURSIVA,
            regime=RegimeAvaliacao.COM_RAG,
        )
        assert isinstance(resp, ResolutionResponse)
    except Exception as exc:
        raise AssertionError(f"Engine propagou exceção com contexto vazio: {exc}")


def test_engine_com_rag_propaga_regime_no_response():
    """com_rag → regime deve aparecer no ResolutionResponse."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    resp = engine.resolve(
        question_id="q-g-4",
        question_text="O que é responsabilidade civil objetiva?",
        ramo=RamoJuridico.CIVEL,
        tipo_questao=TipoQuestao.OBJETIVA,
        regime=RegimeAvaliacao.COM_RAG,
    )
    assert resp.regime == RegimeAvaliacao.COM_RAG


# ── Gate H — auditoria do contexto recuperado ─────────────────────────────────

def test_response_sem_rag_nao_tem_metadata():
    """sem_rag → retrieved_metadata vazio, retrieval_config_snapshot None."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    resp = engine.resolve(
        question_id="q-gateH-1",
        question_text="Qual o prazo prescricional geral no Código Civil?",
        ramo=RamoJuridico.CIVEL,
        tipo_questao=TipoQuestao.OBJETIVA,
        regime=RegimeAvaliacao.SEM_RAG,
    )
    assert resp.retrieved_metadata == [], "sem_rag não deve poluir metadata"
    assert resp.retrieval_config_snapshot is None, "sem_rag não deve ter config_snapshot"


def test_response_com_rag_tem_config_snapshot():
    """com_rag → retrieval_config_snapshot preenchido com parâmetros oficiais."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    resp = engine.resolve(
        question_id="q-gateH-2",
        question_text="Qual o prazo prescricional geral no Código Civil?",
        ramo=RamoJuridico.CIVEL,
        tipo_questao=TipoQuestao.OBJETIVA,
        regime=RegimeAvaliacao.COM_RAG,
    )
    assert resp.retrieval_config_snapshot is not None
    assert resp.retrieval_config_snapshot["top_k"] == 5
    assert resp.retrieval_config_snapshot["chunk_size"] == 1000
    assert resp.retrieval_config_snapshot["chunk_overlap"] == 150
    assert resp.retrieval_config_snapshot["reranking"] is False


def test_response_roundtrip_json_com_metadata():
    """Gate H: ResolutionResponse serializa/desserializa sem perda de metadata."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    resp = engine.resolve(
        question_id="q-gateH-3",
        question_text="Explique o princípio da legalidade no direito penal.",
        ramo=RamoJuridico.PENAL,
        tipo_questao=TipoQuestao.DISCURSIVA,
        regime=RegimeAvaliacao.COM_RAG,
    )
    raw_json = resp.model_dump_json()
    parsed = ResolutionResponse.model_validate_json(raw_json)
    assert parsed.question_id == resp.question_id
    assert parsed.retrieval_config_snapshot == resp.retrieval_config_snapshot
    assert parsed.retrieved_metadata == resp.retrieved_metadata
    assert parsed.regime == resp.regime


def test_response_com_rag_retrieved_context_e_metadata_mesmo_tamanho():
    """chunks e metadata devem ter o mesmo comprimento (paridade de índices)."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    resp = engine.resolve(
        question_id="q-gateH-4",
        question_text="O que é responsabilidade civil objetiva?",
        ramo=RamoJuridico.CIVEL,
        tipo_questao=TipoQuestao.OBJETIVA,
        regime=RegimeAvaliacao.COM_RAG,
    )
    assert len(resp.retrieved_context) == len(resp.retrieved_metadata)


# ── Gate I — embeddings reais com fallback controlado ─────────────────────────

def test_embed_query_sem_api_key_retorna_vetor_zero():
    """API key ausente → vetor zero sem exceção (modo offline/CI)."""
    retriever = FAISSRetriever()
    with patch("src.retrieval.faiss_retriever.settings") as mock_settings:
        mock_settings.openai_api_key = ""
        mock_settings.embedding_model = "text-embedding-ada-002"
        mock_settings.request_timeout = 30
        mock_settings.max_retries = 2
        vector = retriever._embed_query("prazo prescricional")
    assert vector is not None
    assert vector.shape == (1, 1536)
    assert float(vector.sum()) == 0.0, "vetor zero esperado em modo offline"


def test_embed_query_falha_openai_retorna_vetor_zero():
    """Falha da API OpenAI → vetor zero + warning, sem exceção propagada."""
    import openai
    retriever = FAISSRetriever()
    with patch("src.retrieval.faiss_retriever.settings") as mock_settings:
        mock_settings.openai_api_key = "sk-fake-key"
        mock_settings.embedding_model = "text-embedding-ada-002"
        mock_settings.request_timeout = 30
        mock_settings.max_retries = 0
        with patch("openai.OpenAI") as mock_openai_cls:
            mock_client = MagicMock()
            mock_client.embeddings.create.side_effect = openai.AuthenticationError(
                "Invalid API key", response=MagicMock(), body={}
            )
            mock_openai_cls.return_value = mock_client
            try:
                vector = retriever._embed_query("teste de falha")
            except Exception as exc:
                raise AssertionError(f"_embed_query propagou exceção indevida: {exc}")
    # fallback → vetor zero
    assert vector is not None
    assert float(vector.sum()) == 0.0


def test_embed_query_sucesso_retorna_vetor_real():
    """Sucesso → vetor com dimensão correta e valores não-zero."""
    retriever = FAISSRetriever()
    fake_embedding = [0.1] * 1536
    with patch("src.retrieval.faiss_retriever.settings") as mock_settings:
        mock_settings.openai_api_key = "sk-fake-key"
        mock_settings.embedding_model = "text-embedding-ada-002"
        mock_settings.request_timeout = 30
        mock_settings.max_retries = 0
        with patch("openai.OpenAI") as mock_openai_cls:
            mock_client = MagicMock()
            mock_response = MagicMock()
            mock_response.data = [MagicMock(embedding=fake_embedding)]
            mock_client.embeddings.create.return_value = mock_response
            mock_openai_cls.return_value = mock_client
            vector = retriever._embed_query("prazo prescricional no CC")
    assert vector.shape == (1, 1536)
    assert float(vector.sum()) != 0.0, "vetor real não deve ser zero"


def test_config_snapshot_inclui_embedding_info():
    """Gate I: config_snapshot deve expor embedding_provider e embedding_model."""
    retriever = FAISSRetriever()
    snap = retriever.config_snapshot()
    assert "embedding_provider" in snap, "embedding_provider ausente no snapshot"
    assert "embedding_model" in snap, "embedding_model ausente no snapshot"
    assert "embedding_offline_mode" in snap, "embedding_offline_mode ausente no snapshot"
    assert snap["embedding_provider"] == "openai"


def test_engine_com_rag_nao_quebra_quando_embedding_falha():
    """com_rag + falha de embedding → engine retorna ResolutionResponse sem exceção."""
    engine = ResolutionEngine(model_version="gpt-4o-2024-08-06")
    with patch.object(engine._retriever, "_embed_query", return_value=np.zeros((1, 1536), dtype="float32")):
        try:
            resp = engine.resolve(
                question_id="q-gateI-5",
                question_text="O que é dolo direto de segundo grau?",
                ramo=RamoJuridico.PENAL,
                tipo_questao=TipoQuestao.OBJETIVA,
                regime=RegimeAvaliacao.COM_RAG,
            )
            assert isinstance(resp, ResolutionResponse)
        except Exception as exc:
            raise AssertionError(f"Engine quebrou com embedding zerado: {exc}")
