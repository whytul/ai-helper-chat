package com.aihelper.analysis;

/** Thrown when an analysis input (e.g., MyBatis mapper XML) is malformed or violates contract. */
public class AnalysisException extends RuntimeException {
  public AnalysisException(String message) {
    super(message);
  }

  public AnalysisException(String message, Throwable cause) {
    super(message, cause);
  }
}
