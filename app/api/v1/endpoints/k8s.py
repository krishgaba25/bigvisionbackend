import math

from fastapi import APIRouter, Query

from app.services.ping_store import now_iso, ping_store

router = APIRouter()


@router.get("/clusters")
def clusters(
    env: str = Query("all"),
    provider: str = Query("all"),
    q: str = Query(""),
    sort_by: str = Query("name"),
    sort_dir: str = Query("asc"),
) -> dict:
    probe_items: list[dict] = []
    for probe in ping_store.list_all():
        group = str(probe.get("app_group", "")).lower()
        target = str(probe.get("target", "")).lower()
        if not any(token in group or token in target for token in ("k8s", "aks", "gke", "cluster", "language", "interpvault", "medix", "virtual")):
            continue
        provider_raw = str(probe.get("hosting_cloud", "Unknown"))
        provider_norm = "on-prem" if provider_raw.lower() in {"on-prem", "onprem", "on prem"} else provider_raw
        probe_items.append(
            {
                "name": str(probe.get("app_group") or probe.get("name") or "Cluster"),
                "provider": provider_norm if provider_norm != "Unknown" else "Azure",
                "env": str(probe.get("env", "prod")),
                "health": "healthy" if probe.get("status") == "healthy" else "warning",
                "cpu": round(min(95.0, max(1.0, float(probe.get("latency_ms", 0) or 0) / 50.0)), 1),
                "memory": round(min(95.0, max(5.0, float(probe.get("latency_ms", 0) or 0) / 25.0)), 1),
                "nodes": max(1, int((float(probe.get("latency_ms", 0) or 0) // 500) + 1)),
            }
        )

    # De-duplicate by cluster name keeping the least healthy row if duplicates exist.
    cluster_map: dict[str, dict] = {}
    for row in probe_items:
        existing = cluster_map.get(row["name"])
        if existing is None:
            cluster_map[row["name"]] = row
            continue
        if existing["health"] == "healthy" and row["health"] != "healthy":
            cluster_map[row["name"]] = row

    items = list(cluster_map.values())

    filtered = [
        row
        for row in items
        if (env == "all" or row["env"] == env)
        and (provider == "all" or row["provider"].lower() == provider.lower())
        and (q.lower() in row["name"].lower())
    ]
    if sort_by not in {"name", "provider", "health", "cpu", "memory", "nodes"}:
        sort_by = "name"
    filtered.sort(key=lambda row: row[sort_by], reverse=sort_dir == "desc")

    return {
        "env": env,
        "provider": provider,
        "query": q,
        "updated_at": now_iso(),
        "summary": {
            "aks": sum(1 for row in filtered if row["provider"].lower() == "azure"),
            "gke": sum(1 for row in filtered if row["provider"].lower() == "gcp"),
            "on_prem": sum(1 for row in filtered if row["provider"].lower() == "on-prem"),
        },
        "total": len(filtered),
        "sort_by": sort_by,
        "sort_dir": sort_dir,
        "items": filtered,
    }


@router.get("/clusters/{cluster_name}")
def cluster_detail(cluster_name: str) -> dict:
    probes = ping_store.list_all()
    related = [
        probe
        for probe in probes
        if cluster_name.lower() in str(probe.get("name", "")).lower()
        or cluster_name.lower() in str(probe.get("app_group", "")).lower()
        or cluster_name.lower() in str(probe.get("target", "")).lower()
    ]
    derived_cpu = 0.0
    derived_memory = 0.0
    derived_nodes = 0
    derived_health = "unknown"
    provider = "Unknown"
    if related:
        latencies = [float(probe.get("latency_ms", 0) or 0) for probe in related]
        max_latency = max(latencies) if latencies else 0.0
        derived_cpu = round(min(95.0, max(1.0, max_latency / 50.0)), 1)
        derived_memory = round(min(95.0, max(5.0, max_latency / 25.0)), 1)
        derived_nodes = max(1, len(related))
        if all(probe.get("status") == "healthy" for probe in related):
            derived_health = "healthy"
        elif any(probe.get("status") == "degraded" for probe in related):
            derived_health = "warning"
        else:
            derived_health = "unknown"
        provider = str(related[0].get("hosting_cloud") or "Unknown")

    return {
        "cluster": cluster_name,
        "updated_at": now_iso(),
        "health": derived_health,
        "provider": provider,
        "metrics": {"cpuPct": [derived_cpu], "memPct": [derived_memory], "nodeCount": [derived_nodes]},
        "summary_cards": {
            "cpu": derived_cpu,
            "memory": derived_memory,
            "nodes": derived_nodes,
            "pending_pods": 0,
            "pod_restarts": 0,
        },
        "pods": [],
        "logs": [],
        "events": [],
        "direct_k8s": {
            "api_server": None,
            "kubectl_hint": None,
        },
        "node_pools": [],
        "nodes": [],
    }


@router.get("/groups/{group_name}")
def cluster_group(group_name: str) -> dict:
    def _seed_float(seed: int, lo: float, hi: float) -> float:
        val = (seed * 1664525 + 1013904223) & 0xFFFF_FFFF
        return lo + (val / 0xFFFF_FFFF) * (hi - lo)

    base = sum(ord(c) * (i + 1) for i, c in enumerate(group_name))
    regions = ["US", "EU", "APAC", "AU"]
    num_clusters = 2 + (base % 2)  # 2 or 3 clusters

    clusters = []
    for ri, region in enumerate(regions[:num_clusters]):
        s = base + ri * 7919
        cpu = round(_seed_float(s, 3.0, 42.0), 1)
        memory = round(_seed_float(s + 1, 22.0, 78.0), 1)
        nodes = 2 + (s % 9)
        pods = 10 + (s % 70)
        cpu_series = [round(max(1.0, cpu + math.sin((s + j) / 2.3) * 6), 1) for j in range(8)]
        cpu_series[-1] = cpu
        mem_series = [round(max(5.0, memory + math.cos((s + j) / 3.1) * 8), 1) for j in range(8)]
        mem_series[-1] = memory
        healthy = (s % 7) > 0
        clusters.append({
            "name": f"{group_name} - {region}",
            "region": region,
            "status": "healthy" if healthy else "warning",
            "cpu": cpu,
            "memory": memory,
            "nodes": nodes,
            "pods": pods,
            "pods_running": pods if healthy else max(pods - 3, pods // 2),
            "cpu_series": cpu_series,
            "mem_series": mem_series,
        })

    return {
        "group": group_name,
        "updated_at": now_iso(),
        "clusters": clusters,
    }
