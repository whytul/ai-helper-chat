-- Migration version convention: V<yyyyMMddHHmmss>__<descriptor>.sql
-- (2026-05-09 결정 — 운영 시점 안전장치는 추후 application.yml 에서 일괄 박힘)
--
-- Root metadata table for every analysis invocation. All later analysis result
-- tables (call graph, mybatis, jpa, sql) reference analysis_runs.id as parent.
-- created_by carries the X-User-Id header (D1 mini decision, 2026-05-07):
-- single-tenant for now, tenant_id can be added later via a column + backfill.
CREATE TABLE analysis_runs (
    id          BIGSERIAL PRIMARY KEY,
    kind        VARCHAR(64)  NOT NULL,
    created_by  VARCHAR(128) NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_analysis_runs_created_by ON analysis_runs (created_by);
CREATE INDEX idx_analysis_runs_kind_created_at ON analysis_runs (kind, created_at DESC);
