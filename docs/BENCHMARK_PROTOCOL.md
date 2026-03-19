# Protocolo do Benchmark

## Objetivo científico

Avaliar modelos de linguagem em tarefas jurídicas do ordenamento brasileiro com rigor metodológico suficiente para suportar publicação acadêmica e comparação justa entre modelos.

O benchmark responde três perguntas:
1. **Qual modelo performa melhor** em tarefas jurídicas brasileiras?
2. **Onde e por que cada modelo falha** — retrieval, raciocínio, grounding, contrato estruturado?
3. **Qual o custo operacional** de cada modelo por tarefa e regime?

---

## Escopo v1

### Domínios jurídicos
- Penal
- Cível
- Administrativo

### Regimes de avaliação
- **sem RAG** — modelo responde apenas com conhecimento paramétrico
- **com RAG** — modelo recebe contexto recuperado de fontes oficiais

Ambos os regimes são executados desde a v1 para permitir comparação direta.

### Natureza
Pesquisa acadêmica. Sem fine-tuning dos modelos avaliados. Sem ajuste de pesos no benchmark oficial.

---

## Nomenclatura dos conjuntos

| Conjunto | Uso |
|---|---|
| **calibração** | Desenvolvimento de rubricas e ajuste de thresholds |
| **dev** | Desenvolvimento e debugging de pipeline |
| **teste** | Avaliação oficial — nunca usado para ajuste |
| **teste cego** | Conjunto privado para ranking final |

**Não existe conjunto de "treino"** no benchmark oficial — os modelos são avaliados sem ajuste de pesos.

---

## Taxonomia de tarefas

### Por nível cognitivo

| Nível | Descrição | Exemplo |
|---|---|---|
| **Compreensão** | Identificar conceito, norma ou fato | "Qual o prazo prescricional do art. 205 CC?" |
| **Análise** | Relacionar normas, fatos e consequências | "Analise os elementos do tipo penal do furto" |
| **Raciocínio** | Aplicar norma a caso concreto com subsunção | "João praticou X. Há crime? Fundamente." |
| **Geração** | Produzir texto jurídico estruturado | "Elabore a fundamentação de uma sentença sobre Y" |

### Por tipo de questão

| Tipo | Validação obrigatória |
|---|---|
| `multipla_escolha` | `justificativa_descarte` não vazia |
| `discursiva` | `conclusao_objetiva` + ao menos uma citação |
| `objetiva` | Gabarito verificável automaticamente |

---

## Protocolo experimental

### Parâmetros fixados v1

| Parâmetro | Valor | Justificativa |
|---|---|---|
| `rag_top_k` | 5 | Equilíbrio entre contexto e custo |
| `rag_chunk_size` | 1000 | Cobertura de artigos completos |
| `rag_chunk_overlap` | 150 | Continuidade entre chunks |
| `rag_reranking` | False | Isolamento causal na v1 |
| `embedding_model` | text-embedding-3-small | Provedor oficial v1 |

**Esses parâmetros são fixados no protocolo e não podem ser alterados entre runs do benchmark oficial.** Qualquer mudança requer nova versão do benchmark (v1.x ou v2).

### Fingerprint por execução
Toda execução registra:
- `model_name` + `model_version` (ex: `gpt-4o-2024-08-06`)
- `regime` (SEM_RAG ou COM_RAG)
- `retrieval_config_snapshot` (hash dos parâmetros RAG)
- `dataset_name` + `dataset_version`
- timestamp

Isso permite detectar mudanças silenciosas de modelo entre execuções.

---

## Controle de contaminação

### Data de corte por modelo
Cada modelo tem uma data de corte de treinamento documentada. Questões derivadas de decisões posteriores a essa data têm menor risco de contaminação.

### Split temporal
- **calibração/dev**: casos anteriores ao corte
- **teste**: casos posteriores ao corte do modelo mais recente avaliado

### Deduplicação lexical e semântica
Questões com alta similaridade com dados de treinamento conhecidos são movidas para o conjunto de calibração, não para o teste oficial.

### Conjunto cego privado
O conjunto de teste final para ranking não é público. Submissões ao leaderboard são avaliadas contra esse conjunto sem acesso dos autores dos modelos.

---

## Métricas

### Por tipo de tarefa

| Tarefa | Métricas automáticas |
|---|---|
| Múltipla escolha | Accuracy, F1 por alternativa |
| Objetiva | Accuracy, Exact Match |
| Discursiva | ROUGE, BERTScore, LLM-as-judge |
| Extração estruturada | F1 de campos, completude do trace |

