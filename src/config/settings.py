from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Plataforma de Inteligência Jurídica & Benchmark"
    environment: str = "development"
    database_url: str = "sqlite:///./legal_data.db"

    # RAG Settings
    embedding_model: str = "text-embedding-ada-002"
    vector_store_path: str = "./vectorstore"

    # RAG v1 — parâmetros oficiais fixados pelo protocolo (não alterar sem ADR)
    rag_top_k: int = 5
    rag_chunk_size: int = 1000
    rag_chunk_overlap: int = 150
    rag_reranking: bool = False

    # API / LLM
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    deepseek_api_key: str = ""
    default_model: str = "gpt-4o"
    request_timeout: int = 60
    max_retries: int = 3

    # Benchmark
    benchmark_blind_set_path: str = "./data/blind_test"
    cost_per_1k_tokens_input: float = 0.005
    cost_per_1k_tokens_output: float = 0.015

settings = Settings()
