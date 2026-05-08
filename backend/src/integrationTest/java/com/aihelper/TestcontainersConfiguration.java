package com.aihelper;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

/**
 * Spawns a postgres container and wires it to {@code spring.datasource.*} via {@link
 * ServiceConnection}. Used by integration tests that need a real DB ({@code @DataJpaTest} +
 * {@code @Import(TestcontainersConfiguration.class)} pattern). Network-isolated env 분기는 운영 시점에 추가
 * (현재 단계 README "테스트 레인" 섹션 참고).
 */
@TestConfiguration(proxyBeanMethods = false)
public class TestcontainersConfiguration {

  @Bean
  @ServiceConnection
  PostgreSQLContainer<?> postgresContainer() {
    return new PostgreSQLContainer<>(DockerImageName.parse("postgres:16-alpine"));
  }
}
