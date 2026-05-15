package com.example.product;

import jakarta.persistence.*;
import java.util.List;

/**
 * Tier 4 — 자기참조 (parent). ERD 에서 self-loop 표시 + is_self_reference=True.
 */
@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 100)
    private String name;

    // 자기참조 — owning side.
    @ManyToOne
    @JoinColumn(name = "parent_id")
    private Category parent;

    // 자기참조 inverse side — mappedBy 로 dedup 대상.
    @OneToMany(mappedBy = "parent")
    private List<Category> children;
}
