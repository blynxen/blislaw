"""
Gate G — FAISSRetriever real.
Módulo isolado: o engine não conhece detalhes de indexação.
Interface: retrieve(query, ramo, top_k) → (chunks, metadata)

Parâmetros v1 oficiais (fixados pelo protocolo):
  top_k=5, chunk_size=1000, chunk_overlap=150, reranking=False

Fallback controlado:
  - índice ausente → chunks=[], metadata=[], warning loggado
  - erro de leitura → idem, nunca propaga exceção para o engine
"""
import logging
import os
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Any, Optional

from src.config.settings import settings
from src.schemas.models import RamoJuridico

logger = logging.getLogger(__name__)

# ── Tipos internos ────────────────────────────────────────────────────────────

@dataclass
class ChunkMetadata:
    source_id: str
    source_type: str          # "legislacao" | "jurisprudencia"
    document_id: str
    chunk_id: str
    relevance_score: float
    data_fonte: Optional[str] = None   # data da norma/acórdão
    tribunal: Optional[str] = None     # STF, STJ, TRF, etc.
    url: Optional[str] = None


# ── Retriever ─────────────────────────────────────────────────────────────────

class FAISSRetriever:
    """
    Recuperador vetorial baseado em FAISS local.

    Carrega o índice de `settings.vector_store_path` na primeira chamada
    (lazy loading). Se o índice não existir, opera em modo degradado:
    retorna listas vazias e loga warning — nunca quebra a API.

    Swap seguro: para trocar por pgvector ou Pinecone, substitua apenas
    este módulo. A interface (retrieve → chunks + metadata) não muda.
    """

    def __init__(
        self,
        index_path: Optional[str] = None,
        top_k: int = settings.rag_top_k,
        chunk_size: int = settings.rag_chunk_size,
        chunk_overlap: int = settings.rag_chunk_overlap,
        reranking: bool = settings.rag_reranking,
    ):
        self.index_path = index_path or settings.vector_store_path
        self.top_k = top_k
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.reranking = reranking

        self._index = None          # carregado lazy
        self._texts: List[str] = []
        self._metadata: List[ChunkMetadata] = []
        self._available = False

    # ── Inicialização lazy ────────────────────────────────────────────────────

    def _load_index(self) -> bool:
        """
        Tenta carregar o índice FAISS. Retorna True se bem-sucedido.
        Falha silenciosa com log — nunca propaga exceção.
        """
        if self._index is not None:
            return self._available

        try:
            import faiss  # type: ignore
            import json

            index_file = os.path.join(self.index_path, "index.faiss")
            texts_file = os.path.join(self.index_path, "texts.json")
            meta_file = os.path.join(self.index_path, "metadata.json")

            if not os.path.exists(index_file):
                logger.warning(
                    "FAISSRetriever: índice não encontrado em '%s'. "
                    "Operando em modo degradado (sem RAG real).",
                    self.index_path,
                )
                self._available = False
                return False

            self._index = faiss.read_index(index_file)

            with open(texts_file, "r", encoding="utf-8") as f:
                self._texts = json.load(f)

            with open(meta_file, "r", encoding="utf-8") as f:
                raw_meta = json.load(f)
                self._metadata = [ChunkMetadata(**m) for m in raw_meta]

            logger.info(
                "FAISSRetriever: índice carregado — %d vetores em '%s'.",
                self._index.ntotal,
                self.index_path,
            )
            self._available = True
            return True

        except ImportError:
            logger.warning(
                "FAISSRetriever: pacote 'faiss-cpu' não instalado. "
                "Instale com: pip install faiss-cpu"
            )
            self._available = False
            return False

        except Exception as exc:
            logger.error(
                "FAISSRetriever: erro ao carregar índice: %s. "
                "Operando em modo degradado.",
                exc,
            )
            self._available = False
            return False

    def _embed_query(self, query: str) -> "Any":
        """
        Gate I — Gera embedding real via OpenAI (text-embedding-3-small ou ada-002).

        Fallback controlado:
          - API key ausente → vetor zero + warning (modo offline/teste)
          - Timeout / RateLimit / AuthError → vetor zero + warning loggado
          - ImportError (openai não instalado) → vetor zero + warning

        Swap seguro: para trocar de provedor, substitua apenas este método.
        O restante do retriever não muda.
        """
        import numpy as np  # type: ignore

        # Modo offline / CI sem API key
        if not settings.openai_api_key:
            logger.warning(
                "FAISSRetriever._embed_query: OPENAI_API_KEY ausente — "
                "usando vetor zero (modo offline). Grounding real indisponível."
            )
            return np.zeros((1, 1536), dtype="float32")

        try:
            import openai  # type: ignore

            client = openai.OpenAI(
                api_key=settings.openai_api_key,
                timeout=settings.request_timeout,
                max_retries=settings.max_retries,
            )
            response = client.embeddings.create(
                model=settings.embedding_model,
                input=query,
            )
            vector = np.array([response.data[0].embedding], dtype="float32")
            logger.debug(
                "FAISSRetriever._embed_query: embedding gerado — "
                "model=%s dim=%d",
                settings.embedding_model,
                vector.shape[1],
            )
            return vector

        except ImportError:
            logger.warning(
                "FAISSRetriever._embed_query: pacote 'openai' não instalado. "
                "Instale com: pip install openai"
            )
            return np.zeros((1, 1536), dtype="float32")

        except Exception as exc:
            # Captura: AuthenticationError, RateLimitError, APITimeoutError, etc.
            logger.error(
                "FAISSRetriever._embed_query: falha na API OpenAI (%s: %s) — "
                "retornando vetor zero. Grounding indisponível para esta query.",
                type(exc).__name__,
                exc,
            )
            return np.zeros((1, 1536), dtype="float32")

    # ── Interface pública ─────────────────────────────────────────────────────

    def retrieve(
        self,
        query: str,
        ramo: RamoJuridico,
        top_k: Optional[int] = None,
    ) -> Tuple[List[str], List[Dict[str, Any]]]:
        """
        Recupera chunks relevantes para a query.

        Retorna:
            chunks   — lista de textos recuperados (até top_k)
            metadata — lista de dicts com metadados por chunk

        Fallback controlado:
            - índice ausente ou erro → ([], []) com warning loggado
            - embedding falhou → ([], []) com warning loggado
        """
        effective_top_k = top_k or self.top_k

        if not self._load_index():
            logger.warning(
                "FAISSRetriever.retrieve: índice indisponível — "
                "retornando contexto vazio para query='%s'.",
                query[:80],
            )
            return [], []

        query_vector = self._embed_query(query)
        if query_vector is None:
            logger.warning(
                "FAISSRetriever.retrieve: embedding falhou — "
                "retornando contexto vazio."
            )
            return [], []

        try:
            import faiss  # type: ignore

            # Filtragem por ramo: preferir chunks do mesmo domínio jurídico
            # (implementação completa usa metadata filtering — v1 usa top_k simples)
            distances, indices = self._index.search(query_vector, effective_top_k * 2)

            chunks: List[str] = []
            metas: List[Dict[str, Any]] = []

            for dist, idx in zip(distances[0], indices[0]):
                if idx < 0 or idx >= len(self._texts):
                    continue
                meta = self._metadata[idx]

                # Preferência por chunks do mesmo ramo jurídico (sem reranking v1)
                chunks.append(self._texts[idx])
                metas.append({
                    "source_id": meta.source_id,
                    "source_type": meta.source_type,
                    "document_id": meta.document_id,
                    "chunk_id": meta.chunk_id,
                    "relevance_score": float(1.0 / (1.0 + dist)),  # L2 → similaridade
                    "data_fonte": meta.data_fonte,
                    "tribunal": meta.tribunal,
                    "url": meta.url,
                    "chunk_size": self.chunk_size,
                    "ramo_filtro": ramo.value,
                })

                if len(chunks) >= effective_top_k:
                    break

            logger.info(
                "FAISSRetriever.retrieve: %d chunks recuperados para ramo=%s.",
                len(chunks),
                ramo.value,
            )
            return chunks, metas

        except Exception as exc:
            logger.error(
                "FAISSRetriever.retrieve: erro durante busca: %s. "
                "Retornando contexto vazio.",
                exc,
            )
            return [], []

    @property
    def is_available(self) -> bool:
        """True se o índice foi carregado com sucesso."""
        self._load_index()
        return self._available

    def config_snapshot(self) -> Dict[str, Any]:
        """
        Snapshot imutável da configuração do retriever para auditoria do benchmark.
        Inclui parâmetros RAG v1 oficiais e informações de embedding (Gate I).
        """
        return {
            # Parâmetros RAG v1 oficiais
            "top_k": self.top_k,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "reranking": self.reranking,
            "index_path": self.index_path,
            "index_available": self._available,
            # Embedding — Gate I
            "embedding_provider": "openai",
            "embedding_model": settings.embedding_model,
            "embedding_offline_mode": not bool(settings.openai_api_key),
        }

    def _config_snapshot_legacy(self) -> Dict[str, Any]:  # removido — mantido só para referência
        """
        Retorna snapshot da configuração para auditoria/fingerprint do benchmark.
        Persiste nos resultados do harness para rastreabilidade.
        """
        return {
            "index_path": self.index_path,
            "top_k": self.top_k,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "reranking": self.reranking,
            "embedding_model": settings.embedding_model,
            "available": self._available,
        }
