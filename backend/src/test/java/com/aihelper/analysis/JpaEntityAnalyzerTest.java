package com.aihelper.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class JpaEntityAnalyzerTest {

  private final JavaParserService service = new JavaParserService();

  @Test
  void extractsEntityWithColumnsAndPk() {
    String src =
        """
        package com.foo;
        import jakarta.persistence.*;

        @Entity
        @Table(name = "users")
        public class User {
            @Id
            @GeneratedValue(strategy = GenerationType.IDENTITY)
            private Long id;

            @Column(name = "user_name", length = 100, nullable = false)
            private String name;

            @Column
            private String email;

            private String memo;        // unannotated -> column with field name

            @Transient
            private String tempCache;   // skipped
        }
        """;

    var entities = service.analyzeEntities(src);
    assertThat(entities).hasSize(1);
    var user = entities.get(0);

    assertThat(user.typeFqn()).isEqualTo("com.foo.User");
    assertThat(user.tableName()).isEqualTo("users");
    assertThat(user.columns())
        .extracting(AnalysisDtos.EntityColumn::fieldName)
        .containsExactly("id", "name", "email", "memo");

    var idCol = user.columns().get(0);
    assertThat(idCol.primaryKey()).isTrue();
    assertThat(idCol.generated()).isTrue();

    var nameCol = user.columns().get(1);
    assertThat(nameCol.columnName()).isEqualTo("user_name");
    assertThat(nameCol.length()).isEqualTo(100);
    assertThat(nameCol.nullable()).isFalse();

    assertThat(user.columns().get(2).columnName())
        .isEqualTo("email"); // @Column without name -> field name
    assertThat(user.columns().get(3).columnName()).isEqualTo("memo"); // unannotated -> field name
  }

  @Test
  void extractsRelations() {
    String src =
        """
        package com.foo;
        import jakarta.persistence.*;
        import java.util.List;

        @Entity
        public class Order {
            @Id private Long id;

            @ManyToOne
            @JoinColumn(name = "user_id")
            private User user;

            @OneToMany(mappedBy = "order")
            private List<OrderLine> lines;
        }
        """;

    var order = service.analyzeEntities(src).get(0);
    assertThat(order.tableName()).isEqualTo("Order"); // no @Table -> default to type name

    assertThat(order.relations()).hasSize(2);
    var manyToOne = order.relations().get(0);
    assertThat(manyToOne.fieldName()).isEqualTo("user");
    assertThat(manyToOne.kind()).isEqualTo("MANY_TO_ONE");
    assertThat(manyToOne.targetType()).isEqualTo("User");
    assertThat(manyToOne.joinColumn()).isEqualTo("user_id");

    var oneToMany = order.relations().get(1);
    assertThat(oneToMany.kind()).isEqualTo("ONE_TO_MANY");
    assertThat(oneToMany.mappedBy()).isEqualTo("order");
  }

  @Test
  void skipsNonEntityTypes() {
    String src = "package com.foo; public class NotAnEntity { private Long id; }";
    assertThat(service.analyzeEntities(src)).isEmpty();
  }
}
