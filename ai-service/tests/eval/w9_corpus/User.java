package com.example.user;

import jakarta.persistence.*;
import java.util.List;

/**
 * Tier 1 — 기본 entity (PK + 컬럼) + Tier 2 inverse side(orders).
 */
@Entity
@Table(name = "users")
public class User {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", unique = true, nullable = false, length = 200)
    private String email;

    @Column(name = "name", nullable = false, length = 100)
    private String name;

    // Tier 2 — bidirectional inverse side (mappedBy). ERD 에서 표시 제외 대상.
    @OneToMany(mappedBy = "user")
    private List<Order> orders;

    // Getters/setters omitted.
}
