package com.aihelper.chat;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.aiservice.AiServiceDtos;
import com.aihelper.aiservice.AiServiceProperties;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final AiServiceClient aiServiceClient;
    private final AiServiceProperties props;

    public ChatController(AiServiceClient aiServiceClient, AiServiceProperties props) {
        this.aiServiceClient = aiServiceClient;
        this.props = props;
    }

    @PostMapping
    public ChatResponse chat(@RequestBody ChatRequest request) {
        var aiReq = new AiServiceDtos.ChatRequest(
                List.of(new AiServiceDtos.Message("user", request.message())),
                props.defaultModel(),
                0.3
        );
        try {
            var aiRes = aiServiceClient.chat(aiReq);
            return new ChatResponse(aiRes.content());
        } catch (AiServiceClient.AiServiceException e) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, e.getMessage(), e);
        }
    }

    public record ChatRequest(String message) {}

    public record ChatResponse(String content) {}
}
