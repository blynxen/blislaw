# Plataforma de Inteligência Jurídica & Benchmark de LLMs no Direito Brasileiro

> **Uma infraestrutura de confiança para IA jurídica no Brasil** — não apenas responde, mas fundamenta, rastreia, compara e diagnostica.

---

## O Problema que Resolvemos

Hoje, usar LLMs em direito tem cinco problemas sérios:

| Problema | Como se manifesta |
|---|---|
| Sem avaliação séria no Brasil | Benchmarks estrangeiros não refletem o ordenamento brasileiro |
| Respostas plausíveis ≠ válidas | O modelo "soa bem" mas cita norma revogada |
| Sem rastreabilidade | Impossível saber o que o modelo viu e por que concluiu |
| Dependência de fornecedor | Troca de modelo quebra tudo |
| Diagnóstico superficial | Só "certo/errado", sem localizar onde falhou |

Este projeto resolve os cinco.

---

## O que é este projeto

Duas frentes unificadas em uma base de código:

### 1. Benchmark Acadêmico de LLMs no Direito Brasileiro
Infraestrutura científica para avaliar modelos de linguagem em tarefas jurídicas brasileiras — penal, cível e administrativo — com suporte nativo a dois regimes desde a v1:
- **sem RAG** — mede o conhecimento paramétrico do modelo
- **com RAG** — mede a capacidade de usar contexto recuperado de fontes oficiais

Resultado: **leaderboard + diagnóstico de falhas**, não só ranking.

### 2. Plataforma de Inteligência para Preparação Jurídica
API orientada a produto para:
- classificar questões jurídicas por metadados
- resolver questões com fundamentação estruturada (protocolo LINDB)
- gerar novas questões
- corrigir respostas com rubrica
- comparar modelos sob critérios jurídicos, técnicos e operacionais

Trilhas iniciais: OAB, magistratura, carreiras policiais, carreiras de controle.

---

## Por que usar este projeto

### Porque ele é auditável
Você não recebe só uma resposta. Você recebe:
- o raciocínio estruturado passo a passo
- as fontes citadas com trecho relevante
- o contexto exato que foi recuperado pelo RAG
- a configuração do retrieval (top-k, chunk size, embedding model)
- a versão exata do modelo que gerou a resposta
- a latência e o custo operacional

### Porque ele separa onde o modelo falhou
O sistema distingue:
- **falha de retrieval** — o índice não trouxe a norma correta
- **falha de grounding** — a norma estava no contexto, mas o modelo ignorou
- **falha de raciocínio** — o modelo aplicou a norma errada
- **falha de contrato** — o modelo não seguiu o structured output
- **falha operacional** — timeout, rate limit, indisponibilidade

### Porque ele é reproduzível
- fingerprint por execução (model_name + model_version)
- snapshot imutável da configuração RAG
- parâmetros fixados por protocolo (top_k=5, chunk_size=1000)
- versionamento de dataset e prompts

### Porque ele é model-agnostic
Trocar de GPT-4o para Claude ou DeepSeek = substituir um método (`_call_llm_structured`). O contrato, o trace jurídico e os testes permanecem intactos.

### Porque ele reduz risco de alucinação
O motor não aceita texto livre como saída. Ele exige structured output com:
- fundamento normativo não vazio
- ao menos uma citação de fonte
- justificativa de descarte (para múltipla escolha)
- análise LINDB quando aplicável

Se o modelo não cumprir, a resposta é marcada como `validation_passed=False` — nunca como sucesso silencioso.

---

## Instalação rápida

```bash
# 1. Clonar o repositório
git clone <url-do-repositorio>
cd <nome-do-projeto>

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Configurar variáveis de ambiente
export OPENAI_API_KEY="sua-chave-aqui"
export VECTOR_STORE_PATH="./data/faiss_index"  # opcional para testes

# 4. Rodar os testes
pytest tests/

# 5. Subir a API
uvicorn src.api.app:app --reload
```

A API estará disponível em `http://localhost:8000`. Documentação interativa em `http://localhost:8000/docs`.

---

## Uso básico

### Classificar uma questão

```bash
curl -X POST http://localhost:8000/classify \
  -H "Content-Type: application/json" \
  -d '{
    "question_text": "João foi denunciado por furto simples. O Ministério Público requereu a prisão preventiva. Analise os requisitos legais."
  }'
```

