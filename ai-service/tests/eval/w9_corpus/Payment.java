package com.example.payment;

import jakarta.persistence.*;

/**
 * Tier 3-b target — Order 의 OneToMany 대상.
 */
@Entity
@Table(name = "payments")
public class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "amount", nullable = false)
    private Long amount;

    @Column(name = "method", nullable = false, length = 30)
    private String method;
}
