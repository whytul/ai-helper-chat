package com.aihelper.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.OffsetDateTime;

/**
 * Root metadata row for one analysis invocation. Each {@link CallEdgeEntity} (and future analysis
 * result entities) references this row via {@code analysis_run_id}. {@code createdBy} carries the
 * {@code X-User-Id} header (D1 mini decision — single-tenant, tenant_id 추후 추가 가능).
 */
@Entity
@Table(name = "analysis_runs")
public class AnalysisRunEntity {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  /** 분석 종류 식별자 — 현재 "call-graph". 추후 "mybatis"/"jpa-entity"/"controller" 등 추가. */
  @Column(nullable = false, length = 64)
  private String kind;

  /** X-User-Id 헤더 값 (없으면 dev fallback). row scoping 용 — D1 미니 결정. */
  @Column(name = "created_by", nullable = false, length = 128)
  private String createdBy;

  @Column(name = "created_at", nullable = false)
  private OffsetDateTime createdAt;

  protected AnalysisRunEntity() {}

  public AnalysisRunEntity(String kind, String createdBy, OffsetDateTime createdAt) {
    this.kind = kind;
    this.createdBy = createdBy;
    this.createdAt = createdAt;
  }

  public Long getId() {
    return id;
  }

  public String getKind() {
    return kind;
  }

  public String getCreatedBy() {
    return createdBy;
  }

  public OffsetDateTime getCreatedAt() {
    return createdAt;
  }
}
