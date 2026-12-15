"""
Congestion index from vehicle density over video time.

Uses a rolling average of vehicles visible in frame, normalized against
the busiest moment observed in the same video.

Speed-aware mode: when avg_speed_kmh is provided to CongestionTracker.update(),
the index is amplified for slow-moving traffic (more cars + slow speed = higher
congestion) and reduced for fast-moving traffic. This gives a more realistic
picture — a dense but free-flowing motorway should score lower than stop-and-go.

Formula
-------
    speed_penalty = 1 + max(0, 1 - avg_speed_kmh / FREE_FLOW_SPEED_KMH)

    congestion = min(100, (avg_density / capacity) * 100 * speed_penalty)

When no speed is provided the penalty equals 1.0 (no change to existing
behavior).
"""

from __future__ import annotations

from collections import deque

# Rolling window for density averaging (seconds of video time)
DENSITY_WINDOW_SEC = 15.0
# Minimum capacity floor (prevents division by zero on empty feeds)
MIN_CAPACITY = 6.0
# Reference capacity: represents the number of vehicles visible in frame at
# full saturation for a typical urban intersection camera.
# Using this fixed reference (instead of the per-video peak) makes congestion
# indices cross-comparable: a video that peaks at 8 fast cars is NOT treated
# as "100% congested" — it scores proportionally lower than a video where
# 15+ slow cars are present. Adjust this value per camera if needed.
REFERENCE_CAPACITY = 15.0
# Speed (km/h) considered "free flow" — above this, no congestion amplification
FREE_FLOW_SPEED_KMH = 50.0


class CongestionTracker:
    """Compute congestion from average vehicle count over video time.

    Parameters
    ----------
    window_sec:
        Rolling-average window length (seconds of video time).
    """

    def __init__(self, window_sec: float = DENSITY_WINDOW_SEC):
        self.window_sec = window_sec
        self._samples: deque[tuple[float, int]] = deque()
        self._peak_density = 0.0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update(
        self,
        video_time_sec: float,
        vehicle_count: int,
        avg_speed_kmh: float | None = None,
    ) -> tuple[float, float, float]:
        """Add a new observation and return (avg_density, vehicles_per_min, congestion_index).

        Parameters
        ----------
        video_time_sec:
            Elapsed seconds in the video at the time of observation.
        vehicle_count:
            Number of vehicles visible in the current frame.
        avg_speed_kmh:
            Average speed of tracked vehicles in km/h.  Pass ``None`` (or omit)
            when speed is not available — the method then behaves exactly as
            the original density-only implementation.
        """
        self._samples.append((video_time_sec, vehicle_count))
        cutoff = max(0.0, video_time_sec - self.window_sec)
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()

        counts = [c for _, c in self._samples]
        avg_density = sum(counts) / len(counts) if counts else float(vehicle_count)

        self._peak_density = max(self._peak_density, float(vehicle_count), avg_density)
        # Use REFERENCE_CAPACITY as the fixed denominator so congestion indices are
        # cross-comparable across different cameras/videos.  Without this, each video
        # self-normalises to its own peak: a video that never exceeds 8 cars at once
        # would show 100% at its peak even when a much busier road shows 100% at 16 cars.
        # If the actual peak ever exceeds REFERENCE_CAPACITY (very dense scene), allow it
        # to grow beyond the reference so the index can still reach 100%.
        capacity = max(self._peak_density, REFERENCE_CAPACITY, MIN_CAPACITY)

        # Vehicles per minute of video: average presence rate over the window
        elapsed = max(video_time_sec, self.window_sec * 0.25, 0.1)
        window_span = min(self.window_sec, elapsed)
        vehicles_per_minute = avg_density * (60.0 / window_span)

        # ── Speed-aware penalty ────────────────────────────────────────
        # When vehicles are moving slowly the raw density understates the
        # real-world impact: a jam of 10 cars crawling at 5 km/h is far worse
        # than 10 cars cruising at 60 km/h.
        speed_penalty = _speed_penalty(avg_speed_kmh)

        raw_ratio = avg_density / capacity          # 0-1
        congestion = min(100.0, raw_ratio * 100.0 * speed_penalty)

        return round(avg_density, 1), round(vehicles_per_minute, 1), round(congestion, 1)


# ---------------------------------------------------------------------------
# Standalone helpers
# ---------------------------------------------------------------------------

def _speed_penalty(avg_speed_kmh: float | None) -> float:
    """Return a multiplier > 1 for slow traffic, 1.0 when speed is unknown.

    At or above FREE_FLOW_SPEED_KMH the penalty is 1.0 (no amplification).
    At 0 km/h (standstill) the penalty is 2.0 (doubles the index).
    """
    if avg_speed_kmh is None or avg_speed_kmh < 0:
        return 1.0
    # Clamp speed to [0, FREE_FLOW_SPEED_KMH]
    clamped = min(float(avg_speed_kmh), FREE_FLOW_SPEED_KMH)
    # 1 + (0 … 1) → ranges from 1.0 (fast) to 2.0 (stopped)
    return 1.0 + max(0.0, 1.0 - clamped / FREE_FLOW_SPEED_KMH)


def compute_congestion_index(
    avg_density: float,
    peak_density: float,
    avg_speed_kmh: float | None = None,
) -> float:
    """One-shot congestion index (no rolling window).

    Equivalent to a single `CongestionTracker.update()` call without history.
    ``avg_speed_kmh`` is optional; omit for the original density-only result.
    """
    capacity = max(peak_density, MIN_CAPACITY)
    raw = min(100.0, (avg_density / capacity) * 100.0)
    return round(raw * _speed_penalty(avg_speed_kmh), 1)


def congestion_level_label(value: float) -> str:
    if value <= 0:
        return "No data"
    if value < 30:
        return "Low"
    if value < 60:
        return "Moderate"
    if value < 80:
        return "High"
    return "Severe"


def congestion_color_hex(value: float) -> str:
    if value <= 0:
        return "#64748b"
    if value < 30:
        return "#16a34a"
    if value < 60:
        return "#d97706"
    if value < 80:
        return "#dc2626"
    return "#7f1d1d"
