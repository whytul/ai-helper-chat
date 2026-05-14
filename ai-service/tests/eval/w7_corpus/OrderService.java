package com.example.order;

import com.example.user.UserService;

public class OrderService {

    private final OrderRepository orderRepository;
    private final UserService userService;

    public OrderService(OrderRepository orderRepository, UserService userService) {
        this.orderRepository = orderRepository;
        this.userService = userService;
    }

    public Order createOrder(OrderDto dto) {
        // cross-domain dependency — Order 가 UserService.findByEmail 호출
        userService.findByEmail(dto.getUserEmail());
        return orderRepository.save(dto.toEntity());
    }
}
