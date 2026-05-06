import os

# Disable OTel SDK during tests — avoids BatchSpanProcessor noise on shutdown
# (background thread tries to flush after pytest closes stdout).
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
