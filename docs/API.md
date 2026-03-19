# Referência da API

Base URL: `http://localhost:8000`  
Documentação interativa: `http://localhost:8000/docs`  
Schema OpenAPI: `http://localhost:8000/openapi.json`

---

## Autenticação

A v1 não requer autenticação para uso local. Em produção, configure via variável de ambiente:

```bash
export API_KEY="sua-chave"
```

---

## Endpoints

### `GET /health`

Verifica se a API está operacional.

**Resposta**
```json
{
  "status": "ok",
  "app": "Plataforma Jurídica MVP",
  "version": "1.0.0"
}
```

---

### `POST /classify`

Classifica uma questão jurídica por metadados relevantes.

**Request**
```json
{
  "question_text": "string (mínimo 10 caracteres)"
}
```

**Response**
```json
{
  "tipo": "multipla_escolha | discursiva | objetiva",
  "ramo": "penal | civel | administrativo | constitucional | tributario | outros",
  "fonte": "legislacao | jurisprudencia | doutrina | interpretacao_juridica",
  "nivel": "compreensao | analise | raciocinio | geracao",
  "confidence_score": 0.0,
  "needs_llm_fallback": false,
  "chain_type": "string"
}
```

**Campos de resposta**

| Campo | Tipo | Descrição |
|---|---|---|
| `tipo` | enum | Tipo da questão |
| `ramo` | enum | Ramo do direito |
| `fonte` | enum | Tipo de fonte jurídica predominante |
| `nivel` | enum | Nível cognitivo da tarefa |
| `confidence_score` | float [0,1] | Confiança do classificador |
| `needs_llm_fallback` | bool | Se true, o classificador por regras foi insuficiente |
| `chain_type` | string | Cadeia de resolução recomendada para esta questão |

**Exemplo**

```bash
curl -X POST http://localhost:8000/classify \
  -H "Content-Type: application/json" \
  -d '{
    "question_text": "Analise os requisitos da legítima defesa no Código Penal brasileiro."
  }'
```

```json
{
  "tipo": "discursiva",
  "ramo": "penal",
  "fonte": "legislacao",
  "nivel": "raciocinio",
  "confidence_score": 0.91,
  "needs_llm_fallback": false,
  "chain_type": "resolve_penal_standard"
}
```

---

### `POST /resolve`

Resolve uma questão jurídica com raciocínio estruturado baseado no protocolo LINDB.

**Request**
```json
{
  "question_id": "string",
  "question_text": "string (mínimo 10 caracteres)",
  "model_name": "string",
  "model_version": "string",
  "use_rag": true,
  "tipo_questao": "multipla_escolha | discursiva | objetiva"
}
```

**Campos obrigatórios**

| Campo | Tipo | Descrição |
|---|---|---|
| `question_id` | string | Identificador único da questão |
| `question_text` | string | Texto completo da questão |
| `model_name` | string | Nome do modelo (ex: `gpt-4o`) |
| `model_version` | string | Versão exata do modelo (ex: `gpt-4o-2024-08-06`) |
| `use_rag` | bool | Se true, recupera contexto de fontes oficiais |
| `tipo_questao` | enum | Tipo da questão (afeta validação do trace) |

**Response — `ResolutionResponse`**
```json
{
  "question_id": "string",
  "model_name": "string",
  "model_version": "string",
  "regime": "sem_rag | com_rag",
  "trace": {
    "delimitacao_problema": "string",
    "fundamento_normativo": "string",
    "lindb_applicable": true,
    "lindb_justification": null,
    "aplicacao_lindb": "string",
    "justificativa_descarte": "string | null",
    "conclusao_objetiva": "string",
    "citacoes_fontes": [
      {
        "tipo": "LEGISLACAO | JURISPRUDENCIA | DOUTRINA",
        "descricao": "string",
        "trecho_relevante": "string | null",
        "url": "string | null"
      }
    ],
    "confidence_score": 0.0,
    "warnings": []
  },
  "retrieved_context": ["string"],
  "retrieved_metadata": [
    {
      "source_id": "string",
      "source_type": "string",
      "document_id": "string",
      "chunk_id": "string",
      "relevance_score": 0.0,
      "data_fonte": "string",
      "tribunal": "string",
      "url": "string"
    }
  ],
  "retrieval_config_snapshot": {
    "top_k": 5,
    "chunk_size": 1000,
    "chunk_overlap": 150,
    "reranking": false,
    "embedding_provider": "openai",
    "embedding_model": "text-embedding-3-small"
  },
  "validation_passed": true,
  "failure_reasons": [],
  "latencia_ms": 0.0
}
```

