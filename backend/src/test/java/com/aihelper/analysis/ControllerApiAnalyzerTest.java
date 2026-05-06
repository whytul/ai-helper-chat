package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ControllerApiAnalyzerTest {

  private final JavaParserService service = new JavaParserService();

  @Test
  void extractsRestControllerEndpoints() {
    String src =
        """
        package com.example;
        import org.springframework.web.bind.annotation.*;

        @RestController
        @RequestMapping("/users")
        public class UserController {
            @GetMapping("/{id}")
            public User get(@PathVariable Long id) { return null; }

            @PostMapping
            public User create(@RequestBody UserCreate req) { return null; }

            @DeleteMapping("/{id}")
            public void delete(@PathVariable("id") Long uid) { }

            @GetMapping
            public java.util.List<User> list(
                @RequestParam(required = false) String dept,
                @RequestParam(name = "page") int page) { return null; }
        }
        """;

    var controllers = service.analyzeControllers(src);
    assertThat(controllers).hasSize(1);
    var ctrl = controllers.get(0);
    assertThat(ctrl.typeFqn()).isEqualTo("com.example.UserController");
    assertThat(ctrl.endpoints()).hasSize(4);

    var get = ctrl.endpoints().get(0);
    assertThat(get.httpMethod()).isEqualTo("GET");
    assertThat(get.path()).isEqualTo("/users/{id}");
    assertThat(get.parameters())
        .extracting(AnalysisDtos.EndpointParameter::name, AnalysisDtos.EndpointParameter::in)
        .containsExactly(org.assertj.core.groups.Tuple.tuple("id", "PATH"));
    assertThat(get.responseType()).isEqualTo("User");
    assertThat(get.requestBody()).isNull();

    var create = ctrl.endpoints().get(1);
    assertThat(create.httpMethod()).isEqualTo("POST");
    assertThat(create.path()).isEqualTo("/users");
    assertThat(create.parameters()).isEmpty();
    assertThat(create.requestBody()).isNotNull();
    assertThat(create.requestBody().type()).isEqualTo("UserCreate");

    var del = ctrl.endpoints().get(2);
    assertThat(del.httpMethod()).isEqualTo("DELETE");
    assertThat(del.path()).isEqualTo("/users/{id}");
    assertThat(del.responseType()).isEqualTo("void");

    var list = ctrl.endpoints().get(3);
    assertThat(list.parameters())
        .extracting(
            AnalysisDtos.EndpointParameter::name,
            AnalysisDtos.EndpointParameter::in,
            AnalysisDtos.EndpointParameter::required)
        .containsExactly(
            org.assertj.core.groups.Tuple.tuple("dept", "QUERY", false),
            org.assertj.core.groups.Tuple.tuple("page", "QUERY", true));
  }

  @Test
  void skipsNonControllerTypes() {
    String src =
        """
        package com.example;
        public class PlainService {
            public String foo() { return "bar"; }
        }
        """;
    assertThat(service.analyzeControllers(src)).isEmpty();
  }

  @Test
  void honorsClassLevelMethodInRequestMapping() {
    String src =
        """
        package com.example;
        import org.springframework.web.bind.annotation.RequestMapping;
        import org.springframework.web.bind.annotation.RequestMethod;
        import org.springframework.web.bind.annotation.RestController;

        @RestController
        public class Foo {
            @RequestMapping(value = "/ping", method = RequestMethod.GET)
            public String ping() { return "ok"; }
        }
        """;

    var endpoints = service.analyzeControllers(src).get(0).endpoints();
    assertThat(endpoints).hasSize(1);
    assertThat(endpoints.get(0).httpMethod()).isEqualTo("GET");
    assertThat(endpoints.get(0).path()).isEqualTo("/ping");
  }
}
