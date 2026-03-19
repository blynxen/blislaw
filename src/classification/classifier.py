"""
Fase 4 - Nucleo de classificacao e roteamento inteligente.
Pipeline hibrido: regras -> modelo supervisionado -> LLM fallback.
"""
import re
import logging
from typing import Dict, Optional, Tuple
from src.schemas.models import TipoQuestao, RamoJuridico, FonteJuridica, NivelTarefa

logger = logging.getLogger(__name__)

# ── Dicionarios de palavras-chave por ramo ───────────────────────────────────

KEYWORDS_RAMO: Dict[RamoJuridico, list] = {
    RamoJuridico.PENAL: [
        "crime", "delito", "pena", "reclusao", "detencao", "dolo", "culpa",
        "tipicidade", "antijuridicidade", "culpabilidade", "CP", "CPP",
        "inquerito", "denuncia", "reu", "absolvicao", "condenacao",
    ],
    RamoJuridico.CIVEL: [
        "contrato", "obrigacao", "responsabilidade civil", "dano", "indenizacao",
        "posse", "propriedade", "usucapiao", "CC", "CPC", "autor", "reu civil",
        "prescricao", "decadencia", "negocio juridico",
    ],
    RamoJuridico.ADMINISTRATIVO: [
        "administracao publica", "ato administrativo", "licitacao", "concurso",
        "servidor publico", "improbidade", "poder de policia", "autarquia",
        "Lei 8.112", "Lei 8.666", "Lei 14.133", "processo administrativo",
    ],
    RamoJuridico.CONSTITUCIONAL: [
        "constituicao", "CF/88", "direito fundamental", "mandado de seguranca",
        "habeas corpus", "ADI", "ADC", "ADPF", "STF", "controle de constitucionalidade",
    ],
    RamoJuridico.TRIBUTARIO: [
        "tributo", "imposto", "taxa", "contribuicao", "CTN", "ICMS", "ISS",
        "IR", "fisco", "lancamento tributario", "isencao", "imunidade tributaria",
    ],
}

KEYWORDS_FONTE: Dict[FonteJuridica, list] = {
    FonteJuridica.JURISPRUDENCIA: ["acordao", "sumula", "STF", "STJ", "TRF", "TJ", "julgado", "ementa"],
    FonteJuridica.LEGISLACAO: ["art.", "artigo", "lei", "decreto", "codigo", "medida provisoria"],
    FonteJuridica.DOUTRINA: ["doutrina", "segundo", "autor", "professor", "obra", "manual"],
    FonteJuridica.INTERPRETACAO_JURIDICA: ["interprete", "hermeneutica", "LINDB", "principio", "analogia"],
}

KEYWORDS_NIVEL: Dict[NivelTarefa, list] = {
    NivelTarefa.COMPREENSAO: ["o que e", "define", "conceito", "significa", "qual o"],
    NivelTarefa.ANALISE: ["analise", "compare", "distinga", "diferencie", "identifique"],
    NivelTarefa.RACIOCINIO: ["aplique", "resolva", "caso concreto", "hipotese", "decida"],
    NivelTarefa.GERACAO: ["elabore", "redija", "formule", "construa", "crie"],
}

CONFIDENCE_THRESHOLD = 0.45  # abaixo disso -> fallback LLM


# ── Motor de regras ──────────────────────────────────────────────────────────

def _score_by_keywords(text: str, keyword_map: Dict) -> Tuple[any, float]:
    """Retorna (melhor_classe, score_normalizado) via contagem de keywords."""
    text_lower = text.lower()
    scores = {}
    for classe, keywords in keyword_map.items():
        hits = sum(1 for kw in keywords if kw.lower() in text_lower)
        scores[classe] = hits / max(len(keywords), 1)

    if not scores or max(scores.values()) == 0:
        return None, 0.0

    best = max(scores, key=scores.get)
    # normaliza: score relativo ao total de hits
    total = sum(scores.values())
    confidence = scores[best] / total if total > 0 else 0.0
    return best, round(confidence, 3)


def _detect_tipo(text: str) -> Tuple[TipoQuestao, float]:
    """Detecta tipo da questao por padrao estrutural."""
    if re.search(r"\b[A-E]\)", text) or "alternativa" in text.lower():
        return TipoQuestao.MULTIPLA_ESCOLHA, 0.90
    if any(w in text.lower() for w in ["discorra", "explique", "disserte", "redija"]):
        return TipoQuestao.DISCURSIVA, 0.85
    return TipoQuestao.OBJETIVA, 0.70


# ── Classificador principal ──────────────────────────────────────────────────

class QuestionClassifier:
    """
    Classifica questoes juridicas em tipo, ramo, fonte e nivel.
    Usa regras como camada primaria; sinaliza baixa confianca para fallback LLM.
    """

    def classify(self, text: str) -> Dict:
        tipo, conf_tipo = _detect_tipo(text)
        ramo, conf_ramo = _score_by_keywords(text, KEYWORDS_RAMO)
        fonte, conf_fonte = _score_by_keywords(text, KEYWORDS_FONTE)
        nivel, conf_nivel = _score_by_keywords(text, KEYWORDS_NIVEL)

        # Defaults seguros quando keywords nao batem
        ramo = ramo or RamoJuridico.OUTROS
        fonte = fonte or FonteJuridica.LEGISLACAO
        nivel = nivel or NivelTarefa.COMPREENSAO

        avg_confidence = round(
            (conf_tipo + conf_ramo + conf_fonte + conf_nivel) / 4, 3
        )
        needs_llm_fallback = avg_confidence < CONFIDENCE_THRESHOLD

        result = {
            "tipo": tipo,
            "ramo": ramo,
            "fonte_juridica": fonte,
            "nivel": nivel,
            "confidence_score": avg_confidence,
            "needs_llm_fallback": needs_llm_fallback,
            "breakdown": {
                "tipo": conf_tipo,
                "ramo": conf_ramo,
                "fonte": conf_fonte,
                "nivel": conf_nivel,
            },
        }

        if needs_llm_fallback:
            logger.warning(
                "Classificacao abaixo do limiar (%.2f < %.2f). "
                "Marcar para revisao LLM: %.80s...",
                avg_confidence, CONFIDENCE_THRESHOLD, text,
            )

        return result

    def route(self, classification: Dict) -> str:
        """
        Retorna o nome da cadeia de resolucao adequada ao perfil da questao.
        Usado pelo motor de resolucao (Fase 5).
        """
        ramo = classification.get("ramo")
        tipo = classification.get("tipo")
        use_rag = classification.get("confidence_score", 1.0) > 0.5

        chain = f"chain_{ramo.value}_{tipo.value}"
        if use_rag:
            chain += "_rag"
        return chain


# Backward-compatible alias
RuleBasedClassifier = QuestionClassifier
