package com.aihelper.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.aihelper.TestcontainersConfiguration;
import jakarta.persistence.EntityManager;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataIntegrityViolationException;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(TestcontainersConfiguration.class)
class CallEdgeRepositoryIT {

  @Autowired private AnalysisRunRepository runRepository;
  @Autowired private CallEdgeRepository edgeRepository;
  @Autowired private EntityManager em;

  private AnalysisRunEntity newRun() {
    return runRepository.save(
        new AnalysisRunEntity("call-graph", "dev", OffsetDateTime.now(ZoneOffset.UTC).withNano(0)));
  }

  @Test
  void findByCallerAndCalleeAndRunId() {
    var run = newRun();
    edgeRepository.save(
        new CallEdgeEntity(run.getId(), "com.foo.A.x", "com.foo.B.y", "method", true));
    edgeRepository.save(
        new CallEdgeEntity(run.getId(), "com.foo.A.x", "com.foo.C.z", "method", true));
    edgeRepository.save(
        new CallEdgeEntity(run.getId(), "com.foo.D.q", "com.foo.B.y", "constructor", false));

    assertThat(edgeRepository.findByCallerFqId("com.foo.A.x")).hasSize(2);
    assertThat(edgeRepository.findByCalleeFqId("com.foo.B.y")).hasSize(2);
    assertThat(edgeRepository.findByAnalysisRunId(run.getId())).hasSize(3);
  }

  @Test
  void foreignKeyToAnalysisRunRejectsOrphans() {
    Long ghostRunId = 999_999_999L;
    var orphan = new CallEdgeEntity(ghostRunId, "com.foo.A.x", "com.foo.B.y", "method", true);
    // saveAndFlush goes through Spring's exception translation → DataIntegrityViolationException.
    assertThatThrownBy(() -> edgeRepository.saveAndFlush(orphan))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void cascadeDeleteRemovesChildEdgesWhenRunDeleted() {
    var run = newRun();
    edgeRepository.save(
        new CallEdgeEntity(run.getId(), "com.foo.A.x", "com.foo.B.y", "method", true));
    edgeRepository.save(
        new CallEdgeEntity(run.getId(), "com.foo.A.x", "com.foo.C.z", "method", true));
    em.flush();

    runRepository.deleteById(run.getId());
    em.flush();
    em.clear();

    assertThat(edgeRepository.findByAnalysisRunId(run.getId())).isEmpty();
  }
}
