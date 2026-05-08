-- Caller→callee edges produced by CallGraphExtractor.
-- Parent: analysis_runs (ON DELETE CASCADE — 부모 run 삭제 시 자식 edges 도 정리).
-- D3 결정: 외부 unresolved 호출도 같이 저장 (resolved=false), calleeFqId 에 hint 보존.
CREATE TABLE call_edges (
    id              BIGSERIAL    PRIMARY KEY,
    analysis_run_id BIGINT       NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
    caller_fq_id    VARCHAR(512) NOT NULL,
    callee_fq_id    VARCHAR(512) NOT NULL,
    kind            VARCHAR(16)  NOT NULL,  -- 'method' | 'constructor'
    resolved        BOOLEAN      NOT NULL
);

CREATE INDEX idx_call_edges_run    ON call_edges (analysis_run_id);
CREATE INDEX idx_call_edges_caller ON call_edges (caller_fq_id);
CREATE INDEX idx_call_edges_callee ON call_edges (callee_fq_id);
