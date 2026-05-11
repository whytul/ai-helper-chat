import os

# Disable OTel SDK during tests — avoids BatchSpanProcessor noise on shutdown
# (background thread tries to flush after pytest closes stdout).
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

# Qdrant auto-ensure 는 startup 에 컬렉션을 만들려 하므로 테스트 기본은 off.
# qdrant 마커 테스트만 fixture 로 ensure_collections() 직접 호출.
os.environ.setdefault("QDRANT_AUTO_ENSURE", "false")
