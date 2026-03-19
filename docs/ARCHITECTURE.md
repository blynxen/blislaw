# Arquitetura Técnica

## Visão geral

O sistema é composto por seis camadas independentes e substituíveis:

```
┌─────────────────────────────────────────────────────┐
│                      API (FastAPI)                   │
│          /classify   /resolve   /benchmark/run       │
└───────────────────────┬─────────────────────────────┘
                        │
        ┌───────────────┼───────────────┐
        ▼               ▼               ▼
 Classificador    Motor de          Harness de
 (Fase 4)         Resolução         Benchmark
                  (Fase 5)          (Fase 6)
        │               │               │
        └───────────────┼───────────────┘
                        │
              ┌─────────┴─────────┐
              ▼                   ▼
         FAISSRetriever      Pipeline de
         (Retrieval/RAG)     Ingestão
              │                   │
              ▼                   ▼
         Índice FAISS        Fontes Públicas
         (LINDB, CC,         (STF, STJ, TRFs,
          CP, etc.)           Planalto)
```

---

## Princípios de design

### 1. Fonte única de verdade
`src/schemas/models.py` define todos os contratos de domínio. A API não duplica schemas — ela reutiliza ou envelopa os modelos de domínio.

### 2. Isolamento causal
Cada componente tem responsabilidade única. Trocar de provedor LLM = substituir `_call_llm_structured`. Trocar de backend vetorial = substituir `FAISSRetriever`. Nenhuma mudança contamina os outros componentes.

### 3. Falha controlada, nunca opaca
Nenhuma falha interna vira HTTP 500 silencioso. Toda falha é capturada, categorizada e retornada como `validation_passed=False` com `failure_reasons` preenchido.

### 4. Auditabilidade por design
Toda execução registra: model_name, model_version, regime, contexto recuperado, metadados dos chunks, snapshot da configuração RAG, latência e custo.

---

## Componentes em detalhe

### API (`src/api/`)

**`app.py`** — três endpoints principais:

| Endpoint | Responsabilidade |
|---|---|
| `POST /classify` | Classifica questão por tipo, ramo, fonte e nível |
| `POST /resolve` | Resolve questão com trace jurídico estruturado |
| `POST /benchmark/run` | Executa benchmark comparável entre modelos |

**`schemas.py`** — contratos de request/response. Não duplica modelos de domínio.

---

### Classificador (`src/classification/classifier.py`)

Pipeline híbrido em três camadas:

```
Questão → Regras por keyword → Score de confiança
                                    │
                          ┌─────────┴─────────┐
                    Alta confiança        Baixa confiança
                          │                    │
                    Resultado direto    LLM fallback
                                             │
                                       Resultado + flag
```

Classifica por:
- **tipo**: `multipla_escolha`, `discursiva`, `objetiva`
- **ramo**: `penal`, `civel`, `administrativo`, `constitucional`, `tributario`, `outros`
- **fonte**: `legislacao`, `jurisprudencia`, `doutrina`, `interpretacao_juridica`
- **nível**: `compreensao`, `analise`, `raciocinio`, `geracao`

O `chain_type` resultante determina qual cadeia de resolução será usada.

---

### Motor de Resolução (`src/resolution/engine.py`)

Quatro blocos separados e agnósticos ao provedor:

#### Bloco 1: `_retrieve_context`
```python
def _retrieve_context(question_text, ramo) -> (chunks, metadata)
```
- Delega para `FAISSRetriever`
- Retorna chunks e metadados auditáveis
- Fallback controlado: índice ausente → listas vazias, sem exceção

#### Bloco 2: `_build_prompt`
```python
def _build_prompt(question_text, ramo, chunks, regime, tipo_questao) -> str
```
- Template LINDB estruturado
- Agnóstico ao provedor (não muda com troca de OpenAI → Anthropic)
- Injeta contexto RAG quando `regime == COM_RAG`
- Usa `settings.rag_top_k` (5) e `settings.rag_chunk_size` (1000)

#### Bloco 3: `_call_llm_structured`
```python
def _call_llm_structured(prompt) -> dict
```
- Cliente OpenAI com function calling
- Stub CI ativo quando SDK não instalado (não quebra testes)
- Captura: `RateLimitError`, `APITimeoutError`, `AuthenticationError`, `OpenAIError`
- Falha → `ValueError` propagado → `resolve()` → `validation_passed=False`

**Swap de provedor**: substituir apenas este método. Anthropic:
```python
# client.messages.create(model=..., tools=[...], tool_choice=...)
```

#### Bloco 4: `_parse_llm_response`
```python
def _parse_llm_response(raw: dict) -> ResolutionTrace
```
- Parser estrito: campo obrigatório ausente → `KeyError` → falha controlada
- Enum inválido de tipo de fonte → warning computável + fallback `LEGISLACAO`
- Nunca aceita texto livre como sucesso

#### Orquestrador: `resolve`
```python
def resolve(question_id, question_text, ramo, tipo_questao, regime) -> ResolutionResponse
```
Fluxo:
```
_retrieve_context → _build_prompt → _call_llm_structured → _parse_llm_response → _validate_trace
                                                                                        │
                                                                              ┌─────────┴─────────┐
                                                                        validation_passed=True  False
                                                                              │                  │
                                                                        ResolutionResponse  ResolutionResponse
                                                                        (trace completo)    (failure_reasons)
```

