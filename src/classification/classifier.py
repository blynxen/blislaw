"""
Fase 4 - Núcleo de classificação e roteamento inteligente.
Pipeline híbrido: regras → modelo supervisionado → LLM fallback.
"""
import re
import logging
from typing import Dict, Optional, Tuple
from src.schemas.models import TipoQuestao, RamoJuridico, FonteJuridica, NivelTarefa

logger = logging.getLogger(__name__)

# ── Dicionários de palavras-chave por ramo ───────────────────────────────────

KEYWORDS_RAMO: Dict[RamoJuridico, list] = {
    RamoJuridico.PENAL: [
        "crime", "delito", "pena", "reclusão", "detenção", "dolo", "culpa",
        "tipicidade", "antijuridicidade", "culpabilidade", "CP", "CPP",
        "inquérito", "denúncia", "réu", "absolvição", "condenação",
    ],
    RamoJuridico.CIVEL: [
        "contrato", "obrigação", "responsabilidade civil", "dano", "indenização",
        "posse", "propriedade", "usucapião", "CC", "CPC", "autor", "réu civil",
        "prescrição", "decadência", "negócio jurídico",
    ],
    RamoJuridico.ADMINISTRATIVO: [
        "administração pública", "ato administrativo", "licitação", "concurso",
        "servidor público", "improbidade", "poder de polícia", "autarquia",
        "Lei 8.112", "Lei 8.666", "Lei 14.133", "processo administrativo",
    ],
    RamoJuridico.CONSTITUCIONAL: [
        "constituição", "CF/88", "direito fundamental", "mandado de segurança",
        "habeas corpus", "ADI", "ADC", "ADPF", "STF", "controle de constitucionalidade",
    ],
    RamoJuridico.TRIBUTARIO: [
        "tributo", "imposto", "taxa", "contribuição", "CTN", "ICMS", "ISS",
        "IR", "fisco", "lançamento tributário", "isenção", "imunidade tributária",
    ],
}

KEYWORDS_FONTE: Dict[FonteJuridica, list] = {
    FonteJuridica.JURISPRUDENCIA: ["acórdão", "súmula", "STF", "STJ", "TRF", "TJ", "julgado", "ementa"],
    FonteJuridica.LEGISLACAO: ["art.", "artigo", "lei", "decreto", "código", "medida provisória"],
    FonteJuridica.DOUTRINA: ["doutrina", "segundo", "autor", "professor", "obra", "manual"],
    FonteJuridica.INTERPRETACAO_JURIDICA: ["interprete", "hermenêutica", "LINDB", "princípio", "analogia"],
}

KEYWORDS_NIVEL: Dict[NivelTarefa, list] = {
    NivelTarefa.COMPREENSAO: ["o que é", "define", "conceito", "significa", "qual o"],
    NivelTarefa.ANALISE: ["analise", "compare", "distinga", "diferencie", "identifique"],
    NivelTarefa.RACIOCINIO: ["aplique", "resolva", "caso concreto", "hipótese", "decida"],
    NivelTarefa.GERACAO: ["elabore", "redija", "formule", "construa", "crie"],
}

CONFIDENCE_THRESHOLD = 0.45  # abaixo disso → fallback LLM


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
    """Detecta tipo da questão por padrão estrutural."""
    if re.search(r"\b[A-E]\)", text) or "alternativa" in text.lower():
        return TipoQuestao.MULTIPLA_ESCOLHA, 0.90
    if any(w in text.lower() for w in ["discorra", "explique", "disserte", "redija"]):
        return TipoQuestao.DISCURSIVA, 0.85
    return TipoQuestao.OBJETIVA, 0.70


# ── Classificador principal ──────────────────────────────────────────────────

class QuestionClassifier:
    """
    Classifica questões jurídicas em tipo, ramo, fonte e nível.
    Usa regras como camada primária; sinaliza baixa confiança para fallback LLM.
    """

    def classify(self, text: str) -> Dict:
        tipo, conf_tipo = _detect_tipo(text)
        ramo, conf_ramo = _score_by_keywords(text, KEYWORDS_RAMO)
        fonte, conf_fonte = _score_by_keywords(text, KEYWORDS_FONTE)
        nivel, conf_nivel = _score_by_keywords(text, KEYWORDS_NIVEL)

        # Defaults seguros quando keywords não batem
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
                "Classificação abaixo do limiar (%.2f < %.2f). "
                "Marcar para revisão LLM: %.80s...",
                avg_confidence, CONFIDENCE_THRESHOLD, text,
            )

        return result

    def route(self, classification: Dict) -> str:
        """
        Retorna o nome da cadeia de resolução adequada ao perfil da questão.
        Usado pelo motor de resolução (Fase 5).
        """
        ramo = classification.get("ramo")
        tipo = classification.get("tipo")
        use_rag = classification.get("confidence_score", 1.0) > 0.5

        chain = f"chain_{ramo.value}_{tipo.value}"
        if use_rag:
            chain += "_rag"
        return chain
