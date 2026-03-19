# Roadmap

## Estado atual (v1 — infraestrutura implementada)

A base técnica está implementada e saneada. O que existe hoje:

| Componente | Estado |
|---|---|
| API com endpoints /classify, /resolve, /benchmark/run | ✅ |
| Classificador híbrido (regras + LLM fallback) | ✅ |
| Motor de resolução com protocolo LINDB | ✅ |
| Structured outputs com function calling OpenAI | ✅ |
| FAISSRetriever com metadados auditáveis | ✅ |
| Embeddings OpenAI com fallback controlado | ✅ |
| Pipeline de ingestão com padrão Strategy | ✅ |
| Schemas e contratos Pydantic (fonte única de verdade) | ✅ |
| Harness de benchmark (sem RAG + com RAG) | ✅ |
| Testes unitários e de integração | ✅ |
| Documentação técnica e de produto | ✅ |

---

## Próximos passos imediatos

### 1. Homologação por execução
**O que é:** rodar a suíte de testes completa em ambiente com dependências instaladas.

```bash
pip install -r requirements.txt
pytest tests/test_resolution.py
pytest tests/test_api.py
pytest tests/test_retrieval.py
```

**Critério de conclusão:** todos os testes passam sem `AttributeError`, sem `ModuleNotFoundError`, sem divergência de contrato.

### 2. Popular o índice FAISS
**O que é:** rodar o pipeline de ingestão para coletar legislação e jurisprudência reais e indexar no FAISS local.

**Fontes prioritárias v1:**
- Planalto (LINDB, CC/2002, CP, CPP, CPC/2015, CF/88)
- STF (jurisprudência penal e constitucional)
- STJ (jurisprudência cível e administrativa)

**Critério de conclusão:** `FAISSRetriever.is_available()` retorna `True` e `retrieve()` retorna chunks reais com metadados.

### 3. Piloto com casos jurídicos reais
**O que é:** executar o motor em um conjunto pequeno (50–100 questões) de casos reais anotados por juristas.

**O que avaliar:**
- O trace é juridicamente coerente?
- As citações de fonte existem e são relevantes?
- A LINDB foi aplicada corretamente?
- O RAG melhorou a qualidade vs sem RAG?

**Critério de conclusão:** revisão humana de amostra com taxa de aprovação ≥ 70%.

---

## Curto prazo (próximos 2–3 meses)

### Fase 3 — Coleta de dados públicos
- Pipeline de coleta automatizado para STF, STJ, TRFs
- Pipeline de coleta para legislação consolidada (Planalto)
- Metadados obrigatórios por documento
- Inventário versionado de fontes com status de licença
- Checklist legal por fonte (termos de uso, redistribuição, retenção)

### Fase 4 — Curadoria e ground truth
- Regras de limpeza textual, deduplicação e normalização
- Conjunto anotado por tarefa
- Ground truth para tarefas objetivas e abertas
- Relatório de qualidade da anotação
- Quality gates numéricos (taxa de erro < 5%)

### Fase 5 — Splits e controle de contaminação
- Split temporal: calibração/dev/teste por data
- Split por fonte/tribunal para reduzir vazamento
- Subset anti-contaminação para raciocínio aplicado
- Conjunto cego privado para ranking final

---

## Médio prazo (3–6 meses)

