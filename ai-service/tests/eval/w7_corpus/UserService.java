package com.example.user;

import com.example.notification.EmailService;

public class UserService {

    private final UserRepository userRepository;
    private final UserValidator userValidator;
    private final EmailService emailService;

    public UserService(UserRepository userRepository, UserValidator userValidator, EmailService emailService) {
        this.userRepository = userRepository;
        this.userValidator = userValidator;
        this.emailService = emailService;
    }

    public User createUser(UserDto dto) {
        userValidator.validate(dto);
        User user = userRepository.save(dto.toEntity());
        emailService.sendWelcome(user.getEmail());
        return user;
    }

    public User findByEmail(String email) {
        return userRepository.findByEmail(email);
    }
}
