package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import com.aihelper.TestcontainersConfiguration;
import com.aihelper.analysis.AnalysisDtos.CallEdgeView;
import com.aihelper.analysis.AnalysisDtos.CallGraphAnalysis;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(TestcontainersConfiguration.class)
class CallGraphEndpointIT {

  @Autowired private TestRestTemplate rest;

  private static final String SINGLE_SOURCE =
      """
      package com.foo;
      class A {
          void caller() { callee(); }
          void callee() {}
      }
      """;

  // multi-file resolve 검증용 — UserService.createUser → UserRepository.save (cross-file).
  private static final String USER_SERVICE =
      """
      package com.example.user;
      public class UserService {
          private final UserRepository repo;
          public UserService(UserRepository repo) { this.repo = repo; }
          public User createUser(User u) { return repo.save(u); }
      }
      """;

  private static final String USER_REPOSITORY =
      """
      package com.example.user;
      public interface UserRepository {
          User save(User user);
      }
      """;

  private static final String USER_ENTITY =
      """
      package com.example.user;
      public class User {}
      """;

  @Test
  void postPersistsAndGetsRoundTripCorrectly() {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.add("X-User-Id", "alice");

    var postBody = "{\"sources\":[" + jsonEscape(SINGLE_SOURCE) + "]}";
    ResponseEntity<CallGraphAnalysis> postResp =
        rest.exchange(
            "/api/analyze/call-graph",
            HttpMethod.POST,
            new HttpEntity<>(postBody, headers),
            CallGraphAnalysis.class);
    assertThat(postResp.getStatusCode().is2xxSuccessful()).isTrue();
    var body = postResp.getBody();
    assertThat(body).isNotNull();
    assertThat(body.runId()).isNotNull();
    assertThat(body.edges()).hasSize(1);
    assertThat(body.edges().get(0).callerFqId()).isEqualTo("com.foo.A.caller");
    assertThat(body.edges().get(0).calleeFqId()).isEqualTo("com.foo.A.callee");

    Long runId = body.runId();

    // GET /runs/{id}/edges
    var byRun =
        rest.exchange(
                "/api/analyze/runs/" + runId + "/edges",
                HttpMethod.GET,
                null,
                new ParameterizedTypeReference<java.util.List<CallEdgeView>>() {})
            .getBody();
    assertThat(byRun).hasSize(1);
    assertThat(byRun.get(0).analysisRunId()).isEqualTo(runId);
    assertThat(byRun.get(0).callerFqId()).isEqualTo("com.foo.A.caller");

    // GET /callers/{calleeFqId}
    var callers =
        rest.exchange(
                "/api/analyze/callers/com.foo.A.callee",
                HttpMethod.GET,
                null,
                new ParameterizedTypeReference<java.util.List<CallEdgeView>>() {})
            .getBody();
    assertThat(callers).hasSize(1);
    assertThat(callers.get(0).callerFqId()).isEqualTo("com.foo.A.caller");

    // GET /callees/{callerFqId}
    var callees =
        rest.exchange(
                "/api/analyze/callees/com.foo.A.caller",
                HttpMethod.GET,
                null,
                new ParameterizedTypeReference<java.util.List<CallEdgeView>>() {})
            .getBody();
    assertThat(callees).hasSize(1);
    assertThat(callees.get(0).calleeFqId()).isEqualTo("com.foo.A.callee");
  }

  /**
   * W4 부채 #13 (D3-c) closed 회귀 — UserService.createUser 안의 {@code repo.save(u)} 가 별 파일
   * UserRepository stub 으로 resolve 되어 fqId 가 정확히 박히는지 검증. 기존 single-file 시엔 unresolved (`?.save`)
   * 떨어졌음.
   */
  @Test
  void multiFileSourceSetResolvesCrossFileCall() {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);

    var postBody =
        "{\"sources\":["
            + jsonEscape(USER_SERVICE)
            + ","
            + jsonEscape(USER_REPOSITORY)
            + ","
            + jsonEscape(USER_ENTITY)
            + "]}";
    ResponseEntity<CallGraphAnalysis> postResp =
        rest.exchange(
            "/api/analyze/call-graph",
            HttpMethod.POST,
            new HttpEntity<>(postBody, headers),
            CallGraphAnalysis.class);
    assertThat(postResp.getStatusCode().is2xxSuccessful()).isTrue();
    var body = postResp.getBody();
    assertThat(body).isNotNull();

    var saveEdge =
        body.edges().stream()
            .filter(e -> e.callerFqId().equals("com.example.user.UserService.createUser"))
            .findFirst()
            .orElseThrow();
    assertThat(saveEdge.calleeFqId()).isEqualTo("com.example.user.UserRepository.save");
    assertThat(saveEdge.resolved()).isTrue();

    // 영속화된 edge 도 /callees 로 조회 가능 — chain traversal 의 토대.
    var callees =
        rest.exchange(
                "/api/analyze/callees/com.example.user.UserService.createUser",
                HttpMethod.GET,
                null,
                new ParameterizedTypeReference<java.util.List<CallEdgeView>>() {})
            .getBody();
    assertThat(callees).isNotNull();
    assertThat(callees)
        .anyMatch(
            v ->
                v.callerFqId().equals("com.example.user.UserService.createUser")
                    && v.calleeFqId().equals("com.example.user.UserRepository.save")
                    && v.resolved());
  }

  @Test
  void unknownRunReturnsEmptyList() {
    var resp =
        rest.exchange(
            "/api/analyze/runs/999999/edges",
            HttpMethod.GET,
            null,
            new ParameterizedTypeReference<java.util.List<CallEdgeView>>() {});
    assertThat(resp.getStatusCode().is2xxSuccessful()).isTrue();
    assertThat(resp.getBody()).isEmpty();
  }

  private static String jsonEscape(String s) {
    return "\""
        + s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n").replace("\r", "")
        + "\"";
  }
}
