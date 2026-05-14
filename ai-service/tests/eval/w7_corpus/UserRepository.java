package com.example.user;

import java.util.List;

/**
 * W12 chain depth ↑ 정형 truth 토대 — JpaRepository 안 extend (외부 dependency 회피, ReflectionTypeSolver 영역 밖).
 * 명시적 메서드 박아 declaringType = com.example.user.UserRepository 로 resolved leaf.
 */
public interface UserRepository {
  User save(User user);

  User findById(Long id);

  User findByEmail(String email);

  List<User> findAll();

  void deleteById(Long id);
}
