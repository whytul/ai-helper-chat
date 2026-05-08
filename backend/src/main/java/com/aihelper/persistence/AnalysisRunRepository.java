package com.aihelper.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

/** 분석 실행 메타 row CRUD. 표준 JpaRepository (id 검색 + save/delete). */
public interface AnalysisRunRepository extends JpaRepository<AnalysisRunEntity, Long> {}
