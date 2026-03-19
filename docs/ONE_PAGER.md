# One-Pager — Plataforma de Inteligência Jurídica + Benchmark de LLMs

---

## O que é

Uma infraestrutura de IA para o Direito Brasileiro que unifica:

1. **Benchmark acadêmico** — avalia e compara LLMs em tarefas jurídicas com rigor metodológico
2. **Plataforma de produto** — classifica, resolve e fundamenta questões jurídicas de forma auditável

---

## O problema

Soluções de IA jurídica hoje entregam texto convincente, mas sem:
- rastreabilidade de fontes
- separação entre falha de retrieval e falha de raciocínio
- comparação justa entre modelos
- controle de alucinação verificável
- reprodutibilidade para pesquisa

---

## Nossa solução

**ResolutionTrace**: toda resposta inclui raciocínio estruturado obrigatório:
- delimitação do problema
- fundamento normativo com fonte citada
- aplicação da LINDB quando cabível
- justificativa de descarte de alternativas
- conclusão objetiva
- confidence score e warnings

**ResolutionResponse**: envelope operacional com:
- contexto recuperado (RAG auditável)
- snapshot da configuração de retrieval
- fingerprint do modelo/versão
- latência e custo
- validation_passed + failure_reasons

---

## Diferenciais

| Diferencial | Impacto |
|---|---|
| Benchmark nativo para o direito brasileiro | Avaliação válida, não adaptação de benchmark estrangeiro |
| Dois regimes: sem RAG e com RAG | Separa qualidade do modelo da qualidade do retrieval |
| Structured output obrigatório | Reduz alucinação, facilita scoring e diagnóstico |
| Fallback controlado | Falha do provedor vira diagnóstico, não erro 500 |
| Model-agnostic | Troca de LLM sem quebrar contratos |
| Cadeia de custódia do contexto | Auditável: o que o modelo viu, com qual config |

---

## Para quem

- **Edtechs / preparatórios**: classificação, resolução e geração de questões com qualidade jurídica mensurável
- **Legaltechs**: respostas auditáveis com controle de risco de alucinação
- **Academia**: benchmark reproduzível para publicação e leaderboard
- **Times de inovação**: comparação objetiva de modelos antes da adoção

---

## Estado atual

- ✅ Arquitetura implementada e saneada
- ✅ API com endpoints `/classify`, `/resolve`, `/benchmark/run`
- ✅ RAG auditável com FAISS local (top-k=5, chunk-size=1000)
- ✅ Motor de resolução com structured output e protocolo LINDB
- ✅ Fallback controlado em todos os níveis
- ✅ Documentação robusta
- 🔄 Homologação final por execução em ambiente com dependências instaladas
- 🔜 Piloto com casos jurídicos reais e avaliação humana

---

## Próximos marcos

1. Homologação empírica completa (pytest)
2. Piloto com conjunto real de questões jurídicas
3. Avaliação humana do ResolutionTrace
4. Leaderboard público v1
5. Pacote acadêmico e paper

---

## Contato e repositório

Documentação: `docs/`  
Protocolo científico: `docs/BENCHMARK_PROTOCOL.md`  
Arquitetura: `docs/ARCHITECTURE.md`  
API: `docs/API.md`  
Roadmap: `docs/ROADMAP.md`

---

*Uma infraestrutura de confiança para IA jurídica no Brasil.*