Ambos os caminhos retornam HTTP 200. 422 é reservado exclusivamente para payload inválido do cliente.

---

### FAISSRetriever (`src/retrieval/faiss_retriever.py`)

**Parâmetros oficiais v1** (fixados pelo protocolo):

| Parâmetro | Valor |
|---|---|
| `top_k` | 5 |
| `chunk_size` | 1000 |
| `chunk_overlap` | 150 |
| `reranking` | False |
| `embedding_provider` | openai |
| `embedding_model` | text-embedding-3-small |

**`ChunkMetadata`** — metadados por chunk recuperado:
```python
source_id: str          # ex: "stf", "planalto"
source_type: str        # "legislacao" ou "jurisprudencia"
document_id: str        # identificador do documento
chunk_id: str           # identificador do chunk
relevance_score: float  # score de similaridade
data_fonte: str         # data da norma/acórdão
tribunal: str           # tribunal de origem
url: str                # URL da fonte oficial
```

**`config_snapshot()`** — snapshot serializável para auditoria:
```python
{
  "top_k": 5,
  "chunk_size": 1000,
  "chunk_overlap": 150,
  "reranking": False,
  "index_path": "...",
  "embedding_provider": "openai",
  "embedding_model": "text-embedding-3-small",
  "embedding_offline_mode": False
}
```

**Fallbacks controlados**:
- Índice ausente → `([], [])` + warning loggado
- API key ausente → vetor zero + warning (modo offline/CI)
- Timeout/RateLimit/Auth → vetor zero + warning

---

### Pipeline de Ingestão (`src/data/pipeline.py`)

Padrão Strategy — coletores distintos por tipo documental:

```
run_pipeline()
    │
    ├── JURISPRUDENCIA → JurisprudenciaCollector
    │   ├── stf
    │   ├── stj
    │   ├── trf1 ... trf6
    │   └── tjs
    │
    └── LEGISLACAO → LegislacaoCollector
        └── planalto
```

**Allowlist explícita** — apenas fontes públicas inventariadas são aceitas. Fonte não registrada → bloqueio com log de auditoria.

**Metadados obrigatórios por item coletado**:
- `tribunal`, `data`, `classe_processual`, `assunto`, `relatoria`, `fonte`
- `source_type` (JURISPRUDENCIA ou LEGISLACAO)
- `license_status`, `redistribution_allowed`, `terms_url`

---

### Harness de Benchmark (`src/evaluation/harness.py`)

**`RunConfig`** — configuração de uma execução:
```python
model_name: str
model_version: str       # obrigatório — fingerprint por execução
regime: RegimeAvaliacao  # SEM_RAG ou COM_RAG
dataset_name: str
question_ids: List[str]
```

**`OperationalMetrics`** — métricas capturadas por run:
- latência (p50, p95, p99)
- tokens de entrada/saída
- custo estimado
- taxa de falhas
- fingerprint SHA256 da configuração

**Detecção de mudança silenciosa**: o fingerprint SHA256 detecta quando um modelo-provedor muda entre execuções sem aviso.

---

## Contratos de domínio

### `ResolutionTrace`
```python
delimitacao_problema: str
fundamento_normativo: str
lindb_applicable: bool
lindb_justification: Optional[str]   # obrigatório se lindb_applicable=False
aplicacao_lindb: Optional[str]       # obrigatório se lindb_applicable=True
justificativa_descarte: Optional[str] # obrigatório para multipla_escolha
conclusao_objetiva: str
citacoes_fontes: List[CitacaoFonte]  # ao menos uma obrigatória
confidence_score: float              # 0.0–1.0, mínimo 0.10
warnings: List[str]
```

### `ResolutionResponse`
```python
question_id: str
model_name: str
model_version: str
regime: RegimeAvaliacao
trace: Optional[ResolutionTrace]
retrieved_context: List[str]
retrieved_metadata: List[dict]
retrieval_config_snapshot: Optional[dict]
validation_passed: bool
failure_reasons: List[str]
latencia_ms: float
```

---

## Regras de validação

| Regra | Condição |
|---|---|
| Citação obrigatória | `len(citacoes_fontes) >= 1` |
| Descarte obrigatório | `tipo_questao == MULTIPLA_ESCOLHA` |
| Confidence mínimo | `confidence_score >= 0.10` |
| LINDB aplicável | `lindb_applicable=True → aplicacao_lindb não vazio` |
| LINDB inaplicável | `lindb_applicable=False → lindb_justification não vazio` |
| Enum inválido | Warning computável, não falha letal |
| Campo obrigatório ausente | Falha controlada → `validation_passed=False` |

---

## Segurança e governança

- Allowlist de fontes públicas — coleta não aceita URL arbitrária
- API key nunca logada
- Fingerprint por execução para detectar mudança silenciosa de modelo
- Todos os artefatos têm `source_id` e versão rastreáveis
- Falhas internas nunca viram HTTP 500 opaco
