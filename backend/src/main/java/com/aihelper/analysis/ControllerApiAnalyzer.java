package com.aihelper.analysis;

import com.aihelper.analysis.AnalysisDtos.AnnotationAnalysis;
import com.aihelper.analysis.AnalysisDtos.ControllerApiAnalysis;
import com.aihelper.analysis.AnalysisDtos.EndpointAnalysis;
import com.aihelper.analysis.AnalysisDtos.EndpointBody;
import com.aihelper.analysis.AnalysisDtos.EndpointParameter;
import com.aihelper.analysis.AnalysisDtos.MethodAnalysis;
import com.aihelper.analysis.AnalysisDtos.ParameterAnalysis;
import com.aihelper.analysis.AnalysisDtos.TypeAnalysis;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Specializes a generic {@link TypeAnalysis} into a Spring controller's REST API view. Skips types
 * not annotated with {@code @RestController} or {@code @Controller}.
 */
public class ControllerApiAnalyzer {

  private static final Map<String, String> SHORTCUT_VERBS =
      Map.of(
          "GetMapping", "GET",
          "PostMapping", "POST",
          "PutMapping", "PUT",
          "DeleteMapping", "DELETE",
          "PatchMapping", "PATCH");

  public Optional<ControllerApiAnalysis> analyze(TypeAnalysis type) {
    boolean isController =
        type.annotations().stream()
            .anyMatch(a -> a.name().equals("RestController") || a.name().equals("Controller"));
    if (!isController) {
      return Optional.empty();
    }

    String basePath =
        findAnnotation(type.annotations(), "RequestMapping")
            .map(a -> firstNonEmpty(a.arguments().get("value"), a.arguments().get("path")))
            .orElse("");

    List<EndpointAnalysis> endpoints = new ArrayList<>();
    for (MethodAnalysis method : type.methods()) {
      mappingFor(method).ifPresent(m -> endpoints.add(buildEndpoint(method, basePath, m)));
    }
    return Optional.of(new ControllerApiAnalysis(type.fullyQualifiedName(), endpoints));
  }

  private Optional<MappingInfo> mappingFor(MethodAnalysis method) {
    for (AnnotationAnalysis ann : method.annotations()) {
      String verb = SHORTCUT_VERBS.get(ann.name());
      if (verb != null) {
        return Optional.of(
            new MappingInfo(
                verb,
                firstNonEmpty(ann.arguments().get("value"), ann.arguments().get("path")),
                ann.arguments().get("consumes"),
                ann.arguments().get("produces")));
      }
      if (ann.name().equals("RequestMapping")) {
        String method0 = ann.arguments().getOrDefault("method", "");
        String verb0 = method0.replaceAll(".*RequestMethod\\.", "").replaceAll("[{}\\s]", "");
        return Optional.of(
            new MappingInfo(
                verb0.isEmpty() ? "GET" : verb0,
                firstNonEmpty(ann.arguments().get("value"), ann.arguments().get("path")),
                ann.arguments().get("consumes"),
                ann.arguments().get("produces")));
      }
    }
    return Optional.empty();
  }

  private EndpointAnalysis buildEndpoint(
      MethodAnalysis method, String basePath, MappingInfo mapping) {
    String fullPath = joinPath(basePath, mapping.path);
    List<EndpointParameter> params = new ArrayList<>();
    EndpointBody body = null;

    for (ParameterAnalysis p : method.parameters()) {
      var location = parameterLocation(p);
      if (location == null) {
        continue; // unannotated or non-binding (e.g., HttpServletRequest); skip in W5
      }
      if (location.in.equals("BODY")) {
        body = new EndpointBody(p.type(), location.required);
      } else {
        params.add(new EndpointParameter(p.name(), p.type(), location.in, location.required));
      }
    }

    return new EndpointAnalysis(
        method.fqId(),
        mapping.verb,
        fullPath,
        params,
        body,
        method.returnType(),
        toList(mapping.consumes),
        toList(mapping.produces));
  }

  private record ParamLocation(String in, boolean required) {}

  private static ParamLocation parameterLocation(ParameterAnalysis p) {
    for (AnnotationAnalysis a : p.annotations()) {
      switch (a.name()) {
        case "PathVariable" -> {
          return new ParamLocation("PATH", boolArg(a, "required", true));
        }
        case "RequestParam" -> {
          return new ParamLocation("QUERY", boolArg(a, "required", true));
        }
        case "RequestHeader" -> {
          return new ParamLocation("HEADER", boolArg(a, "required", true));
        }
        case "CookieValue" -> {
          return new ParamLocation("COOKIE", boolArg(a, "required", true));
        }
        case "RequestBody" -> {
          return new ParamLocation("BODY", boolArg(a, "required", true));
        }
        default -> {}
      }
    }
    return null;
  }

  private static boolean boolArg(AnnotationAnalysis a, String key, boolean fallback) {
    String v = a.arguments().get(key);
    if (v == null) return fallback;
    return Boolean.parseBoolean(v.trim());
  }

  private static String joinPath(String base, String sub) {
    String b = base == null ? "" : base.trim();
    String s = sub == null ? "" : sub.trim();
    if (b.isEmpty() && s.isEmpty()) return "/";
    if (b.isEmpty()) return ensureLeadingSlash(s);
    if (s.isEmpty()) return ensureLeadingSlash(b);
    return ensureLeadingSlash(stripTrailingSlash(b) + ensureLeadingSlash(s));
  }

  private static String ensureLeadingSlash(String s) {
    return s.startsWith("/") ? s : "/" + s;
  }

  private static String stripTrailingSlash(String s) {
    return (s.length() > 1 && s.endsWith("/")) ? s.substring(0, s.length() - 1) : s;
  }

  private static Optional<AnnotationAnalysis> findAnnotation(
      List<AnnotationAnalysis> list, String name) {
    return list.stream().filter(a -> a.name().equals(name)).findFirst();
  }

  private static String firstNonEmpty(String... values) {
    for (String v : values) {
      if (v != null && !v.isBlank()) return v;
    }
    return "";
  }

  private static List<String> toList(String csv) {
    if (csv == null || csv.isBlank()) return List.of();
    String stripped = csv.replaceAll("[{}\\s]", "");
    return List.of(stripped.split(","));
  }

  private record MappingInfo(String verb, String path, String consumes, String produces) {}
}
