"""Phase 7 — 응답 시간 / 동시 호출 / memory peak 측정 helper.

W17 monitoring prototype 으로 재사용 가능. metric collector 는 OTel exporter 로
나중에 이동 가능 (현재 console exporter 활성).
"""

from __future__ import annotations

import asyncio
import statistics
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LatencySample:
    """단일 호출의 latency 측정 결과."""

    elapsed_s: float
    success: bool
    error_msg: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)  # 응답 메타 누적


@dataclass
class LatencyStats:
    """N 호출의 분포 통계."""

    count: int
    success_count: int
    failure_count: int
    p50_s: float
    p95_s: float
    p99_s: float
    mean_s: float
    min_s: float
    max_s: float


def compute_latency_stats(samples: list[LatencySample]) -> LatencyStats:
    """LatencySample list → percentile 통계.

    실패 sample 도 elapsed_s 포함 (timeout 도 측정 대상). p50/p95 는 모든 sample 기준.
    """
    if not samples:
        return LatencyStats(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    elapsed = sorted(s.elapsed_s for s in samples)
    success = sum(1 for s in samples if s.success)
    n = len(elapsed)
    return LatencyStats(
        count=n,
        success_count=success,
        failure_count=n - success,
        p50_s=elapsed[int(n * 0.50)] if n > 1 else elapsed[0],
        p95_s=elapsed[min(int(n * 0.95), n - 1)],
        p99_s=elapsed[min(int(n * 0.99), n - 1)],
        mean_s=statistics.mean(elapsed),
        min_s=elapsed[0],
        max_s=elapsed[-1],
    )


async def measure_call(
    call: Callable[[], Awaitable[Any]],
    metadata_extractor: Callable[[Any], dict[str, Any]] | None = None,
) -> LatencySample:
    """단일 호출 측정. metadata_extractor 가 응답 → 메타 dict 변환 (LLM fallback rate 등)."""
    start = time.perf_counter()
    try:
        result = await call()
        elapsed = time.perf_counter() - start
        meta = metadata_extractor(result) if metadata_extractor else {}
        return LatencySample(elapsed_s=elapsed, success=True, metadata=meta)
    except Exception as e:
        elapsed = time.perf_counter() - start
        return LatencySample(
            elapsed_s=elapsed, success=False, error_msg=type(e).__name__ + ": " + str(e)[:200]
        )


async def measure_serial(
    call_factory: Callable[[], Awaitable[Any]],
    n: int,
    metadata_extractor: Callable[[Any], dict[str, Any]] | None = None,
) -> list[LatencySample]:
    """순차 N 호출. 각 호출 별 측정.

    p50/p95/p99 측정의 base. baseline 측정에 사용.
    """
    samples: list[LatencySample] = []
    for _ in range(n):
        sample = await measure_call(call_factory, metadata_extractor)
        samples.append(sample)
    return samples


async def measure_concurrent(
    call_factory: Callable[[], Awaitable[Any]],
    concurrency: int,
    metadata_extractor: Callable[[Any], dict[str, Any]] | None = None,
) -> list[LatencySample]:
    """동시 N 호출 (asyncio.gather). 동시성 latency 측정.

    p50 증가율 검증 (vs 순차 baseline).
    """
    coros = [measure_call(call_factory, metadata_extractor) for _ in range(concurrency)]
    return await asyncio.gather(*coros)


def llm_fallback_rate(samples: list[LatencySample], meta_key: str = "llm_fallback_used") -> float:
    """response metadata 의 llm_fallback_used 누적 비율.

    각 endpoint 의 generation_metadata.llm_fallback_used (bool) 또는 fallback_rate (float)
    누적. meta_key 가 bool 이면 단순 비율, float 이면 평균.
    """
    if not samples:
        return 0.0
    success = [s for s in samples if s.success and meta_key in s.metadata]
    if not success:
        return 0.0
    values = [s.metadata[meta_key] for s in success]
    if all(isinstance(v, bool) for v in values):
        return sum(1 for v in values if v) / len(values)
    return sum(float(v) for v in values) / len(values)


def memory_peak_mb() -> float:
    """현재 process 의 RSS peak — psutil 가용 시. 미설치 시 -1."""
    try:
        import psutil  # type: ignore[import-untyped]

        proc = psutil.Process()
        return proc.memory_info().rss / 1024 / 1024
    except ImportError:
        return -1.0
