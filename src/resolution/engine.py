"""
Fase 5 - Motor de resolucao juridica com base na LINDB.
Gate F.1 (saneamento) + Gate J (cliente OpenAI real) — reescrita integral.
"""
import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from src.config.settings import settings
from src.resolution.adapters import get_adapter
from src.retrieval.faiss_retriever import FAISSRetriever
from src.schemas.models import (
    CitacaoFonte,
    RamoJuridico,
    RegimeAvaliacao,
    ResolutionResponse,
    ResolutionTrace,
    TipoFonteCitada,
    TipoQuestao,
)

logger = logging.getLogger(__name__)

RESOLUTION_FUNCTION_SCHEMA: Dict[str, Any] = {
    "name": "submit_resolution_trace",
    "description": (
        "Submete o raciocinio juridico estruturado conforme protocolo LINDB. "
        "Todos os campos obrigatorios devem ser preenchidos antes de concluir."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "delimitacao_problema": {"type": "string"},
            "fundamento_normativo": {"type": "string"},
            "lindb_applicable": {"type": "boolean"},
            "lindb_justification": {"type": "string"},
            "aplicacao_lindb": {"type": "string"},
            "justificativa_descarte": {"type": "string"},
            "conclusao_objetiva": {"type": "string"},
            "citacoes_fontes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "tipo": {"type": "string", "enum": ["LEGISLACAO", "JURISPRUDENCIA", "DOUTRINA"]},
                        "descricao": {"type": "string"},
                        "trecho_relevante": {"type": "string"},
                        "url": {"type": "string"},
                    },
                    "required": ["tipo", "descricao"],
                },
            },
            "confidence_score": {"type": "number"},
            "warnings": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "delimitacao_problema",
            "fundamento_normativo",
            "lindb_applicable",
            "conclusao_objetiva",
            "citacoes_fontes",
            "confidence_score",
        ],
    },
}

def _validate_trace(
    trace: ResolutionTrace,
    tipo_questao: TipoQuestao,
) -> Tuple[bool, List[str]]:
    failures: List[str] = []
    if not trace.citacoes_fontes:
        failures.append("Ao menos uma citacao_fonte obrigatoria (fundamento material).")
    if tipo_questao == TipoQuestao.MULTIPLA_ESCOLHA and not trace.justificativa_descarte:
        failures.append("justificativa_descarte obrigatoria para multipla escolha.")
    if trace.confidence_score < 0.1:
        failures.append(f"confidence_score={trace.confidence_score:.2f} abaixo do limiar minimo (0.10).")
    if trace.lindb_applicable and not trace.aplicacao_lindb:
        failures.append("aplicacao_lindb obrigatoria quando lindb_applicable=True.")
    if not trace.lindb_applicable and not trace.lindb_justification:
        failures.append("lindb_justification obrigatoria quando lindb_applicable=False.")
    return len(failures) == 0, failures