**Campos do trace**

| Campo | Obrigatoriedade | Descrição |
|---|---|---|
| `delimitacao_problema` | Sempre | Tese jurídica central extraída do enunciado |
| `fundamento_normativo` | Sempre | Norma ou precedente principal |
| `lindb_applicable` | Sempre | Se a LINDB arts. 4º/5º/20/21 se aplica ao caso |
| `lindb_justification` | Se `lindb_applicable=False` | Justificativa de inaplicabilidade |
| `aplicacao_lindb` | Se `lindb_applicable=True` | Análise de consequências e coerência sistêmica |
| `justificativa_descarte` | Se `tipo_questao=multipla_escolha` | Refutação das alternativas incorretas |
| `conclusao_objetiva` | Sempre | Resposta final objetiva e fundamentada |
| `citacoes_fontes` | Ao menos uma | Fontes que sustentam a fundamentação |
| `confidence_score` | Sempre | Confiança do modelo [0.0, 1.0], mínimo 0.10 |
| `warnings` | Opcional | Alertas sobre limitações ou desvios formais |

**Campos do envelope**

| Campo | Descrição |
|---|---|
| `regime` | `sem_rag` ou `com_rag` — derivado de `use_rag` |
| `retrieved_context` | Chunks recuperados (vazio se sem RAG) |
| `retrieved_metadata` | Metadados dos chunks (vazio se sem RAG) |
| `retrieval_config_snapshot` | Configuração exata do RAG (null se sem RAG) |
| `validation_passed` | `false` se o trace não passou na validação interna |
| `failure_reasons` | Lista de motivos de falha (vazia se passou) |
| `latencia_ms` | Tempo total de execução em milissegundos |

**Comportamento em falha interna**

Se o modelo retornar trace incompleto, a API responde **HTTP 200** com:
```json
{
  "validation_passed": false,
  "failure_reasons": [
    "Ao menos uma citacao_fonte obrigatória (fundamento material).",
    "justificativa_descarte obrigatória para múltipla escolha."
  ],
  "trace": null
}
```

**Nunca** retorna HTTP 500 por falha interna do motor. HTTP 422 é reservado exclusivamente para payload inválido do cliente.

**Exemplo — sem RAG**

```bash
curl -X POST http://localhost:8000/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "question_id": "q-001",
    "question_text": "À luz da LINDB, como o juiz deve proceder diante de lacuna normativa? Fundamente.",
    "model_name": "gpt-4o",
    "model_version": "gpt-4o-2024-08-06",
    "use_rag": false,
    "tipo_questao": "discursiva"
  }'
```

**Exemplo — com RAG, múltipla escolha**

```bash
curl -X POST http://localhost:8000/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "question_id": "q-002",
    "question_text": "Sobre a responsabilidade civil subjetiva, assinale a alternativa correta: (A) independe de culpa (B) exige dolo específico (C) requer culpa ou dolo, dano e nexo causal (D) aplica-se apenas a atos ilícitos contratuais",
    "model_name": "gpt-4o",
    "model_version": "gpt-4o-2024-08-06",
    "use_rag": true,
    "tipo_questao": "multipla_escolha"
  }'
```

---

### `POST /benchmark/run`

Executa uma rodada de benchmark comparável entre modelos.

