package com.aihelper.context;

import static org.assertj.core.api.Assertions.assertThat;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

class ApiRequestContextFilterTest {

    private final ApiRequestContextFilter filter = new ApiRequestContextFilter();

    @AfterEach
    void clearMdc() {
        MDC.clear();
    }

    @Test
    void usesHeaderValuesWhenPresent() throws ServletException, IOException {
        var req = new MockHttpServletRequest();
        req.addHeader(ApiRequestContextFilter.USER_ID_HEADER, "alice");
        req.addHeader(ApiRequestContextFilter.REQUEST_ID_HEADER, "req-123");
        var res = new MockHttpServletResponse();

        var captured = new String[2];
        FilterChain chain = (request, response) -> {
            captured[0] = MDC.get(ApiRequestContextFilter.USER_ID_MDC);
            captured[1] = MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC);
        };

        filter.doFilter(req, res, chain);

        assertThat(captured[0]).isEqualTo("alice");
        assertThat(captured[1]).isEqualTo("req-123");
        assertThat(res.getHeader(ApiRequestContextFilter.REQUEST_ID_HEADER)).isEqualTo("req-123");
        assertThat(MDC.get(ApiRequestContextFilter.USER_ID_MDC)).isNull();
        assertThat(MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC)).isNull();
    }

    @Test
    void fallsBackToDevUserAndGeneratesRequestId() throws ServletException, IOException {
        var req = new MockHttpServletRequest();
        var res = new MockHttpServletResponse();

        var captured = new String[2];
        FilterChain chain = (ServletRequest request, ServletResponse response) -> {
            captured[0] = MDC.get(ApiRequestContextFilter.USER_ID_MDC);
            captured[1] = MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC);
        };

        filter.doFilter(req, res, chain);

        assertThat(captured[0]).isEqualTo(ApiRequestContextFilter.DEV_DEFAULT_USER);
        assertThat(captured[1]).isNotBlank();
        assertThat(res.getHeader(ApiRequestContextFilter.REQUEST_ID_HEADER)).isEqualTo(captured[1]);
    }

    @Test
    void cleansMdcEvenOnException() throws ServletException, IOException {
        var req = new MockHttpServletRequest();
        var res = new MockHttpServletResponse();

        FilterChain chain = (request, response) -> {
            throw new IOException("boom");
        };

        try {
            filter.doFilter(req, res, chain);
        } catch (IOException expected) {
            // expected
        }

        assertThat(MDC.get(ApiRequestContextFilter.USER_ID_MDC)).isNull();
        assertThat(MDC.get(ApiRequestContextFilter.REQUEST_ID_MDC)).isNull();
    }
}
