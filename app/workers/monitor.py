from __future__ import annotations

import logging
from typing import Any

import asyncio

from apscheduler.schedulers.background import BackgroundScheduler

from app.services.ping_store import ping_store
from app.workers.kubernetes_worker import run_once as run_kubernetes_worker_once
from app.workers.logs_worker import run_once as run_logs_worker_once
from app.workers.ping_worker import run_once as run_ping_worker_once
from app.workers.sql_worker import run_once as run_sql_worker_once
from app.workers.ssl_worker import run_once as run_ssl_worker_once

logger = logging.getLogger(__name__)


class MonitorScheduler:
    def __init__(self) -> None:
        self._scheduler = BackgroundScheduler(timezone="UTC")
        self._running = False
        self._monitoring_job_ids = {
            "monitor:ping": run_ping_worker_once,
            "monitor:ssl": run_ssl_worker_once,
            "monitor:kubernetes": run_kubernetes_worker_once,
            "monitor:sql": run_sql_worker_once,
            "monitor:logs": run_logs_worker_once,
        }

    def _job_id(self, probe_id: str) -> str:
        return f"probe:{probe_id}"

    def _run_probe_job(self, probe_id: str) -> None:
        try:
            ping_store.run_probe_check(probe_id)
        except Exception as exc:  # pragma: no cover - runtime safety
            logger.exception("Probe job failed for %s: %s", probe_id, exc)

    @staticmethod
    def _run_async_job(coro_factory: Any) -> None:
        # APScheduler background thread has no running loop; create one per invocation.
        try:
            asyncio.run(coro_factory())
        except RuntimeError:
            loop = asyncio.new_event_loop()
            try:
                asyncio.set_event_loop(loop)
                loop.run_until_complete(coro_factory())
            finally:
                loop.close()
                asyncio.set_event_loop(None)
        except Exception as exc:  # pragma: no cover - runtime safety
            logger.exception("Monitoring worker job failed: %s", exc)

    def start(self) -> None:
        if self._running:
            return
        self._scheduler.start()
        self._running = True
        self.reconcile_jobs()
        self._register_monitoring_jobs()

    def stop(self) -> None:
        if not self._running:
            return
        self._scheduler.shutdown(wait=False)
        self._running = False

    def reconcile_jobs(self) -> None:
        if not self._running:
            return

        probes = ping_store.list_all()
        desired_job_ids: set[str] = set()

        for probe in probes:
            job_id = self._job_id(probe["id"])
            desired_job_ids.add(job_id)
            interval_sec = max(5, int(probe.get("interval_sec", 60)))
            existing = self._scheduler.get_job(job_id)
            if existing is None:
                self._scheduler.add_job(
                    self._run_probe_job,
                    "interval",
                    seconds=interval_sec,
                    id=job_id,
                    replace_existing=True,
                    args=[probe["id"]],
                    max_instances=1,
                    coalesce=True,
                )
            else:
                trigger: Any = existing.trigger
                current_interval = int(trigger.interval.total_seconds())
                if current_interval != interval_sec:
                    self._scheduler.reschedule_job(job_id, trigger="interval", seconds=interval_sec)

        for job in self._scheduler.get_jobs():
            if job.id.startswith("probe:") and job.id not in desired_job_ids:
                self._scheduler.remove_job(job.id)

    def _register_monitoring_jobs(self) -> None:
        if not self._running:
            return

        for job_id, worker in self._monitoring_job_ids.items():
            existing = self._scheduler.get_job(job_id)
            if existing is None:
                self._scheduler.add_job(
                    self._run_async_job,
                    "interval",
                    seconds=60,
                    id=job_id,
                    replace_existing=True,
                    args=[worker],
                    max_instances=1,
                    coalesce=True,
                )


monitor_scheduler = MonitorScheduler()
