from __future__ import annotations

from app.workers.monitor import monitor_scheduler


def test_monitor_scheduler_registers_60_second_worker_jobs() -> None:
    monitor_scheduler.start()
    try:
        scheduler = monitor_scheduler._scheduler
        expected_ids = {
            "monitor:ping",
            "monitor:ssl",
            "monitor:kubernetes",
            "monitor:sql",
            "monitor:logs",
        }
        actual_ids = {job.id for job in scheduler.get_jobs() if job.id in expected_ids}
        assert actual_ids == expected_ids

        for job_id in expected_ids:
            job = scheduler.get_job(job_id)
            assert job is not None
            interval_seconds = int(job.trigger.interval.total_seconds())
            assert interval_seconds == 60
    finally:
        monitor_scheduler.stop()
