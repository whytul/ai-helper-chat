package com.aihelper.contracts;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.analysis.HttpSqlInferenceFallback.InferRequest;
import com.aihelper.analysis.HttpSqlInferenceFallback.InferResponse;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

/**
 * 공유 골든 픽스처 ↔ ai-service(pydantic) 계약 테스트.
 *
 * <p>repo 루트 {@code contracts/sql_inference/} 의 JSON 을 Jackson 으로 record 라운드트립 시켜 스키마 drift 를 감지한다.
 * 동일 파일을 Python 측 {@code test_sql_inference_contract.py} 가 pydantic 으로 검증 → 양방향 차단.
 *
 * <p>{@link DeserializationFeature#FAIL_ON_UNKNOWN_PROPERTIES} 활성화로 골든에 있는데 record 에 없는 필드를 잡고,
 * re-serialize 후 트리 비교로 record 에 있는데 골든에 없는 필드를 잡는다.
 */
class SqlInferenceContractTest {

  // gradle test 실행 cwd = backend/. 한 단계 위에 contracts/.
  private static final Path CONTRACTS_DIR = Path.of("..", "contracts", "sql_inference");

  private final ObjectMapper strict =
      new ObjectMapper().enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

  @Test
  void requestGoldenRoundTripsThroughInferRequestRecord() throws Exception {
    JsonNode golden = readGolden("request.golden.json");

    InferRequest decoded = strict.treeToValue(golden, InferRequest.class);
    JsonNode reEncoded = strict.valueToTree(decoded);

    assertThat(reEncoded).isEqualTo(golden);
  }

  @Test
  void responseGoldenRoundTripsThroughInferResponseRecord() throws Exception {
    JsonNode golden = readGolden("response.golden.json");

    InferResponse decoded = strict.treeToValue(golden, InferResponse.class);
    JsonNode reEncoded = strict.valueToTree(decoded);

    assertThat(reEncoded).isEqualTo(golden);
  }

  private JsonNode readGolden(String name) throws Exception {
    Path path = CONTRACTS_DIR.resolve(name);
    assertThat(path).as("missing golden fixture: %s", path).exists();
    return strict.readTree(Files.readString(path));
  }
}
