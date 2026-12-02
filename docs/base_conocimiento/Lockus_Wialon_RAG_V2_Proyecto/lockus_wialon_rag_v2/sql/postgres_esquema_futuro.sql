-- Diseño de migración futura a Cloud SQL PostgreSQL (NO aplicado automáticamente).
-- Requiere verificar que Cloud SQL soporte las extensiones necesarias.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS kb_sources (
 id BIGSERIAL PRIMARY KEY,
 external_id TEXT NOT NULL UNIQUE,
 title TEXT NOT NULL,
 url TEXT NOT NULL,
 product TEXT NOT NULL DEFAULT 'Wialon Hosting',
 source_status TEXT NOT NULL CHECK (source_status IN ('reviewed','imported_unreviewed','retired')),
 fetched_at TIMESTAMPTZ,
 reviewed_at TIMESTAMPTZ,
 sha256 TEXT
);
CREATE TABLE IF NOT EXISTS kb_chunks (
 id BIGSERIAL PRIMARY KEY,
 source_id BIGINT NOT NULL REFERENCES kb_sources(id) ON DELETE CASCADE,
 chunk_index INT NOT NULL,
 body TEXT NOT NULL,
 embedding vector(1536), -- ajustar a dimensiones del modelo de embeddings seleccionado
 UNIQUE(source_id,chunk_index)
);
CREATE INDEX IF NOT EXISTS kb_chunks_embedding_hnsw ON kb_chunks
 USING hnsw(embedding vector_cosine_ops);
CREATE TABLE IF NOT EXISTS gps_models (
 id BIGSERIAL PRIMARY KEY,
 manufacturer TEXT NOT NULL,
 model TEXT NOT NULL,
 product TEXT NOT NULL,
 compatibility_status TEXT NOT NULL,
 evidence_url TEXT NOT NULL,
 verified_at TIMESTAMPTZ,
 UNIQUE(manufacturer,model,product)
);
-- En producción: tabla de tenants, usuarios, autorizaciones, auditoría y RLS.
-- Nunca compartir IDs de unidades o tokens entre tenants. Usar roles mínimos.
