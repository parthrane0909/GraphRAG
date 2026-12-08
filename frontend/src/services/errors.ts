import axios from 'axios'

export function apiErrorMessage(e: unknown, fallback = 'Request failed'): string {
  if (axios.isAxiosError(e)) {
    if (!e.response) return 'Could not reach the backend. Check that it is running, then retry.'
    const data = e.response.data as
      | { error?: { code?: string; message?: string; detail?: unknown }; detail?: unknown; message?: string }
      | string
      | undefined
    if (typeof data === 'string' && data.trim()) return truncate(data)
    if (data && typeof data === 'object') {
      if (data.error?.message) return truncate(`${data.error.message}${data.error.code ? ` (${data.error.code})` : ''}`)
      if (typeof data.detail === 'string') return truncate(data.detail)
      if (Array.isArray(data.detail)) {
        const first = data.detail[0] as { msg?: string; loc?: unknown[] } | undefined
        if (first?.msg) return truncate(`Invalid request: ${first.msg}`)
      }
      if (data.message) return truncate(data.message)
    }
    if (e.response.status === 401) return 'The configured backend rejected authentication. GraphRAG itself requires no token; verify VITE_API_TARGET / proxy points to GraphRAG and that no other service is using the port.'
    if (e.response.status === 422) return 'Invalid request. Check your question and options, then retry.'
    if (e.response.status === 502) return 'A retrieval or LLM provider failed. Check Neo4j and Ollama, then retry.'
    if (e.response.status === 503) return 'A required service is unavailable. Check Neo4j and Ollama, then retry.'
    return `Request failed with HTTP ${e.response.status}. Retry, or inspect backend logs.`
  }
  if (e && typeof e === 'object' && 'message' in e) return truncate(String((e as { message: string }).message))
  return fallback
}

function truncate(s: string, n = 320): string { return s.length > n ? `${s.slice(0, n)}…` : s }
