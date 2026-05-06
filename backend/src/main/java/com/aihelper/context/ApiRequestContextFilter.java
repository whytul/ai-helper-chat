package com.aihelper.context;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class ApiRequestContextFilter extends OncePerRequestFilter {

    public static final String USER_ID_HEADER = "X-User-Id";
    public static final String REQUEST_ID_HEADER = "X-Request-Id";
    public static final String USER_ID_MDC = "userId";
    public static final String REQUEST_ID_MDC = "requestId";

    // TODO(security): remove DEV_DEFAULT_USER fallback when real authentication lands.
    // See SECURITY_TODO.md at repo root. Intentionally insecure for early development only.
    static final String DEV_DEFAULT_USER = "dev";

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        String userId = headerOrDefault(req, USER_ID_HEADER, DEV_DEFAULT_USER);
        String requestId = headerOrDefault(req, REQUEST_ID_HEADER, UUID.randomUUID().toString());

        MDC.put(USER_ID_MDC, userId);
        MDC.put(REQUEST_ID_MDC, requestId);
        res.setHeader(REQUEST_ID_HEADER, requestId);
        try {
            chain.doFilter(req, res);
        } finally {
            MDC.remove(USER_ID_MDC);
            MDC.remove(REQUEST_ID_MDC);
        }
    }

    private static String headerOrDefault(HttpServletRequest req, String header, String fallback) {
        String value = req.getHeader(header);
        return (value == null || value.isBlank()) ? fallback : value;
    }
}
