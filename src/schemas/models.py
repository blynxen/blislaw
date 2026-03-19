class ResolutionResponse(BaseModel):
    """
    Envelope operacional da resolução — retornado pela API.
    Fonte única de verdade: nunca duplicar em api/schemas.py.
    Falha interna do engine → validation_passed=False (HTTP 200).
    422 reservado exclusivamente para payload inválido do cliente.

    Gate H: retrieved_metadata e retrieval_config_snapshot garantem
    cadeia de custódia auditável do contexto RAG injetado no modelo.
    """
    question_id: str
    model_name: str
    model_version: str
    regime: RegimeAvaliacao
    trace: Optional[ResolutionTrace] = None
    retrieved_context: List[str] = Field(
        default_factory=list,
        description="Chunks de texto recuperados pelo RAG (Gate G)."
    )
    retrieved_metadata: List[Dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "Gate H — metadados por chunk recuperado: source_id, source_type, "
            "document_id, chunk_id, relevance_score, data_fonte, tribunal, url. "
            "Vazio quando regime=sem_rag."
        )
    )
    retrieval_config_snapshot: Optional[Dict[str, Any]] = Field(
        None,
        description=(
            "Gate H — snapshot imutável da configuração do retriever: "
            "top_k, chunk_size, chunk_overlap, reranking, index_path, embedding_model. "
            "None quando regime=sem_rag."
        )
    )
    validation_passed: bool
    failure_reasons: List[str] = Field(default_factory=list)
    latencia_ms: Optional[float] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}
        use_enum_values = True