### Fase 6 — Avaliação automática e LLM-as-judge
- Matriz tarefa → métrica com definição operacional
- Métricas automáticas por tipo de tarefa
- Pipeline de LLM-as-judge calibrado contra avaliação humana
- Medidas de concordância (Cohen's Kappa ≥ 0.65 vs humanos)
- Estimativa de incerteza estatística (IC 95%)

### Fase 7 — Avaliação humana
- Painel de avaliadores com formação jurídica
- Protocolo de avaliação cega
- Dupla anotação + adjudicação
- Concordância mínima: Kappa ≥ 0.70 antes de consolidar score

### Fase 8 — Robustez adversarial
- Suite de prompt injection, jailbreak, ruído textual
- Variações de formato jurídico
- Norma revogada no contexto RAG
- Relatório de degradação por cenário

### Expansão da plataforma educacional
- Geração de questões por blueprint paramétrico
- Correção discursiva por rubrica
- Feedback explicativo orientado a aprendizado
- Trilhas por carreira (OAB, magistratura, carreiras policiais)

---

## Longo prazo (6–12 meses)

### Fase 9 — Ranking e diagnóstico público
- Leaderboard por tarefa, área jurídica e regime
- Relatório de falhas por categoria (alucinação, inconsistência, viés)
- Análise de trade-off qualidade/latência/custo
- Painel comparativo com pontos fortes/fracos por modelo

### Fase 10 — Pacote acadêmico reproduzível
- Dataset versionado e congelado (v1 frozen)
- Código de avaliação público
- Ambiente de execução imutável (container Docker)
- Dependências pinadas, seeds fixas, fingerprint de runtime
- Guia de replicação em ambiente limpo (clean-room run)
- Draft de paper com método, resultados, limitações e ética

### Expansão de domínios
- Tributário
- Trabalhista
- Processual civil e penal
- Constitucional

### Expansão de fontes
- TRF1 a TRF6
- TJs estaduais prioritários
- Diário Oficial da União
- Doutrina (com controle de licença)

---

## Decisões arquiteturais abertas

| Decisão | Status | Impacto |
|---|---|---|
| Reranking no RAG | Desligado na v1 | Ligar pode melhorar qualidade mas reduz reprodutibilidade |
| pgvector vs FAISS | FAISS na v1 | pgvector facilita auditoria por query em produção |
| Avaliação multi-modelo simultânea | Sequencial na v1 | Paralelo reduz tempo mas aumenta complexidade |
| Política de atualização de modelos | A definir | Como tratar quando GPT-4o lança nova versão? |
| Abertura do conjunto de teste | Privado | Quando e como tornar público sem comprometer o benchmark? |

---

## Governança

### Cadência de revisão
- **Quinzenal**: planejamento técnico e revisão de gates
- **Mensal**: revisão executiva de metas e riscos

### Donos por frente
| Frente | Responsabilidade |
|---|---|
| Dados | Coleta, curadoria, licenciamento |
| Modelos | Integração, avaliação, benchmark |
| Avaliação | Rubricas, anotação, LLM-as-judge |
| Produto | API, plataforma educacional, UX |
| Compliance | Licenças, ética, risco jurídico |

### Registro de decisões
Todas as decisões arquiteturais relevantes são registradas em ADR (Architecture Decision Record) para manter histórico técnico auditável.

---

## Critério de sucesso do programa

O projeto será considerado bem-sucedido quando:

1. **Benchmark**: entregar leaderboard público com metodologia reproduzível e diagnóstico de falhas acionável para pelo menos 5 modelos avaliados nos 3 domínios jurídicos
2. **Plataforma**: atingir desempenho competitivo em simulados reais por trilha de carreira, com qualidade jurídica auditável nas respostas
3. **Operação**: operar com custo e latência sustentáveis para escala, com governança ativa e previsibilidade de entrega
4. **Academia**: submeter paper com método, resultados, limitações e considerações éticas

---

## Como contribuir

### Para pesquisadores
- Propor questões para o conjunto de calibração
- Participar como avaliador humano
- Revisar rubricas de avaliação
- Propor novos domínios jurídicos

### Para engenheiros
- Implementar novos coletores de fontes públicas
- Adicionar suporte a novos provedores de LLM
- Melhorar o pipeline de curadoria
- Implementar métricas automáticas adicionais

### Para juristas
- Validar ground truth
- Revisar traces do motor de resolução
- Calibrar o LLM-as-judge
- Identificar vieses e inconsistências sistemáticas

---

*Última atualização: v1.0 — infraestrutura base implementada.*
