-- Minimal backend-shaped schema for the disposable WF-13 test 5 stack.
-- Mirrors pi-second-brain-backend docker/postgres/init shapes (documents /
-- segments / segment_embeddings / embedding_models) restricted to the
-- columns the live runner reads/writes. owner_id is the boundary predicate
-- used by the semantic query (WHERE d.owner_id = $owner).
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS embedding_models (
  model_id TEXT PRIMARY KEY,
  dimensions INTEGER NOT NULL CHECK (dimensions > 0),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'deprecated'))
);

CREATE TABLE IF NOT EXISTS documents (
  document_id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL,
  text TEXT NOT NULL,
  retention_state TEXT NOT NULL DEFAULT 'active'
    CHECK (retention_state IN ('active', 'tombstone', 'purged'))
);

CREATE TABLE IF NOT EXISTS segments (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
  segment_index INTEGER NOT NULL DEFAULT 0,
  text TEXT NOT NULL,
  UNIQUE (document_id, segment_index)
);

CREATE TABLE IF NOT EXISTS segment_embeddings (
  segment_id TEXT NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
  model_id TEXT NOT NULL REFERENCES embedding_models(model_id),
  dimensions INTEGER NOT NULL,
  embedding VECTOR NOT NULL,
  PRIMARY KEY (segment_id, model_id)
);
