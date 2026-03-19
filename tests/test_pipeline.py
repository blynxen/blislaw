"""Gate C + Gate D — testes de integridade semântica do pipeline."""
import pytest
from src.data.pipeline import (
    DataIngestionPipeline, SOURCES_INVENTORY,
    SourceType, LicenseStatus,
    build_collector, JurisprudenciaCollector, LegislacaoCollector,
    SourceMetadata,
)


def test_sources_inventory_has_source_type():
    """Toda fonte do inventário deve declarar source_type explicitamente."""
    for sid, meta in SOURCES_INVENTORY.items():
        assert meta.source_type in SourceType, f"{sid} sem source_type válido"


def test_planalto_is_legislacao():
    """Planalto deve ser classificado como LEGISLACAO, não JURISPRUDENCIA."""
    assert SOURCES_INVENTORY["planalto"].source_type == SourceType.LEGISLACAO


def test_stf_stj_are_jurisprudencia():
    """STF e STJ devem ser classificados como JURISPRUDENCIA."""
    assert SOURCES_INVENTORY["stf"].source_type == SourceType.JURISPRUDENCIA
    assert SOURCES_INVENTORY["stj"].source_type == SourceType.JURISPRUDENCIA


def test_build_collector_routes_correctly():
    """Factory deve retornar coletor correto por tipo de fonte."""
    assert isinstance(build_collector(SOURCES_INVENTORY["stf"]), JurisprudenciaCollector)
    assert isinstance(build_collector(SOURCES_INVENTORY["stj"]), JurisprudenciaCollector)
    assert isinstance(build_collector(SOURCES_INVENTORY["planalto"]), LegislacaoCollector)


def test_pipeline_report_separates_by_type():
    """run_pipeline() deve segregar contagem por source_type no relatório."""
    pipeline = DataIngestionPipeline()
    report = pipeline.run_pipeline()
    assert "by_type" in report
    assert SourceType.JURISPRUDENCIA.value in report["by_type"]
    assert SourceType.LEGISLACAO.value in report["by_type"]


def test_pipeline_allowlist_filters_sources():
    """Pipeline com allowlist deve ignorar fontes não listadas."""
    pipeline = DataIngestionPipeline(allowed_sources=["stf"])
    assert "stj" not in pipeline.sources
    assert "planalto" not in pipeline.sources
    assert "stf" in pipeline.sources


def test_blocked_source_excluded_from_collection():
    """Fonte BLOCKED não deve gerar coleta — deve aparecer em blocked_sources."""
    from dataclasses import replace
    blocked_meta = replace(
        SOURCES_INVENTORY["stf"],
        source_id="fake_blocked",
        license_status=LicenseStatus.BLOCKED,
    )
    pipeline = DataIngestionPipeline()
    pipeline.sources["fake_blocked"] = blocked_meta
    report = pipeline.run_pipeline()
    assert "fake_blocked" in report["blocked_sources"]
    assert "fake_blocked" not in report["sources"]


def test_unknown_source_type_raises():
    """Factory deve lançar ValueError para SourceType não suportado."""
    with pytest.raises((ValueError, AttributeError)):
        build_collector(SourceMetadata(  # type: ignore
            source_id="x", name="X", url="http://x.com",
            source_type="tipo_invalido",  # type: ignore
            license_status=LicenseStatus.CLEARED,
            terms_url="http://x.com", allows_redistribution=True, allows_retention=True,
        ))
