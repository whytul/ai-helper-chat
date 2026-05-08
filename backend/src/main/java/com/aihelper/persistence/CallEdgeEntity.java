package com.aihelper.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/**
 * One caller→callee edge from a single {@link AnalysisRunEntity}. {@code resolved=false} entries
 * carry a best-effort textual hint in {@code calleeFqId} (e.g. {@code "?.External.<init>"}) — see
 * {@code com.aihelper.analysis.CallGraphExtractor}.
 */
@Entity
@Table(name = "call_edges")
public class CallEdgeEntity {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  @Column(name = "analysis_run_id", nullable = false)
  private Long analysisRunId;

  @Column(name = "caller_fq_id", nullable = false, length = 512)
  private String callerFqId;

  @Column(name = "callee_fq_id", nullable = false, length = 512)
  private String calleeFqId;

  @Column(nullable = false, length = 16)
  private String kind;

  @Column(nullable = false)
  private boolean resolved;

  protected CallEdgeEntity() {}

  public CallEdgeEntity(
      Long analysisRunId, String callerFqId, String calleeFqId, String kind, boolean resolved) {
    this.analysisRunId = analysisRunId;
    this.callerFqId = callerFqId;
    this.calleeFqId = calleeFqId;
    this.kind = kind;
    this.resolved = resolved;
  }

  public Long getId() {
    return id;
  }

  public Long getAnalysisRunId() {
    return analysisRunId;
  }

  public String getCallerFqId() {
    return callerFqId;
  }

  public String getCalleeFqId() {
    return calleeFqId;
  }

  public String getKind() {
    return kind;
  }

  public boolean isResolved() {
    return resolved;
  }
}
