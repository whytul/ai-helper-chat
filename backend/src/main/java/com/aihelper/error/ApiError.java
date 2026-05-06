package com.aihelper.error;

import com.aihelper.context.ApiRequestContextFilter;
import java.time.Instant;
import org.slf4j.MDC;

public record ApiError(
        String code,
        String message,
        String requestId,
        Instant timestamp
) {
    public static ApiError of(String code, String message) {
        return new ApiError(code, message, MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC), Instant.now());
    }
}
