package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.github.javaparser.ParseProblemException;
import org.junit.jupiter.api.Test;

class JavaParserServiceTest {

  private final JavaParserService service = new JavaParserService();

  @Test
  void parsesSimpleClassWithFieldAndMethod() {
    String src =
        """
        package com.example;

        import java.util.List;

        public class Foo {
            private final String name;

            public Foo(String name) { this.name = name; }

            public String greet() { return "hi " + name; }
        }
        """;

    var result = service.analyze(src);

    assertThat(result.packageName()).isEqualTo("com.example");
    assertThat(result.imports()).containsExactly("java.util.List");
    assertThat(result.types()).hasSize(1);

    var foo = result.types().get(0);
    assertThat(foo.name()).isEqualTo("Foo");
    assertThat(foo.fullyQualifiedName()).isEqualTo("com.example.Foo");
    assertThat(foo.kind()).isEqualTo("CLASS");
    assertThat(foo.modifiers()).containsExactly("public");

    assertThat(foo.fields()).hasSize(1);
    assertThat(foo.fields().get(0).name()).isEqualTo("name");
    assertThat(foo.fields().get(0).type()).isEqualTo("String");
    assertThat(foo.fields().get(0).modifiers()).contains("private", "final");

    // W4: constructor now emitted as MethodAnalysis(name="<init>", returnType=type name)
    assertThat(foo.methods()).hasSize(2);
    var ctor = foo.methods().get(0);
    assertThat(ctor.name()).isEqualTo("<init>");
    assertThat(ctor.returnType()).isEqualTo("Foo");
    assertThat(ctor.fqId()).isEqualTo("com.example.Foo.<init>");
    assertThat(ctor.parameters()).hasSize(1);
    assertThat(ctor.parameters().get(0).name()).isEqualTo("name");

    var greet = foo.methods().get(1);
    assertThat(greet.name()).isEqualTo("greet");
    assertThat(greet.returnType()).isEqualTo("String");
    assertThat(greet.fqId()).isEqualTo("com.example.Foo.greet");
  }

  @Test
  void parsesRecordWithComponentsAsFields() {
    String src =
        """
        package com.example;
        public record Point(int x, int y) {
            public int sum() { return x + y; }
        }
        """;

    var result = service.analyze(src);
    var point = result.types().get(0);

    assertThat(point.kind()).isEqualTo("RECORD");
    assertThat(point.fields()).hasSize(2);
    assertThat(point.fields())
        .extracting(AnalysisDtos.FieldAnalysis::name)
        .containsExactly("x", "y");
    assertThat(point.methods()).hasSize(1);
    assertThat(point.methods().get(0).name()).isEqualTo("sum");
  }

  @Test
  void parsesNestedTypes() {
    String src =
        """
        package com.example;
        public class Outer {
            public static class Inner {
                public int x;
            }
        }
        """;

    var result = service.analyze(src);
    var outer = result.types().get(0);

    assertThat(outer.nestedTypes()).hasSize(1);
    var inner = outer.nestedTypes().get(0);
    assertThat(inner.name()).isEqualTo("Inner");
    assertThat(inner.fullyQualifiedName()).isEqualTo("com.example.Outer.Inner");
    assertThat(inner.fields()).hasSize(1);
  }

  @Test
  void parsesEnumAndInterface() {
    String enumSrc =
        """
        package com.example;
        public enum Color { RED, GREEN, BLUE }
        """;
    assertThat(service.analyze(enumSrc).types().get(0).kind()).isEqualTo("ENUM");

    String ifaceSrc =
        """
        package com.example;
        public interface Greeter { String greet(); }
        """;
    var iface = service.analyze(ifaceSrc).types().get(0);
    assertThat(iface.kind()).isEqualTo("INTERFACE");
    assertThat(iface.methods()).hasSize(1);
  }

  @Test
  void capturesTypeAndMethodAnnotationsWithArguments() {
    String src =
        """
        package com.example;
        import org.springframework.web.bind.annotation.RestController;
        import org.springframework.web.bind.annotation.RequestMapping;
        import org.springframework.web.bind.annotation.GetMapping;

        @RestController
        @RequestMapping("/api")
        public class Ctrl {
            @GetMapping("/hi")
            public String hi() { return "hi"; }
        }
        """;

    var ctrl = service.analyze(src).types().get(0);
    assertThat(ctrl.annotations())
        .extracting(AnalysisDtos.AnnotationAnalysis::name)
        .containsExactly("RestController", "RequestMapping");
    var requestMapping =
        ctrl.annotations().stream()
            .filter(a -> a.name().equals("RequestMapping"))
            .findFirst()
            .get();
    assertThat(requestMapping.arguments()).containsEntry("value", "/api");

    var getMapping = ctrl.methods().get(0).annotations().get(0);
    assertThat(getMapping.name()).isEqualTo("GetMapping");
    assertThat(getMapping.arguments()).containsEntry("value", "/hi");
  }

  @Test
  void emptyPackageHandled() {
    var result = service.analyze("public class NoPkg {}");
    assertThat(result.packageName()).isEmpty();
    assertThat(result.types().get(0).fullyQualifiedName()).isEqualTo("NoPkg");
  }

  @Test
  void invalidSourceRaisesParseProblemException() {
    assertThatThrownBy(() -> service.analyze("package com.example; public class { }"))
        .isInstanceOf(ParseProblemException.class);
  }
}
