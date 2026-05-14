package com.example.order;

import com.example.user.User;
import com.example.cart.Cart;
import com.example.payment.Payment;
import jakarta.persistence.*;
import java.util.List;

/**
 * Tier 2 — bidirectional owning side (user).
 * Tier 3 — multi-relation: belongs_to(User) + has_one(Cart) + has_many(Payment).
 */
@Entity
@Table(name = "orders")
public class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "total", nullable = false)
    private Long total;

    // Tier 2 — bidirectional owning side. ERD 에서 이쪽만 표시.
    @ManyToOne
    @JoinColumn(name = "user_id")
    private User user;

    // Tier 3-a — OneToOne owning side.
    @OneToOne
    @JoinColumn(name = "cart_id")
    private Cart cart;

    // Tier 3-b — OneToMany unidirectional. mappedBy 없음 → owning, ERD 에 표시.
    @OneToMany
    @JoinColumn(name = "order_id")
    private List<Payment> payments;
}
