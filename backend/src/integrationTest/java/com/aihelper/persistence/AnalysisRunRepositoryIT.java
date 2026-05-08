package com.aihelper.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.TestcontainersConfiguration;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(TestcontainersConfiguration.class)
class AnalysisRunRepositoryIT {

  @Autowired private AnalysisRunRepository repository;

  @Test
  void persistsAndReadsBack() {
    AnalysisRunEntity saved =
        repository.save(
            new AnalysisRunEntity(
                "call-graph", "alice", OffsetDateTime.now(ZoneOffset.UTC).withNano(0)));

    assertThat(saved.getId()).isNotNull();
    assertThat(repository.findById(saved.getId()))
        .get()
        .satisfies(
            r -> {
              assertThat(r.getKind()).isEqualTo("call-graph");
              assertThat(r.getCreatedBy()).isEqualTo("alice");
              assertThat(r.getCreatedAt()).isNotNull();
            });
  }
}
