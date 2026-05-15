package com.example.user;

/**
 * W12 method invocation resolve 위해 — UserService 의 {@code userRepository.save(dto.toEntity())} 호출에서
 * symbol-solver 가 overload 매칭 시 toEntity() 반환 type 필요. {@code User} 는 w9_corpus 의 entity (동일 package).
 */
public class UserDto {
  public User toEntity() {
    return null;
  }

  public String getEmail() {
    return null;
  }

  public String getName() {
    return null;
  }
}
