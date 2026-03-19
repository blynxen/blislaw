"""Fase 3 — Pipeline de ingestão com padrão Strategy por tipo documental."""
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum

logger = logging.getLogger(__name__)


class LicenseStatus(str, Enum):
    CLEARED = "cleared"
    RESTRICTED = "restricted"
    UNKNOWN = "unknown"
    BLOCKED = "blocked"


class SourceType(str, Enum):
    JURISPRUDENCIA = "jurisprudencia"   # STF, STJ, TRFs, TJs
    LEGISLACAO = "legislacao"           # Planalto — estruturado, vigência/revogação


@dataclass
class SourceMetadata:
    source_id: str
    name: str
    url: str
    source_type: SourceType             # NOVO: tipo documental obrigatório
    license_status: LicenseStatus
    terms_url: str
    allows_redistribution: bool
    allows_retention: bool
    last_checked: datetime = field(default_factory=datetime.utcnow)
    notes: Optional[str] = None


@dataclass
class DocumentRecord:
    doc_id: str
    source_id: str
    source_type: SourceType             # propagado do coletor
    tribunal: Optional[str]
    data_publicacao: Optional[datetime]
    classe_processual: Optional[str]
    assunto: str
    relator: Optional[str]
    texto: str
    url_original: str
    area_juridica: str
    collected_at: datetime = field(default_factory=datetime.utcnow)


# Allowlist explícita — Gate C: somente fontes públicas homologadas
SOURCES_INVENTORY: dict[str, SourceMetadata] = {
    "stf": SourceMetadata(
        source_id="stf", name="STF — Supremo Tribunal Federal",
        url="https://portal.stf.jus.br",
        source_type=SourceType.JURISPRUDENCIA,
        license_status=LicenseStatus.CLEARED,
        terms_url="https://portal.stf.jus.br/textos/verTexto.asp?servico=sobrePortalTermosUso",
        allows_redistribution=True, allows_retention=True,
    ),
    "stj": SourceMetadata(
        source_id="stj", name="STJ — Superior Tribunal de Justiça",
        url="https://www.stj.jus.br",
        source_type=SourceType.JURISPRUDENCIA,
        license_status=LicenseStatus.CLEARED,
        terms_url="https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/termos-de-uso.aspx",
        allows_redistribution=True, allows_retention=True,
    ),
    "planalto": SourceMetadata(
        source_id="planalto", name="Planalto — Legislação Federal Consolidada",
        url="https://www.planalto.gov.br",
        source_type=SourceType.LEGISLACAO,
        license_status=LicenseStatus.CLEARED,
        terms_url="https://www.planalto.gov.br",
        allows_redistribution=True, allows_retention=True,
    ),
}


# ── Strategy: coletor abstrato ────────────────────────────────────────────────

class BaseCollector(ABC):
    """Interface comum — cada tipo documental tem sua estratégia de extração."""

    def __init__(self, meta: SourceMetadata):
        self.meta = meta

    @abstractmethod
    def collect(self) -> list[DocumentRecord]:
        ...

    def _check_license(self) -> bool:
        if self.meta.license_status == LicenseStatus.BLOCKED:
            logger.error(f"Fonte bloqueada: {self.meta.source_id}")
            return False
        if self.meta.license_status == LicenseStatus.UNKNOWN:
            logger.warning(f"Licença não verificada: {self.meta.source_id}")
        return True


class JurisprudenciaCollector(BaseCollector):
    """Coleta acórdãos, ementas e decisões monocráticas de tribunais."""

    def collect(self) -> list[DocumentRecord]:
        if not self._check_license():
            return []
        logger.info(f"[JURISPRUDÊNCIA] Coletando: {self.meta.source_id}")
        # TODO: scraper/API por tribunal (STF, STJ, TRF1-6, TJs)
        return []


class LegislacaoCollector(BaseCollector):
    """Coleta legislação consolidada — controle de vigência e revogação (LINDB)."""

    def collect(self) -> list[DocumentRecord]:
        if not self._check_license():
            return []
        logger.info(f"[LEGISLAÇÃO] Coletando: {self.meta.source_id}")
        # TODO: integrar API Planalto com controle de vigência
        return []


# ── Factory: instancia coletor correto por SourceType ────────────────────────

def build_collector(meta: SourceMetadata) -> BaseCollector:
    if meta.source_type == SourceType.JURISPRUDENCIA:
        return JurisprudenciaCollector(meta)
    if meta.source_type == SourceType.LEGISLACAO:
        return LegislacaoCollector(meta)
    raise ValueError(f"SourceType não suportado: {meta.source_type}")


# ── Pipeline principal ────────────────────────────────────────────────────────

class DataIngestionPipeline:

    def __init__(self, allowed_sources: Optional[list[str]] = None):
        # Allowlist: se não informado, usa todas as fontes homologadas
        self.sources = {
            k: v for k, v in SOURCES_INVENTORY.items()
            if allowed_sources is None or k in allowed_sources
        }

    def run_pipeline(self) -> dict:
        report: dict = {
            "sources": {},
            "total_docs": 0,
            "blocked_sources": [],
            "by_type": {t.value: 0 for t in SourceType},
        }
        for source_id, meta in self.sources.items():
            if meta.license_status == LicenseStatus.BLOCKED:
                report["blocked_sources"].append(source_id)
                continue
            collector = build_collector(meta)
            docs = collector.collect()
            report["sources"][source_id] = {
                "source_type": meta.source_type.value,
                "docs_collected": len(docs),
                "license_status": meta.license_status.value,
                "allows_redistribution": meta.allows_redistribution,
            }
            report["total_docs"] += len(docs)
            report["by_type"][meta.source_type.value] += len(docs)
        logger.info(f"Pipeline concluído: {report}")
        return report
