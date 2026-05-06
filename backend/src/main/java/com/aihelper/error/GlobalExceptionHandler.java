package com.aihelper.error;

import com.aihelper.aiservice.AiServiceClient;
import com.aihelper.analysis.AnalysisException;
import com.github.javaparser.ParseProblemException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class GlobalExceptionHandler {

  private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

  @ExceptionHandler(AiServiceClient.AiServiceException.class)
  public ResponseEntity<ApiError> handleAiServiceException(AiServiceClient.AiServiceException ex) {
    log.warn("ai-service call failed: {}", ex.getMessage());
    return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
        .body(ApiError.of("AI_SERVICE_UNAVAILABLE", ex.getMessage()));
  }

  @ExceptionHandler(MethodArgumentNotValidException.class)
  public ResponseEntity<ApiError> handleValidation(MethodArgumentNotValidException ex) {
    String msg =
        ex.getBindingResult().getAllErrors().stream()
            .findFirst()
            .map(e -> e.getDefaultMessage())
            .orElse("validation failed");
    return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(ApiError.of("VALIDATION_ERROR", msg));
  }

  @ExceptionHandler(HttpMessageNotReadableException.class)
  public ResponseEntity<ApiError> handleMalformedBody(HttpMessageNotReadableException ex) {
    return ResponseEntity.status(HttpStatus.BAD_REQUEST)
        .body(ApiError.of("MALFORMED_REQUEST", "request body is malformed"));
  }

  @ExceptionHandler(AnalysisException.class)
  public ResponseEntity<ApiError> handleAnalysisException(AnalysisException ex) {
    return ResponseEntity.status(HttpStatus.BAD_REQUEST)
        .body(ApiError.of("ANALYSIS_ERROR", ex.getMessage()));
  }

  @ExceptionHandler(ParseProblemException.class)
  public ResponseEntity<ApiError> handleParseProblem(ParseProblemException ex) {
    String detail =
        ex.getProblems().stream()
            .map(com.github.javaparser.Problem::getMessage)
            .collect(java.util.stream.Collectors.joining("; "));
    if (detail.isEmpty()) {
      detail = "invalid Java source";
    }
    log.warn("Java parse failed: {}", detail);
    return ResponseEntity.status(HttpStatus.BAD_REQUEST)
        .body(ApiError.of("PARSE_ERROR", "Java source parse failed: " + detail));
  }

  @ExceptionHandler(Exception.class)
  public ResponseEntity<ApiError> handleUnexpected(Exception ex) {
    log.error("unhandled exception", ex);
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body(ApiError.of("INTERNAL_ERROR", "internal server error"));
  }
}
