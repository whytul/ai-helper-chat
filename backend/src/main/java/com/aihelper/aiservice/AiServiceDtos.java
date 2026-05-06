package com.aihelper.aiservice;

import java.util.List;

public final class AiServiceDtos {
    private AiServiceDtos() {}

    public record Message(String role, String content) {}

    public record ChatRequest(List<Message> messages, String model, Double temperature) {}

    public record ChatResponse(String content, String model) {}
}
