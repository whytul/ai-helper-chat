package com.example.cart;

import jakarta.persistence.*;

/**
 * Tier 3-a target — Order 의 OneToOne 대상.
 */
@Entity
@Table(name = "carts")
public class Cart {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "session_key", nullable = false, length = 64)
    private String sessionKey;
}