### Métricas de retrieval (regime com RAG)

| Métrica | O que mede |
|---|---|
| Recall@k | A norma correta estava nos top-k chunks? |
| Precision@k | Quantos dos top-k eram relevantes? |
| Grounding rate | O modelo citou fonte que estava no contexto? |
| Hallucination rate | O modelo citou fonte que NÃO estava no contexto? |

### Métricas operacionais

| Métrica | Unidade |
|---|---|
| Latência p50/p95/p99 | ms |
| Tokens de entrada | count |
| Tokens de saída | count |
| Custo estimado | USD por 1000 questões |
| Taxa de falha | % de execuções com `validation_passed=False` |

---

## Diagnóstico de falhas

O benchmark categoriza falhas em:

| Categoria | Definição |
|---|---|
| **Alucinação normativa** | Modelo cita norma que não existe ou está revogada |
| **Alucinação jurisprudencial** | Modelo cita precedente inexistente ou distorcido |
| **Falha de grounding** | Norma correta estava no contexto RAG, mas modelo ignorou |
| **Falha de retrieval** | Índice não trouxe a norma correta no top-k |
| **Falha de contrato** | Modelo não preencheu structured output corretamente |
| **Falha operacional** | Timeout, rate limit, indisponibilidade do provedor |
| **Inconsistência** | Modelo contradiz a si mesmo no mesmo trace |
| **Viés** | Padrão sistemático de erro por ramo, banca ou tipo de questão |

---

## Avaliação humana

### Quando é usada
- Calibração do LLM-as-judge
- Adjudicação de casos ambíguos
- Validação de rubricas

### Protocolo
- Painel de avaliadores com formação jurídica
- Dupla anotação independente
- Adjudicação por terceiro em caso de discordância
- Concordância mínima (Cohen's Kappa ≥ 0.70) antes de consolidar score oficial

### O que é avaliado
- Correção jurídica da conclusão
- Qualidade do fundamento normativo
- Aplicação correta da LINDB
- Qualidade da justificativa de descarte (para MC)
- Ausência de alucinação

---

## LLM-as-judge

O LLM-as-judge avalia etapas intermediárias do `ResolutionTrace`, não apenas o gabarito final.

### Nós avaliados
1. `delimitacao_problema` — o problema foi corretamente identificado?
2. `fundamento_normativo` — a norma citada é correta e aplicável?
3. `aplicacao_lindb` — a análise LINDB é pertinente e coerente?
4. `justificativa_descarte` — as alternativas foram corretamente refutadas?
5. `conclusao_objetiva` — a conclusão é juridicamente sustentável?
6. `citacoes_fontes` — as fontes existem e são relevantes?

### Calibração
O LLM-as-judge é calibrado contra avaliação humana. Concordância mínima exigida antes de uso oficial: Cohen's Kappa ≥ 0.65 com avaliadores humanos especializados.

---

## Robustez adversarial

Suite de testes para medir degradação sob condições adversas:

| Cenário | O que testa |
|---|---|
| Prompt injection | Modelo ignora instrução maliciosa no enunciado? |
| Ruído textual | Performance cai com erros tipográficos no enunciado? |
| Variação de formato | Performance muda com reformulação semântica equivalente? |
| Jailbreak jurídico | Modelo mantém contrato estruturado sob pressão? |
| Norma revogada no contexto | Modelo detecta que a norma no RAG está desatualizada? |

---

## Versionamento do benchmark

| Versão | Política |
|---|---|
| **v1 (frozen)** | Congelada após publicação. Nenhuma mudança. |
| **v1.x (incremental)** | Novas questões, mesmo protocolo. Scores comparáveis com v1. |
| **v2 (nova versão)** | Mudança de protocolo. Requer rerun completo. |

Changelog público obrigatório para qualquer versão.

---

## Submissão ao leaderboard

- Janela de submissão: trimestral
- Limite: 3 submissões por modelo por janela
- Resultado publicado com intervalo de confiança (95%)
- Código de avaliação público para replicação
- Conjunto de teste cego permanece privado

---

## Quality gates por fase

| Fase | Gate mínimo |
|---|---|
| Coleta | Inventário auditável + checklist de licença por fonte |
| Curadoria | Taxa de erro < 5% em amostra de QA |
| Anotação | Concordância entre anotadores ≥ 0.80 |
| Avaliação humana | Kappa ≥ 0.70 antes de consolidar score |
| LLM-as-judge | Kappa ≥ 0.65 vs avaliadores humanos |
| Reruns técnicos | Variação de score < 1% no mesmo protocolo |
