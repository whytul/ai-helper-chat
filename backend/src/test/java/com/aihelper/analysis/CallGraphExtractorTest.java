package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.aihelper.analysis.AnalysisDtos.CallEdge;
import com.github.javaparser.ParseProblemException;
import java.util.List;
import org.junit.jupiter.api.Test;

class CallGraphExtractorTest {

  private final CallGraphExtractor extractor = new CallGraphExtractor();

  @Test
  void resolvesSameFileMethodCalls() {
    String src =
        """
        package com.foo;
        class A {
            void caller() { callee(); }
            void callee() {}
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    CallEdge e = edges.get(0);
    assertThat(e.callerFqId()).isEqualTo("com.foo.A.caller");
    assertThat(e.calleeFqId()).isEqualTo("com.foo.A.callee");
    assertThat(e.resolved()).isTrue();
    assertThat(e.kind()).isEqualTo("method");
  }

  @Test
  void resolvesJdkMethodCallsAgainstReflectionTypeSolver() {
    String src =
        """
        package com.foo;
        class A {
            int len(String s) { return s.length(); }
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    CallEdge e = edges.get(0);
    assertThat(e.callerFqId()).isEqualTo("com.foo.A.len");
    assertThat(e.calleeFqId()).isEqualTo("java.lang.String.length");
    assertThat(e.resolved()).isTrue();
  }

  @Test
  void unresolvedExternalSymbolsFallBackToTextualHint() {
    // ExternalDep is unknown — no classpath provided in single-file mode.
    String src =
        """
        package com.foo;
        import com.bar.ExternalDep;
        class A {
            void caller(ExternalDep dep) { dep.someMethod(); }
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    CallEdge e = edges.get(0);
    assertThat(e.callerFqId()).isEqualTo("com.foo.A.caller");
    assertThat(e.calleeFqId()).isEqualTo("?.someMethod");
    assertThat(e.resolved()).isFalse();
  }

  @Test
  void staticCallsResolveAgainstJdk() {
    String src =
        """
        package com.foo;
        class A {
            int max(int x, int y) { return Math.max(x, y); }
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    assertThat(edges.get(0).calleeFqId()).isEqualTo("java.lang.Math.max");
    assertThat(edges.get(0).resolved()).isTrue();
  }

  @Test
  void recursionRecordsSelfEdge() {
    String src =
        """
        package com.foo;
        class A {
            int fact(int n) { return n <= 1 ? 1 : n * fact(n - 1); }
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    assertThat(edges.get(0).callerFqId()).isEqualTo("com.foo.A.fact");
    assertThat(edges.get(0).calleeFqId()).isEqualTo("com.foo.A.fact");
  }

  @Test
  void emptyMethodProducesNoEdges() {
    String src =
        """
        package com.foo;
        class A { void noop() {} }
        """;
    assertThat(extractor.extract(src).edges()).isEmpty();
  }

  @Test
  void nestedTypesProduceQualifiedCallerFqId() {
    String src =
        """
        package com.foo;
        class Outer {
            class Inner {
                void m() { other(); }
                void other() {}
            }
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    assertThat(edges.get(0).callerFqId()).isEqualTo("com.foo.Outer.Inner.m");
    assertThat(edges.get(0).calleeFqId()).isEqualTo("com.foo.Outer.Inner.other");
  }

  @Test
  void methodChainEmitsOneEdgePerCall() {
    // .trim() and .length() on String — both resolvable via ReflectionTypeSolver.
    String src =
        """
        package com.foo;
        class A {
            int chain(String s) { return s.trim().length(); }
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(2);
    assertThat(edges)
        .extracting(CallEdge::calleeFqId)
        .containsExactlyInAnyOrder("java.lang.String.trim", "java.lang.String.length");
    assertThat(edges).allMatch(CallEdge::resolved);
  }

  @Test
  void parseFailureThrowsParseProblemException() {
    assertThatThrownBy(() -> extractor.extract("class { not java"))
        .isInstanceOf(ParseProblemException.class);
  }

  // ── constructors (W4 #12) ──────────────────────────────────────────────────

  @Test
  void resolvesObjectCreationOnSameFileType() {
    String src =
        """
        package com.foo;
        class A {
            B make() { return new B(); }
        }
        class B {}
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    CallEdge e = edges.get(0);
    assertThat(e.callerFqId()).isEqualTo("com.foo.A.make");
    assertThat(e.calleeFqId()).isEqualTo("com.foo.B.<init>");
    assertThat(e.kind()).isEqualTo("constructor");
    assertThat(e.resolved()).isTrue();
  }

  @Test
  void unresolvedObjectCreationKeepsTypeNameHint() {
    String src =
        """
        package com.foo;
        import com.bar.External;
        class A {
            External make() { return new External(); }
        }
        """;
    var edges = extractor.extract(src).edges();
    assertThat(edges).hasSize(1);
    CallEdge e = edges.get(0);
    assertThat(e.calleeFqId()).isEqualTo("?.External.<init>");
    assertThat(e.kind()).isEqualTo("constructor");
    assertThat(e.resolved()).isFalse();
  }

  @Test
  void constructorIsItselfACallerOfMethodsAndOtherConstructors() {
    String src =
        """
        package com.foo;
        class A {
            A() {
                helper();
                new B();
            }
            void helper() {}
        }
        class B {}
        """;
    var edges = extractor.extract(src).edges();
    // From A.<init>: helper() (method) + new B() (constructor)
    assertThat(edges).hasSize(2);
    assertThat(edges).allMatch(e -> e.callerFqId().equals("com.foo.A.<init>"));
    assertThat(edges).extracting(CallEdge::kind).containsExactlyInAnyOrder("method", "constructor");
    assertThat(edges)
        .extracting(CallEdge::calleeFqId)
        .containsExactlyInAnyOrder("com.foo.A.helper", "com.foo.B.<init>");
  }

  @Test
  void thisAndSuperCallsRecordedAsConstructorEdges() {
    String src =
        """
        package com.foo;
        class A {
            A() { this(0); }
            A(int x) {}
        }
        """;
    var edges = extractor.extract(src).edges();
    // A() calls this(0) → constructor edge to A.<init>. A(int) has no calls.
    assertThat(edges).hasSize(1);
    CallEdge e = edges.get(0);
    assertThat(e.kind()).isEqualTo("constructor");
    assertThat(e.calleeFqId()).isEqualTo("com.foo.A.<init>");
    assertThat(e.resolved()).isTrue();
  }

  // ── multi-file resolve (W4 부채 #13, D3-c) ─────────────────────────────────

  @Test
  void resolvesCrossFileMethodCallViaSourceSet() {
    // UserService.createUser → UserRepository.save 를 cross-file 로 resolve.
    // JavaParserTypeSolver 가 tempdir 의 com/example/user/UserRepository.java 를 lookup.
    String userService =
        """
        package com.example.user;
        public class UserService {
            private final UserRepository repo;
            public UserService(UserRepository repo) { this.repo = repo; }
            public User createUser(User u) { return repo.save(u); }
        }
        """;
    String userRepository =
        """
        package com.example.user;
        public interface UserRepository {
            User save(User user);
        }
        """;
    String userEntity =
        """
        package com.example.user;
        public class User {}
        """;
    var edges = extractor.extract(List.of(userService, userRepository, userEntity)).edges();
    // UserService.createUser 의 repo.save(u) 호출 1개 — resolved cross-file.
    assertThat(edges).hasSize(1);
    CallEdge e = edges.get(0);
    assertThat(e.callerFqId()).isEqualTo("com.example.user.UserService.createUser");
    assertThat(e.calleeFqId()).isEqualTo("com.example.user.UserRepository.save");
    assertThat(e.resolved()).isTrue();
    assertThat(e.kind()).isEqualTo("method");
  }

  @Test
  void resolvesCrossPackageReferenceViaSourceSet() {
    // OrderService → UserService.findByEmail (cross-package, cross-file).
    String orderService =
        """
        package com.example.order;
        import com.example.user.UserService;
        public class OrderService {
            private final UserService userService;
            public OrderService(UserService userService) { this.userService = userService; }
            public void place(String email) { userService.findByEmail(email); }
        }
        """;
    String userService =
        """
        package com.example.user;
        public class UserService {
            public Object findByEmail(String email) { return null; }
        }
        """;
    var edges = extractor.extract(List.of(orderService, userService)).edges();
    var orderEdge =
        edges.stream()
            .filter(x -> x.callerFqId().equals("com.example.order.OrderService.place"))
            .findFirst()
            .orElseThrow();
    assertThat(orderEdge.calleeFqId()).isEqualTo("com.example.user.UserService.findByEmail");
    assertThat(orderEdge.resolved()).isTrue();
  }

  @Test
  void multiFileAggregatesEdgesFromAllSources() {
    // 각 source 의 caller method 의 edge 가 모두 합집합으로 반환.
    String a =
        """
        package com.foo;
        public class A {
            void m() { helper(); }
            void helper() {}
        }
        """;
    String b =
        """
        package com.foo;
        public class B {
            void m() { helper(); }
            void helper() {}
        }
        """;
    var edges = extractor.extract(List.of(a, b)).edges();
    assertThat(edges).hasSize(2);
    assertThat(edges)
        .extracting(CallEdge::callerFqId)
        .containsExactlyInAnyOrder("com.foo.A.m", "com.foo.B.m");
  }

  @Test
  void emptySourcesListReturnsNoEdges() {
    assertThat(extractor.extract(List.of()).edges()).isEmpty();
  }

  @Test
  void duplicateTypeAcrossSourcesIsRejected() {
    String a1 =
        """
        package com.foo;
        public class Dup {}
        """;
    String a2 =
        """
        package com.foo;
        public class Dup {}
        """;
    assertThatThrownBy(() -> extractor.extract(List.of(a1, a2)))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessageContaining("Duplicate type");
  }
}
