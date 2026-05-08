package com.aihelper.persistence;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

/**
 * 호출 edge CRUD + 조회. 메서드 이름 규칙으로 Spring Data 가 쿼리 자동 생성 — caller_fq_id / callee_fq_id 인덱스 (V2
 * 마이그레이션) 가 받쳐줌.
 */
public interface CallEdgeRepository extends JpaRepository<CallEdgeEntity, Long> {

  List<CallEdgeEntity> findByAnalysisRunId(Long analysisRunId);

  List<CallEdgeEntity> findByCallerFqId(String callerFqId);

  List<CallEdgeEntity> findByCalleeFqId(String calleeFqId);
}