class ResolutionEngine:
    def __init__(
        self,
        default_model: str = "gpt-4o",
        model_version: str = "gpt-4o-2024-08-06",
        api_keys: Optional[Dict[str, str]] = None,
    ):
        self.default_model = default_model
        self.model_version = model_version
        self.api_keys = api_keys or {}
        self._retriever = FAISSRetriever()

    def _retrieve_context(
        self, question_text: str, ramo: RamoJuridico
    ) -> Tuple[List[str], List[dict]]:
        chunks, metadata = self._retriever.retrieve(
            query=question_text,
            ramo=ramo,
            top_k=settings.rag_top_k,
        )
        meta_dicts = [m.__dict__ if hasattr(m, "__dict__") else dict(m) for m in metadata]
        return chunks, meta_dicts

    def _build_prompt(
        self,
        question_text: str,
        ramo: RamoJuridico,
        chunks: List[str],
        regime: RegimeAvaliacao,
        tipo_questao: TipoQuestao,
    ) -> str:
        contexto_rag = ""
        if regime == RegimeAvaliacao.COM_RAG and chunks:
            trechos = "\n".join(
                f"  [{i+1}] {c}" for i, c in enumerate(chunks[: settings.rag_top_k])
            )
            contexto_rag = (
                f"\n## Contexto Recuperado (RAG — top_k={settings.rag_top_k})\n"
                f"{trechos}\n\nAncore sua fundamentacao nos trechos acima. Cite a fonte exata.\n"
            )

        descarte_instrucao = (
            "\n- justificativa_descarte: OBRIGATORIO. Refute cada alternativa incorreta."
            if tipo_questao == TipoQuestao.MULTIPLA_ESCOLHA
            else "\n- justificativa_descarte: recomendado para clareza argumentativa."
        )

        return (
            f"Voce e um jurista especialista no ordenamento juridico brasileiro.\n"
            f"Responda a questao abaixo via function calling, preenchendo TODOS os campos obrigatorios.\n\n"
            f"## Questao ({ramo.value} | {tipo_questao.value} | {regime.value})\n"
            f"{question_text}\n"
            f"{contexto_rag}\n"
            f"## Protocolo LINDB Obrigatorio\n"
            f"1. delimitacao_problema: tese juridica central.\n"
            f"2. fundamento_normativo: norma ou precedente principal.\n"
            f"3. lindb_applicable: avalie arts. 4/5/20/21 LINDB.\n"
            f"   - True -> preencha aplicacao_lindb.\n"
            f"   - False -> preencha lindb_justification.\n"
            f"4. {descarte_instrucao}\n"
            f"5. conclusao_objetiva: resposta final objetiva.\n"
            f"6. citacoes_fontes: ao menos UMA fonte obrigatoria.\n"
            f"7. confidence_score: 0.0-1.0.\n"
        )

    def _call_llm_structured(self, prompt: str) -> Dict[str, Any]:
        # Build api_keys from instance keys + env var fallback
        keys: Dict[str, str] = {
            "openai": self.api_keys.get("openai", "") or settings.openai_api_key,
            "anthropic": self.api_keys.get("anthropic", "") or settings.anthropic_api_key,
            "deepseek": self.api_keys.get("deepseek", "") or settings.deepseek_api_key,
        }

        _STUB = {
            "delimitacao_problema": "Stub CI: no API key or SDK.",
            "fundamento_normativo": "LINDB art. 4 (stub).",
            "lindb_applicable": True,
            "aplicacao_lindb": "CI stub analysis.",
            "justificativa_descarte": "Stub CI.",
            "conclusao_objetiva": "CI stub response.",
            "citacoes_fontes": [{"tipo": "LEGISLACAO", "descricao": "Art. 4 LINDB (stub CI)"}],
            "confidence_score": 0.5,
            "warnings": ["stub active — no API key configured"],
        }

        try:
            adapter = get_adapter(self.default_model, keys)
        except (ValueError, ImportError) as exc:
            logger.warning("No adapter available (%s) — returning CI stub.", exc)
            return _STUB

        try:
            return adapter.call_structured(
                prompt=prompt,
                function_schema=RESOLUTION_FUNCTION_SCHEMA,
                function_name="submit_resolution_trace",
                timeout=settings.request_timeout,
            )
        except ImportError:
            logger.warning("SDK not installed — returning CI stub.")
            return _STUB
        except Exception as exc:
            logger.error("LLM provider error: %s", exc)
            raise ValueError(f"Provider unavailable: {exc}") from exc

    def _parse_llm_response(self, raw: Dict[str, Any]) -> ResolutionTrace:
        warnings_list: List[str] = list(raw.get("warnings", []))
        citacoes: List[CitacaoFonte] = []
        for c in raw.get("citacoes_fontes", []):
            tipo_str = c.get("tipo", "LEGISLACAO").upper()
            try:
                tipo_fonte = TipoFonteCitada[tipo_str]
            except KeyError:
                tipo_fonte = TipoFonteCitada.LEGISLACAO
                warnings_list.append(f"Tipo de fonte invalido '{tipo_str}' — fallback para LEGISLACAO.")
            citacoes.append(
                CitacaoFonte(
                    tipo=tipo_fonte,
                    descricao=c.get("descricao", ""),
                    trecho_relevante=c.get("trecho_relevante"),
                    url=c.get("url"),
                )
            )
        return ResolutionTrace(
            delimitacao_problema=raw["delimitacao_problema"],
            fundamento_normativo=raw["fundamento_normativo"],
            lindb_applicable=raw.get("lindb_applicable", False),
            lindb_justification=raw.get("lindb_justification"),
            aplicacao_lindb=raw.get("aplicacao_lindb"),
            justificativa_descarte=raw.get("justificativa_descarte"),
            conclusao_objetiva=raw["conclusao_objetiva"],
            citacoes_fontes=citacoes,
            confidence_score=raw.get("confidence_score", 0.0),
            warnings=warnings_list,
        )

    def resolve(
        self,
        question_id: str,
        question_text: str,
        ramo: RamoJuridico = RamoJuridico.OUTROS,
        tipo_questao: TipoQuestao = TipoQuestao.OBJETIVA,
        regime: RegimeAvaliacao = RegimeAvaliacao.SEM_RAG,
        use_rag: bool = False,
    ) -> ResolutionResponse:
        start = time.time()
        chunks: List[str] = []
        retrieved_metadata: List[dict] = []
        retrieval_config_snapshot: Optional[dict] = None

        try:
            if regime == RegimeAvaliacao.COM_RAG:
                chunks, retrieved_metadata = self._retrieve_context(question_text, ramo)
                retrieval_config_snapshot = self._retriever.config_snapshot()

            prompt = self._build_prompt(question_text, ramo, chunks, regime, tipo_questao)
            raw = self._call_llm_structured(prompt)
            trace = self._parse_llm_response(raw)
            validation_passed, failure_reasons = _validate_trace(trace, tipo_questao)

        except Exception as exc:
            logger.error("ResolutionEngine.resolve error: %s", exc)
            latencia_ms = (time.time() - start) * 1000
            return ResolutionResponse(
                question_id=question_id,
                model_name=self.default_model,
                model_version=self.model_version,
                regime=regime,
                trace=None,
                retrieved_context=chunks,
                retrieved_metadata=retrieved_metadata,
                retrieval_config_snapshot=retrieval_config_snapshot,
                validation_passed=False,
                failure_reasons=[f"Erro interno do motor: {type(exc).__name__}: {exc}"],
                latencia_ms=latencia_ms,
            )

        latencia_ms = (time.time() - start) * 1000
        return ResolutionResponse(
            question_id=question_id,
            model_name=self.default_model,
            model_version=self.model_version,
            regime=regime,
            trace=trace,
            retrieved_context=chunks,
            retrieved_metadata=retrieved_metadata,
            retrieval_config_snapshot=retrieval_config_snapshot,
            validation_passed=validation_passed,
            failure_reasons=failure_reasons,
            latencia_ms=latencia_ms,
        )
