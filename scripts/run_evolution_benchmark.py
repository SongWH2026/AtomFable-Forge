#!/usr/bin/env python3
"""
P0 进化评测脚本 — 对本地 Genesis API 依次跑 benchmark 用例并统计通过率。

用法:
  python scripts/run_evolution_benchmark.py
  python scripts/run_evolution_benchmark.py --base http://127.0.0.1:18765
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

try:
    import httpx
    import yaml
except ImportError:
    print("需要 httpx 与 pyyaml: pip install httpx pyyaml", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_PATH = ROOT / "app_sandbox" / ".genesis" / "evolution_benchmark.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description="Genesis evolution benchmark")
    parser.add_argument("--base", default="http://127.0.0.1:18765")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()

    if not BENCHMARK_PATH.is_file():
        print(f"找不到 {BENCHMARK_PATH}", file=sys.stderr)
        return 1

    cases = yaml.safe_load(BENCHMARK_PATH.read_text(encoding="utf-8")).get("cases", [])
    client = httpx.Client(base_url=args.base, timeout=30.0)

    try:
        health = client.get("/health")
        health.raise_for_status()
    except Exception as exc:
        print(f"API 不可用 {args.base}: {exc}", file=sys.stderr)
        return 1

    passed = 0
    for case in cases:
        cid = case.get("id", "?")
        req = case.get("requirement", "")
        print(f"\n=== [{cid}] {req[:60]}...")
        started = time.time()
        try:
            resp = client.post(
                "/genesis/factory/run",
                json={"requirement": req, "async_mode": False},
            )
            resp.raise_for_status()
            run = resp.json()
        except Exception as exc:
            print(f"  FAIL 启动失败: {exc}")
            continue

        run_id = run.get("run_id")
        if run_id and run.get("status") not in ("completed", "failed"):
            deadline = time.time() + args.timeout
            while time.time() < deadline:
                poll = client.get(f"/genesis/factory/runs/{run_id}")
                poll.raise_for_status()
                run = poll.json()
                if run.get("status") in ("completed", "failed"):
                    break
                time.sleep(2)

        status = run.get("status")
        ok = status == "completed"
        if ok:
            passed += 1
            snap = run.get("deploy_result") or {}
            print(
                f"  PASS  module={run.get('module_id')} "
                f"post_snapshot={snap.get('post_snapshot_id', '—')} "
                f"({time.time() - started:.1f}s)"
            )
        else:
            print(f"  FAIL  status={status} error={run.get('last_error', '—')}")

    total = len(cases)
    print(f"\n--- 结果: {passed}/{total} 通过 ---")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