Resposta:
```json
{
  "tipo": "discursiva",
  "ramo": "penal",
  "fonte": "legislacao",
  "nivel": "raciocinio",
  "confidence_score": 0.87,
  "needs_llm_fallback": false,
  "chain_type": "resolve_penal_standard"
}
```

### Resolver uma questão (sem RAG)

```bash
curl -X POST http://localhost:8000/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "question_id": "q-001",
    "question_text": "À luz da LINDB, como o juiz deve proceder diante de lacuna normativa?",
    "model_name": "gpt-4o",
    "model_version": "gpt-4o-2024-08-06",
    "use_rag": false,
    "tipo_questao": "discursiva"
  }'
```

### Resolver uma questão (com RAG)

```bash
curl -X POST http://localhost:8000/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "question_id": "q-002",
    "question_text": "Analise os requisitos da responsabilidade civil subjetiva no CC/2002.",
    "model_name": "gpt-4o",
    "model_version": "gpt-4o-2024-08-06",
    "use_rag": true,
    "tipo_questao": "multipla_escolha"
  }'
```

### Rodar um benchmark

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

## Estrutura do projeto

```
├── src/
│   ├── api/
│   │   ├── app.py          # FastAPI — endpoints /classify, /resolve, /benchmark/run
│   │   └── schemas.py      # Contratos de request/response da API
│   ├── classification/
│   │   └── classifier.py   # Classificador híbrido (regras + LLM fallback)
│   ├── config/
│   │   └── settings.py     # Configurações globais (Pydantic Settings)
│   ├── data/
│   │   └── pipeline.py     # Pipeline de ingestão (Strategy: legislação vs jurisprudência)
│   ├── evaluation/
│   │   └── harness.py      # Harness de benchmark (sem RAG + com RAG)
│   ├── resolution/
│   │   └── engine.py       # Motor de resolução jurídica (protocolo LINDB)
│   ├── retrieval/
│   │   └── faiss_retriever.py  # FAISSRetriever com metadados auditáveis
│   └── schemas/
│       └── models.py       # Contratos de domínio (fonte única de verdade)
├── tests/
│   ├── test_api.py
│   ├── test_harness.py
│   ├── test_pipeline.py
│   ├── test_resolution.py
│   └── test_retrieval.py
├── docs/
│   ├── ARCHITECTURE.md
│   ├── BENCHMARK_PROTOCOL.md
│   ├── API.md
│   └── ROADMAP.md
├── conftest.py
├── pytest.ini
└── requirements.txt
```

---

## Para quem é este projeto

| Perfil | Uso principal |
|---|---|
| **Pesquisadores** | Benchmark reproduzível para publicação acadêmica |
| **EdTechs / Preparatórios** | Classificação, resolução e geração de questões |
| **LegalTechs** | Motor de resolução auditável com grounding real |
| **Times de inovação jurídica** | Comparação de modelos com diagnóstico de falhas |
| **Escritórios e tribunais** | Infraestrutura de IA com rastreabilidade e governança |

---

## Documentação completa

- [Arquitetura técnica](docs/ARCHITECTURE.md)
- [Protocolo do benchmark](docs/BENCHMARK_PROTOCOL.md)
- [Referência da API](docs/API.md)
- [Roadmap](docs/ROADMAP.md)

---

## Licença e dados

- Código: MIT License
- Dados: somente fontes públicas (STF, STJ, TRFs, Planalto)
- Cada fonte tem checklist de licença, termos de uso e política de redistribuição documentados

---

## Status do projeto

| Componente | Status |
|---|---|
| API (classify, resolve, benchmark) | ✅ Implementado |
| Classificador híbrido | ✅ Implementado |
| Motor de resolução (protocolo LINDB) | ✅ Implementado |
| RAG com FAISS local | ✅ Implementado |
| Embeddings OpenAI com fallback | ✅ Implementado |
| Harness de benchmark | ✅ Implementado |
| Pipeline de ingestão (Strategy) | ✅ Implementado |
| Schemas e contratos Pydantic | ✅ Implementado |
| Testes unitários e de integração | ✅ Implementado |
| Homologação em ambiente completo | 🔄 Próximo passo |
| Índice FAISS populado com dados reais | 🔄 Fase 3 |
| LLM-as-judge calibrado | 📋 Fase 7 |
| Leaderboard público | 📋 Fase 8 |
| Pacote acadêmico reproduzível | 📋 Fase 9 |