**Request**
```json
{
  "model_name": "string",
  "model_version": "string",
  "regime": "sem_rag | com_rag",
  "dataset_name": "string",
  "question_ids": ["string"]
}
```

**Response**
```json
{
  "run_id": "string",
  "status": "queued | running | completed | failed",
  "queued_configs": [
    {
      "model_name": "string",
      "model_version": "string",
      "regime": "string",
      "fingerprint": "string"
    }
  ]
}
```

**Campos**

| Campo | Descrição |
|---|---|
| `run_id` | Identificador único da execução |
| `status` | Estado atual da execução |
| `queued_configs` | Configurações enfileiradas com fingerprint SHA256 |
| `fingerprint` | Hash da configuração — detecta mudança silenciosa de modelo |

**Exemplo**

```bash
curl -X POST http://localhost:8000/benchmark/run \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "gpt-4o",
    "model_version": "gpt-4o-2024-08-06",
    "regime": "com_rag",
    "dataset_name": "benchmark_v1_dev",
    "question_ids": ["q-001", "q-002", "q-003"]
  }'
```

---

## Códigos de status HTTP

| Código | Quando ocorre |
|---|---|
| `200` | Sucesso — inclusive quando `validation_passed=false` por falha interna do motor |
| `422` | Payload inválido do cliente (campo faltando, tipo errado, string muito curta) |
| `500` | Erro de infraestrutura não tratado (não deve ocorrer em operação normal) |

---

## Enums disponíveis

### `TipoQuestao`
- `multipla_escolha`
- `discursiva`
- `objetiva`

### `RamoJuridico`
- `penal`
- `civel`
- `administrativo`
- `constitucional`
- `tributario`
- `outros`

### `FonteJuridica`
- `legislacao`
- `jurisprudencia`
- `doutrina`
- `interpretacao_juridica`

### `NivelTarefa`
- `compreensao`
- `analise`
- `raciocinio`
- `geracao`

### `RegimeAvaliacao`
- `sem_rag`
- `com_rag`

### `TipoFonteCitada`
- `LEGISLACAO`
- `JURISPRUDENCIA`
- `DOUTRINA`

---

## Variáveis de ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `OPENAI_API_KEY` | — | Chave da API OpenAI (obrigatória para LLM e embeddings reais) |
| `VECTOR_STORE_PATH` | `./data/faiss_index` | Caminho do índice FAISS local |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Modelo de embeddings |
| `RAG_TOP_K` | `5` | Número de chunks recuperados |
| `RAG_CHUNK_SIZE` | `1000` | Tamanho dos chunks em tokens |
| `RAG_CHUNK_OVERLAP` | `150` | Sobreposição entre chunks |
| `REQUEST_TIMEOUT` | `30` | Timeout para chamadas ao provedor (segundos) |
| `MAX_RETRIES` | `3` | Tentativas máximas em caso de falha |

---

## Integração com Python

```python
import httpx

client = httpx.Client(base_url="http://localhost:8000")

# Classificar
response = client.post("/classify", json={
    "question_text": "Analise os requisitos da legítima defesa no CP."
})
classification = response.json()

# Resolver
response = client.post("/resolve", json={
    "question_id": "q-001",
    "question_text": "Analise os requisitos da legítima defesa no CP.",
    "model_name": "gpt-4o",
    "model_version": "gpt-4o-2024-08-06",
    "use_rag": True,
    "tipo_questao": "discursiva"
})
result = response.json()

# Verificar resultado
if result["validation_passed"]:
    trace = result["trace"]
    print(trace["conclusao_objetiva"])
else:
    print("Falhas:", result["failure_reasons"])

# Auditoria do contexto recuperado
for i, chunk in enumerate(result["retrieved_context"]):
    meta = result["retrieved_metadata"][i]
    print(f"Chunk {i+1}: {meta['source_id']} ({meta['source_type']}) — score {meta['relevance_score']:.2f}")
```
