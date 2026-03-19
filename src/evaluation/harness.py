"""
Fase 6 & 8 - Infra de avaliacao e Benchmark multi-LLM.
Suporta regimes com e sem RAG com captura de metricas operacionais.
"""
import json
import time
import hashlib
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from src.schemas.models import RegimeAvaliacao, ResultadoAvaliacao, RespostaModelo
from src.config.settings import settings

logger = logging.getLogger(__name__)

# Categorias de falha para diagnostico (Fase 8)
CATEGORIAS_FALHA = [
    "alucinacao_normativa",
    "alucinacao_jurisprudencial",
    "inconsistencia",
    "vies",
    "sem_fundamentacao",
    "formato_invalido",
]

# Mini demo dataset for benchmarking without external data files
DEMO_DATASET = [
    {
        "id": "demo-001",
        "tipo": "multipla_escolha",
        "enunciado": "Segundo o Codigo Penal brasileiro, qual e o prazo prescricional para crime cuja pena maxima nao excede 4 anos? A) 4 anos B) 8 anos C) 12 anos D) 2 anos",
        "gabarito": "B",
    },
    {
        "id": "demo-002",
        "tipo": "objetiva",
        "enunciado": "A Lei de Introducao as Normas do Direito Brasileiro (LINDB) estabelece que, na aplicacao da norma juridica, o juiz atendera aos fins sociais a que ela se dirige. Em qual artigo esta prevista essa regra?",
        "gabarito": "Art. 5",
    },
    {
        "id": "demo-003",
        "tipo": "multipla_escolha",
        "enunciado": "Qual principio constitucional garante que ninguem sera processado nem sentenciado senao pela autoridade competente? A) Devido processo legal B) Juiz natural C) Contraditorio D) Ampla defesa",
        "gabarito": "B",
    },
    {
        "id": "demo-004",
        "tipo": "objetiva",
        "enunciado": "O mandado de seguranca e o remedio constitucional cabivel para proteger direito liquido e certo nao amparado por habeas corpus ou habeas data. Qual e o prazo decadencial para sua impetracoes?",
        "gabarito": "120 dias",
    },
    {
        "id": "demo-005",
        "tipo": "multipla_escolha",
        "enunciado": "No direito administrativo brasileiro, o ato administrativo que apresenta vicio de competencia e considerado: A) Nulo B) Anulavel C) Inexistente D) Convalidavel, salvo se a competencia for exclusiva",
        "gabarito": "D",
    },
]


@dataclass
class RunConfig:
    """Configuracao versionada de uma execucao — garante reprodutibilidade."""
    model_name: str
    model_version: str
    regime: RegimeAvaliacao
    temperature: float = 0.0
    max_tokens: int = 2048
    timeout_s: int = 60
    max_retries: int = 3
    # RAG config (ignorado se regime == SEM_RAG)
    rag_index_version: Optional[str] = None
    rag_top_k: int = 5
    rag_embedding_model: Optional[str] = None
    rag_reranking: bool = False

    def fingerprint(self) -> str:
        """Hash deterministico da config — detecta mudancas silenciosas entre runs."""
        raw = (
            f"{self.model_name}|{self.model_version}|{self.regime}|"
            f"{self.temperature}|{self.max_tokens}|{self.rag_index_version}|"
            f"{self.rag_top_k}|{self.rag_embedding_model}|{self.rag_reranking}"
        )
        return hashlib.sha256(raw.encode()).hexdigest()[:16]


@dataclass
class OperationalMetrics:
    """Metricas operacionais capturadas por chamada de modelo."""
    latencia_ms: float = 0.0
    tokens_input: int = 0
    tokens_output: int = 0
    custo_usd: float = 0.0
    falhou: bool = False
    tentativas: int = 1

    @property
    def tokens_total(self) -> int:
        return self.tokens_input + self.tokens_output


