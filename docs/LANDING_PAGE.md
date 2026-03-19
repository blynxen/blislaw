# Plataforma de Inteligência Jurídica + Benchmark de LLMs no Direito Brasileiro

## Uma infraestrutura de confiança para IA jurídica no Brasil.

---

## O problema que todo time jurídico já enfrentou

Você testou uma IA jurídica. A resposta soou bem. Parecia fundamentada.  
Depois você descobriu que a norma citada estava revogada.  
Ou que o modelo inventou uma súmula que não existe.  
Ou que, na versão seguinte do modelo, o comportamento mudou sem aviso.

**Isso não é acidente. É ausência de infraestrutura.**

---

## O que nós resolvemos

| Problema | Nossa solução |
|---|---|
| Sem avaliação séria no Brasil | Benchmark nativo para o ordenamento brasileiro |
| Resposta plausível ≠ válida | Fundamentação obrigatória com citação de fonte |
| Sem rastreabilidade | Cadeia de custódia do contexto + fingerprint de execução |
| Dependência de fornecedor | Arquitetura model-agnostic com comparação contínua |
| Diagnóstico superficial | Falha categorizada: retrieval, raciocínio, contrato, operacional |

---

## O que entregamos

### Para quem quer avaliar modelos
Um **benchmark acadêmico** com:
- avaliação em dois regimes: sem RAG e com RAG
- domínios: penal, cível, administrativo
- métricas: accuracy, F1, latência, custo, taxa de falha
- diagnóstico por categoria de erro
- leaderboard reproduzível

### Para quem quer usar em produto
Uma **plataforma de resolução jurídica** com:
- classificação automática de questões
- resposta estruturada com protocolo LINDB
- contexto recuperado auditável
- fallback controlado (falha vira diagnóstico, não erro 500)
- comparação multi-modelo por tarefa

---

## Como funciona

```
Questão jurídica
       ↓
Classificação (tipo, ramo, fonte, nível)
       ↓
Recuperação de contexto (RAG — FAISS local, top-k=5)
       ↓
Construção de prompt estruturado (protocolo LINDB)
       ↓
LLM com structured output / function calling
       ↓
Validação do trace jurídico
       ↓
ResolutionResponse auditável
```

Cada passo é rastreável. Cada falha é diagnosticável.

---

## O que você recebe além da resposta

Toda resolução entrega:

- **trace estruturado**: delimitação do problema, fundamento normativo, aplicação da LINDB, justificativa de descarte, conclusão objetiva
- **fontes citadas**: com tipo (legislação, jurisprudência), trecho relevante e URL quando disponível
- **contexto recuperado**: os chunks exatos que o modelo viu
- **snapshot do retrieval**: top-k, chunk size, embedding model, reranking
- **métricas operacionais**: latência, custo estimado, taxa de falha
- **fingerprint de execução**: model name + version para detectar mudanças silenciosas

---

## Para quem é

### Edtechs e preparatórios jurídicos
- Classifique questões automaticamente por banca, ramo e nível
- Gere trilhas de estudo com fundamentação real
- Compare modelos antes de colocar em produção
- Reduza custo mantendo qualidade jurídica

### Legaltechs e escritórios
- Respostas com cadeia de custódia do contexto
- Controle de risco de alucinação por validação estrutural
- Observabilidade completa: o que o modelo viu, com qual config
- Fallback controlado sem erro opaco

### Pesquisa acadêmica
- Benchmark reproduzível para o Direito Brasileiro
- Controle de contaminação e splits temporais
- Base para paper, leaderboard e pacote acadêmico
- Metodologia defensável e auditável

### Times de inovação jurídica
- Teste modelos com critérios objetivos antes de adotar
- Meça degradação entre versões automaticamente
- Tenha governança real sobre o que a IA produz

---

## Por que agora

O mercado está cheio de experimentos frágeis.  
Poucos times têm:

✅ benchmark próprio para o direito brasileiro  
✅ RAG auditável com cadeia de custódia  
✅ structured output jurídico com validação  
✅ diagnóstico de falhas por categoria  
✅ comparabilidade real entre modelos  
✅ arquitetura model-agnostic com fallback  

Quem adota isso cedo ganha vantagem de pesquisa, operacional, de produto e regulatória.

---

## Comece agora

```bash
git clone <repositório>
pip install -r requirements.txt
export OPENAI_API_KEY="sua-chave"
uvicorn src.api.app:app --reload
```

Documentação completa em `docs/`.  
API interativa em `http://localhost:8000/docs`.

---

*Uma infraestrutura de confiança para IA jurídica no Brasil.*  
*Não apenas responde — fundamenta, rastreia, compara e diagnostica.*
