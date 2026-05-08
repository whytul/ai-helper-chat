package com.aihelper.persistence;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CallEdgeRepository extends JpaRepository<CallEdgeEntity, Long> {

  List<CallEdgeEntity> findByAnalysisRunId(Long analysisRunId);

  List<CallEdgeEntity> findByCallerFqId(String callerFqId);

  List<CallEdgeEntity> findByCalleeFqId(String calleeFqId);
}
