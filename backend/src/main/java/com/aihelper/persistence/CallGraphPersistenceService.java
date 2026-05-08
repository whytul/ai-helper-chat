package com.aihelper.persistence;

import com.aihelper.analysis.AnalysisDtos.CallEdge;
import com.aihelper.analysis.AnalysisDtos.CallEdgeView;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Persists call-graph extraction results and serves caller/callee queries. Saved {@code
 * AnalysisRunEntity#kind} = {@code "call-graph"}; {@code created_by} carries the upstream user id
 * (D1 mini decision — single-tenant, no cross-user filtering at the query path yet).
 */
@Service
public class CallGraphPersistenceService {

  private static final String RUN_KIND = "call-graph";

  private final AnalysisRunRepository runRepo;
  private final CallEdgeRepository edgeRepo;

  public CallGraphPersistenceService(AnalysisRunRepository runRepo, CallEdgeRepository edgeRepo) {
    this.runRepo = runRepo;
    this.edgeRepo = edgeRepo;
  }

  /** 분석 run 1행 + edges N행을 한 트랜잭션으로 INSERT. 반환 값은 새 run.id. */
  @Transactional
  public Long save(String createdBy, List<CallEdge> edges) {
    AnalysisRunEntity run =
        runRepo.save(
            new AnalysisRunEntity(RUN_KIND, createdBy, OffsetDateTime.now(ZoneOffset.UTC)));
    List<CallEdgeEntity> entities =
        edges.stream()
            .map(
                e ->
                    new CallEdgeEntity(
                        run.getId(), e.callerFqId(), e.calleeFqId(), e.kind(), e.resolved()))
            .toList();
    edgeRepo.saveAll(entities);
    return run.getId();
  }

  /** 한 분석 run 의 모든 edge. */
  public List<CallEdgeView> findByRun(Long runId) {
    return edgeRepo.findByAnalysisRunId(runId).stream()
        .map(CallGraphPersistenceService::toView)
        .toList();
  }

  /** 이 callee fqId 를 호출하는 caller 들 (역방향 검색 — Phase 5 영향 분석에 핵심). */
  public List<CallEdgeView> findCallers(String calleeFqId) {
    return edgeRepo.findByCalleeFqId(calleeFqId).stream()
        .map(CallGraphPersistenceService::toView)
        .toList();
  }

  /** 이 caller fqId 가 호출하는 callee 들 (정방향 검색). */
  public List<CallEdgeView> findCallees(String callerFqId) {
    return edgeRepo.findByCallerFqId(callerFqId).stream()
        .map(CallGraphPersistenceService::toView)
        .toList();
  }

  private static CallEdgeView toView(CallEdgeEntity e) {
    return new CallEdgeView(
        e.getId(),
        e.getAnalysisRunId(),
        e.getCallerFqId(),
        e.getCalleeFqId(),
        e.getKind(),
        e.isResolved());
  }
}
