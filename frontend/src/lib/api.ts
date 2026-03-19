import type {
  ClassifyResponse,
  ResolutionResponse,
  BenchmarkRunResponse,
  RegimeAvaliacao,
  ModelLeaderboardEntry,
} from './types';

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

function getApiKeyHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  const openai = localStorage.getItem('veritas_openai_key');
  const anthropic = localStorage.getItem('veritas_anthropic_key');
  const deepseek = localStorage.getItem('veritas_deepseek_key');
  if (openai) headers['X-OpenAI-Key'] = openai;
  if (anthropic) headers['X-Anthropic-Key'] = anthropic;
  if (deepseek) headers['X-DeepSeek-Key'] = deepseek;
  return headers;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const apiKeyHeaders = getApiKeyHeaders();
  const existingHeaders = options?.headers as Record<string, string> | undefined;

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...apiKeyHeaders,
      ...existingHeaders,
    },
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `API error: ${res.status}`);
  }

  return res.json();
}

export async function classify(question_text: string): Promise<ClassifyResponse> {
  return request('/classify', {
    method: 'POST',
    body: JSON.stringify({ question_text }),
  });
}

export async function resolve(params: {
  question_id: string;
  question_text: string;
  model_name: string;
  model_version: string;
  use_rag: boolean;
  tipo_questao: string;
}): Promise<ResolutionResponse> {
  return request('/resolve', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export async function runBenchmark(params: {
  model_names: string[];
  model_version: string;
  regime: RegimeAvaliacao;
  sample_ids?: string[];
}): Promise<BenchmarkRunResponse> {
  return request('/benchmark/run', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export async function healthCheck(): Promise<{ status: string }> {
  return request('/health');
}

export async function getLeaderboard(): Promise<ModelLeaderboardEntry[]> {
  return request('/leaderboard');
}
