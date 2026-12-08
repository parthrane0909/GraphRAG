export interface HealthResponse { status: string; app: string; env?: string }

export interface StatusResponse {
  status: string; app: string; embedding_model: string; embedding_dimension: number
  embedding_model_loaded: boolean
  neo4j: { reachable: boolean; uri: string; database: string; status?: string }
  llm_provider: string; llm_model: string; chunking_strategy: string
  semantic_similarity_threshold: number
  overall_status?: 'connected' | 'degraded' | 'offline' | 'checking'
  api?: { reachable: boolean; status: string }
  embedding?: { reachable: boolean; status: string; loaded: boolean; model: string; dimension: number }
  llm?: { reachable: boolean; status: string; provider: string; model: string; detail?: string }
}

export interface GraphStats {
  stats: { articles: number; chunks: number; entities: number; has_chunk: number; mentions: number; semantic_similar: number }
  embeddings: { chunks: number; chunks_with_bad_or_missing_embedding: number; embedding_dimension: number }
  vector_index: Array<{ name: string; state: string; labelsOrTypes: string[]; properties: string[] }>
}

export type GraphExpansionStatus = 'DISABLED' | 'SUCCESS' | 'EMPTY' | 'FAILED'

export interface RetrievedChunk {
  chunk_id: string; article_id: string; text: string
  article_title?: string | null; article_pub_date?: string | null
  similarity_score: number; graph_relevance: number; graph_distance: number | null
  score: number; source: string; centrality?: number | null; final_score?: number | null
}

export interface RetrievalResponse {
  query: string; top_k: number; expand_graph: boolean; alpha: number; beta: number
  initial_vector_results: RetrievedChunk[]; graph_expanded_results: RetrievedChunk[]
  final_ranked_chunks: RetrievedChunk[]; source_article_ids: string[]; chunk_ids: string[]
  graph_expansion_status: GraphExpansionStatus; graph_expansion_error: string | null
  subqueries?: string[] | null
}

export interface AnswerCitation { article_id: string; chunk_id: string; quote?: string | null; score?: number | null }

export interface GenerationResponse {
  question: string; answer: string; citations: AnswerCitation[]
  source_article_ids: string[]; chunk_ids: string[]; evidence_count: number
  insufficient_evidence: boolean; model?: string | null; provider?: string | null
  graph_expansion_status?: GraphExpansionStatus | null; subqueries?: string[] | null
  retrieval?: RetrievalResponse | null
}

export interface ChunkSummary { chunk_id: string; article_id: string; strategy: string; text: string; token_len?: number | null }
export interface ChunkListResponse { total: number; items: ChunkSummary[] }

export interface EvalAggregate { n: number; 'Recall@5'?: number; 'Recall@10'?: number; MRR?: number; 'ROUGE-L'?: number; BERTScore?: number | null; aggregation?: string }

export interface GraphNode { id: string; label: string; type: 'Article' | 'Chunk' | 'Entity'; [k: string]: unknown }
export interface GraphEdge { id: string; source: string; target: string; label: string }
