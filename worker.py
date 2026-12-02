"""Vast.ai PyWorker for a singing-voice model server on the same machine (127.0.0.1:18000).

Vast's start_server.sh clones this repository (PYWORKER_REPO) and runs `python3 -m worker`. Requests
from Vast's router arrive here signed; their payload goes on to the model server as JSON at the same
path. Load is counted in seconds of audio to sing.
"""
import random

from vastai import BenchmarkConfig, HandlerConfig, LogActionConfig, Worker, WorkerConfig

TAIL = 1.5  # a phrase's release and the silence between phrases in a batch, seconds


def audio_seconds(payload: dict) -> float:
    jobs = payload.get("jobs") or []
    return max(1.0, sum(max(n["start"] + n["duration"] for n in job["notes"]) + TAIL for job in jobs))


def bench_batch() -> dict:
    """A short line on "la" at random pitches, sung and checked but not uploaded (no `upload`)."""
    notes, t = [], 0.3
    for _ in range(14):
        notes.append({"part": 0, "start": round(t, 3), "duration": 0.5, "midi": random.choice([60, 62, 64, 65, 67, 69, 71]),
                      "syl": {"onset": ["l"], "vowels": ["a"], "coda": [], "inner": []}})
        t += 0.55
    key = f"{random.getrandbits(160):040x}"
    return {"jobs": [{"key": key, "bank": "nishiren", "phoneset": "nishiren-it", "speaker": "Standard", "gender": 0, "transpose": 0,
                      "steps": 10, "part": 0, "style": "natural", "notes": notes}]}


worker_config = WorkerConfig(
    model_server_url="http://127.0.0.1",
    model_server_port=18000,
    model_log_file="/var/log/sing/server.log",
    model_healthcheck_url="/health",
    handlers=[
        # Batches render one at a time on the GPU (the model server's lock), but encoding and uploads overlap.
        HandlerConfig(route="/sing", allow_parallel_requests=True, max_queue_time=60.0, workload_calculator=audio_seconds,
                      benchmark_config=BenchmarkConfig(generator=bench_batch, runs=4, concurrency=2)),
        HandlerConfig(route="/warm", allow_parallel_requests=True, max_queue_time=60.0, workload_calculator=lambda payload: 1.0),
    ],
    log_action_config=LogActionConfig(
        on_load=["SING_READY"],
        on_error=["SING_FAILED", '{"bank": "nishiren", "self_test"', '{"retiring"'],
    ),
)

if __name__ == "__main__":
    Worker(worker_config).run()
