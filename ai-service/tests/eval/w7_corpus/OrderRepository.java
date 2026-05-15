package com.example.order;

import java.util.List;

/** W12 chain depth ↑ 토대. {@link UserRepository} 와 같은 정신 — JpaRepository 안 extend, 명시적 메서드. */
public interface OrderRepository {
  Order save(Order order);

  Order findById(Long id);

  List<Order> findAll();

  void deleteById(Long id);
}
