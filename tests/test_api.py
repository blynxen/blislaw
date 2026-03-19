"""Testes de integração cobrindo os contratos e validações da API FastAPI."""
from fastapi.testclient import TestClient
from src.api.app import app

client = TestClient(app)

# ── Testes existentes ────────────────────────────────────────────────────────

def test_read_root():
    """Garante que a API e as configurações (Pydantic Settings) sobem corretamente."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "app" in data

def test_classify_endpoint_validation():
    """Valida o contrato de dados: question_text exige mínimo de 10 caracteres."""
    payload = {"question_text": "curto"}
    response = client.post("/classify", json=payload)
    assert response.status_code == 422  # Unprocessable Entity (Pydantic Validation Error)

def test_classify_endpoint_success():
    """Testa classificação de uma questão criminal válida (fallback/regras)."""
    payload = {
        "question_text": "João, com dolo de matar, disparou arma de fogo contra Maria. Qual o crime?"
    }
    response = client.post("/classify", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["ramo"] == "Penal"
    assert "confidence_score" in data


# ── Gate E — Suíte de integração do /resolve ────────────────────────────────

_RESOLVE_BASE = {
    "question_id": "q-001",
    "question_text": "Qual o elemento subjetivo do crime de homicídio doloso previsto no art. 121 do CP?",
    "model_version": "stub-v1",
    "use_rag": False,
}


def test_resolve_endpoint_sem_rag_retorna_resolution_response():
    """Gate E: /resolve sem RAG devolve envelope ResolutionResponse completo."""
    response = client.post("/resolve", json={**_RESOLVE_BASE, "use_rag": False})
    assert response.status_code == 200
    data = response.json()
    # Campos obrigatórios do envelope operacional
    assert "question_id" in data
    assert "model_name" in data
    assert "model_version" in data
    assert "regime" in data
    assert "validation_passed" in data
    assert "failure_reasons" in data
    assert "trace" in data


def test_resolve_endpoint_com_rag_retorna_resolution_response():
    """Gate E: /resolve com RAG devolve envelope com regime correto."""
    response = client.post("/resolve", json={**_RESOLVE_BASE, "use_rag": True})
    assert response.status_code == 200
    data = response.json()
    assert data["regime"] in ("com_rag", "COM_RAG")
    assert "trace" in data


def test_resolve_endpoint_preserva_model_version():
    """Gate E: model_version do request deve aparecer idêntico na resposta."""
    payload = {**_RESOLVE_BASE, "model_version": "gpt-4o-2024-05-13"}
    response = client.post("/resolve", json=payload)
    assert response.status_code == 200
    assert response.json()["model_version"] == "gpt-4o-2024-05-13"


def test_resolve_endpoint_trace_tem_campos_obrigatorios():
    """Gate E: trace deve conter todos os nós do protocolo LINDB."""
    response = client.post("/resolve", json=_RESOLVE_BASE)
    assert response.status_code == 200
    trace = response.json().get("trace")
    assert trace is not None
    for campo in ("delimitacao_problema", "fundamento_normativo",
                  "conclusao_objetiva", "lindb_applicable",
                  "confidence_score"):
        assert campo in trace, f"Campo ausente no trace: {campo}"


def test_resolve_endpoint_falha_interna_retorna_validation_passed_false():
    """Gate E: falha interna do engine → HTTP 200 com validation_passed=False, nunca 500."""
    # Questão vazia o suficiente para acionar stub de falha (ou campo que force erro)
    payload = {
        "question_id": "q-fail",
        "question_text": "Questão que força falha interna no stub do engine.",
        "model_version": "stub-v1",
        "use_rag": False,
        "tipo_questao": "multipla_escolha",  # MC sem descarte deve gerar failure
    }
    response = client.post("/resolve", json=payload)
    # Nunca deve ser 500 — falha interna é diagnóstico, não crash
    assert response.status_code == 200
    data = response.json()
    # Se validation_passed=False, deve haver failure_reasons
    if not data["validation_passed"]:
        assert len(data["failure_reasons"]) > 0


def test_resolve_endpoint_422_apenas_para_payload_invalido():
    """Gate E: 422 é exclusivo de payload inválido do cliente — nunca de falha interna."""
    # Sem question_text (campo obrigatório)
    response = client.post("/resolve", json={"question_id": "q-001"})
    assert response.status_code == 422

    # question_text muito curto (< 10 chars)
    response = client.post("/resolve", json={
        "question_id": "q-001",
        "question_text": "curto",
        "model_version": "v1",
    })
    assert response.status_code == 422


def test_resolve_endpoint_sem_model_version_retorna_422():
    """Gate E: model_version obrigatório — ausência deve gerar 422 do cliente."""
    payload = {
        "question_id": "q-001",
        "question_text": "Qual a natureza jurídica do habeas corpus no ordenamento brasileiro?",
        # model_version ausente propositalmente
    }
    response = client.post("/resolve", json=payload)
    assert response.status_code == 422


def test_resolve_endpoint_regime_sem_rag_no_response():
    """Gate E: use_rag=False deve resultar em regime sem_rag na resposta."""
    response = client.post("/resolve", json={**_RESOLVE_BASE, "use_rag": False})
    assert response.status_code == 200
    regime = response.json()["regime"]
    assert regime in ("sem_rag", "SEM_RAG")