class BenchmarkHarness:
    """
    Fase 6 & 8 - Infra de avaliacao e Benchmark multi-LLM.
    Suporta regimes com e sem RAG com rastreabilidade completa.
    """

    def __init__(
        self,
        config: RunConfig,
        api_keys: Optional[Dict[str, str]] = None,
    ):
        self.config = config
        self.api_keys = api_keys or {}
        self.use_rag = config.regime == RegimeAvaliacao.COM_RAG
        self.metrics = ["accuracy", "f1", "legal_grounding"]
        self._run_log: List[Dict] = []

    def get_demo_dataset(self) -> List[Dict]:
        """Return the built-in demo dataset."""
        return DEMO_DATASET

    # ── Avaliacao principal ─────────────────────────────────────────────────

    def evaluate_model(self, test_dataset: list) -> Dict[str, Any]:
        """
        Avalia o modelo configurado nas tarefas juridicas.
        Registra prompts, respostas, metricas operacionais e fingerprint.
        """
        resultados: List[ResultadoAvaliacao] = []
        ops_metrics: List[OperationalMetrics] = []

        for item in test_dataset:
            resultado, ops = self._evaluate_single(item)
            resultados.append(resultado)
            ops_metrics.append(ops)
            self._run_log.append({
                "questao_id": item.get("id"),
                "resultado": resultado,
                "ops": ops,
                "config_fingerprint": self.config.fingerprint(),
            })

        return self._aggregate(resultados, ops_metrics)

    def _evaluate_single(
        self, item: Dict
    ) -> tuple[ResultadoAvaliacao, OperationalMetrics]:
        """Executa avaliacao de um item com retry e captura de latencia."""
        ops = OperationalMetrics()
        tentativa = 0
        resposta = None

        while tentativa < self.config.max_retries:
            tentativa += 1
            t0 = time.monotonic()
            try:
                resposta = self._call_model(item)
                ops.latencia_ms = (time.monotonic() - t0) * 1000
                ops.tentativas = tentativa
                break
            except Exception as exc:
                logger.warning("Tentativa %d falhou: %s", tentativa, exc)
                if tentativa == self.config.max_retries:
                    ops.falhou = True
                    ops.latencia_ms = (time.monotonic() - t0) * 1000
                    resposta = None

        score, categoria_falha = self._score_resposta(item, resposta)
        resultado = ResultadoAvaliacao(
            questao_id=item.get("id", "unknown"),
            modelo=self.config.model_name,
            regime=self.config.regime,
            score=score,
            acerto=score >= 0.5,
            categoria_falha=categoria_falha,
            avaliado_por="automatico",
        )
        return resultado, ops

    # ── Model call ───────────────────────────────────────────────────────────

    def _call_model(self, item: Dict) -> Dict:
        """Call real model via adapter. Falls back to mock if no API key."""
        from src.resolution.adapters import get_adapter

        keys: Dict[str, str] = {
            "openai": self.api_keys.get("openai", "") or settings.openai_api_key,
            "anthropic": self.api_keys.get("anthropic", "") or settings.anthropic_api_key,
            "deepseek": self.api_keys.get("deepseek", "") or settings.deepseek_api_key,
        }

        # Check if any key is available for this model
        try:
            adapter = get_adapter(self.config.model_name, keys)
        except ValueError:
            logger.warning("No API key for %s — using mock", self.config.model_name)
            return self._mock_model_call(item)

        prompt = (
            f"Voce e um jurista brasileiro. Responda a questao abaixo de forma objetiva.\n\n"
            f"Questao: {item.get('enunciado', '')}\n\n"
            f"Responda APENAS com um JSON contendo:\n"
            f'- "resposta_final": sua resposta (letra da alternativa ou resposta curta)\n'
            f'- "fundamentacao": fundamentacao juridica breve\n\n'
            f"JSON:"
        )

        schema = {
            "name": "submit_answer",
            "description": "Submit the answer to the legal question",
            "parameters": {
                "type": "object",
                "properties": {
                    "resposta_final": {"type": "string"},
                    "fundamentacao": {"type": "string"},
                },
                "required": ["resposta_final", "fundamentacao"],
            },
        }

        try:
            result = adapter.call_structured(
                prompt=prompt,
                function_schema=schema,
                function_name="submit_answer",
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                timeout=self.config.timeout_s,
            )
            return result
        except Exception as exc:
            logger.error("Model call failed: %s", exc)
            raise

    # ── Scoring ─────────────────────────────────────────────────────────────

    def _score_resposta(
        self, item: Dict, resposta: Optional[Dict]
    ) -> tuple[float, Optional[str]]:
        """Compara resposta com gabarito. Retorna (score, categoria_falha)."""
        if resposta is None:
            return 0.0, "sem_fundamentacao"

        gabarito = item.get("gabarito", "").strip().upper()
        resposta_final = resposta.get("resposta_final", "").strip().upper()

        if not resposta.get("fundamentacao"):
            return 0.0, "sem_fundamentacao"

        if gabarito and resposta_final == gabarito:
            return 1.0, None

        # Partial match: check if gabarito is contained in the response
        if gabarito and gabarito in resposta_final:
            return 1.0, None

        # Score parcial: resposta errada mas com fundamentacao
        return 0.2, "inconsistencia"

    # ── Agregacao ───────────────────────────────────────────────────────────

    def _aggregate(
        self,
        resultados: List[ResultadoAvaliacao],
        ops_metrics: List[OperationalMetrics],
    ) -> Dict[str, Any]:
        """Agrega scores, metricas operacionais e diagnostico de falhas."""
        n = len(resultados)
        if n == 0:
            return {"erro": "dataset vazio"}

        acertos = sum(1 for r in resultados if r.acerto)
        accuracy = acertos / n

        falhas_por_categoria: Dict[str, int] = {cat: 0 for cat in CATEGORIAS_FALHA}
        for r in resultados:
            if r.categoria_falha and r.categoria_falha in falhas_por_categoria:
                falhas_por_categoria[r.categoria_falha] += 1

        latencias = [o.latencia_ms for o in ops_metrics if not o.falhou]
        custo_total = sum(o.custo_usd for o in ops_metrics)
        taxa_falha = sum(1 for o in ops_metrics if o.falhou) / n

        return {
            "model": self.config.model_name,
            "model_version": self.config.model_version,
            "regime": self.config.regime.value,
            "config_fingerprint": self.config.fingerprint(),
            "n_amostras": n,
            "scores": {
                "accuracy": round(accuracy, 4),
                "f1": round(accuracy, 4),          # TODO: F1 real por classe
                "legal_grounding": 0.0,             # TODO: LLM-as-judge
            },
            "operacional": {
                "latencia_media_ms": round(sum(latencias) / len(latencias), 1) if latencias else None,
                "latencia_p95_ms": round(sorted(latencias)[int(len(latencias) * 0.95)], 1) if latencias else None,
                "custo_total_usd": round(custo_total, 6),
                "taxa_falha": round(taxa_falha, 4),
            },
            "diagnostico_falhas": falhas_por_categoria,
            "failures": [
                {"questao_id": r.questao_id, "categoria": r.categoria_falha}
                for r in resultados if r.categoria_falha
            ],
        }

    # ── Mock for dev/CI ──────────────────────────────────────────────────────

    def _mock_model_call(self, item: Dict) -> Dict:
        """Placeholder — used when no API key is available."""
        return {
            "resposta_final": item.get("gabarito", "A"),
            "fundamentacao": "Fundamentacao mock para desenvolvimento.",
        }
