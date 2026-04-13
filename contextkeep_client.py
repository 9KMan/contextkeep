#!/usr/bin/env python3
"""
ContextKeep client for Software Factory pipeline.
Direct file-system access via patched MemoryManager — no network needed.

Usage:
    from contextkeep_client import CK
    ck = CK()
    ck.store("job:Acme Corp:api", "Budget $1,200, FastAPI, approved", tags=["job", "approved"])
    results = ck.search("Acme Corp API")
    ck.store_lead("Zylo Solutions", {"budget": "$40-70/hr", "converted": True})
    ck.store_job_result("JOB-000048", {"outcome": "escalated", "reason": "no build output"})
"""
import json
import sys
import os
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Bootstrap: patch MemoryManager CACHE_DIR before import
# ---------------------------------------------------------------------------
CK_DATA_DIR = os.environ.get("CK_DATA_DIR", "/home/deploy/ck_data")

# Add ContextKeep repo to path
CK_REPO = os.environ.get("CONTEXTKEEP_REPO", "/home/deploy/ContextKeep")
sys.path.insert(0, CK_REPO)

import core.memory_manager as _mm_mod
_mm_mod.CACHE_DIR = Path(CK_DATA_DIR) / "memories"
_mm_mod.CACHE_DIR.mkdir(parents=True, exist_ok=True)

from core.memory_manager import MemoryManager

# Global instance
_mm = MemoryManager()

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def store(key: str, content: str, tags=None, title: str = None) -> bool:
    """Store a memory. Returns True on success."""
    try:
        _mm.store_memory(key, content, tags or [], title)
        return True
    except Exception:
        return False

def retrieve(key: str):
    """Retrieve a memory by exact key. Returns dict or None."""
    return _mm.retrieve_memory(key)

def search(query: str):
    """Keyword/semantic search across all memories. Returns list."""
    return _mm.search_memories(query)

def list_all():
    """List all memories with metadata."""
    return _mm.list_memories()

def list_recent(count: int = 10):
    """Most recently updated memories."""
    return _mm.list_memories()[:count]

def delete(key: str) -> bool:
    """Delete a memory by key."""
    return _mm.delete_memory(key)

def stats():
    """Memory stats."""
    return _mm.get_stats()

# ---------------------------------------------------------------------------
# Pipeline helpers
# ---------------------------------------------------------------------------

def store_lead(client: str, data: dict, outcome: str = "unknown") -> bool:
    """Store a qualified or rejected lead for pattern analysis."""
    key = f"lead:{client.lower().replace(' ', '_')}"
    content = json.dumps({**data, "outcome": outcome, "stored_at": datetime.now().isoformat()})
    return store(key, content, tags=["lead", outcome], title=f"Lead: {client}")

def store_job_result(job_id: str, data: dict, outcome: str = "unknown") -> bool:
    """Store a job outcome for pipeline learning."""
    key = f"job:{job_id}"
    content = json.dumps({**data, "outcome": outcome, "stored_at": datetime.now().isoformat()})
    return store(key, content, tags=["job", outcome], title=f"Job: {job_id}")

def store_client_pref(client: str, pref: dict) -> bool:
    """Store client preferences (tech stack, budget, communication style)."""
    key = f"client:{client.lower().replace(' ', '_')}:prefs"
    content = json.dumps({**pref, "stored_at": datetime.now().isoformat()})
    return store(key, content, tags=["client", "preferences"], title=f"Prefs: {client}")

def store_pipeline_rule(rule_key: str, rule_content: str) -> bool:
    """Store a pipeline operational rule or lesson learned."""
    key = f"pipeline:{rule_key}"
    return store(key, rule_content, tags=["pipeline", "rule"], title=f"Rule: {rule_key}")

def get_client_memories(client: str):
    """Get all memories related to a client."""
    results = search(client)
    return {
        "prefs": [r for r in results if "/prefs" in r.get("key", "")],
        "jobs":  [r for r in results if r.get("key", "").startswith("job:")],
        "leads": [r for r in results if r.get("key", "").startswith("lead:")],
    }

def seed_pipeline_baseline() -> bool:
    """Seed initial pipeline memories if empty."""
    if _mm.list_memories():
        return False  # Already has data
    baseline = [
        ("pipeline:rules", "SOFTWARE FACTORY RULES — (1) Always push build output to its own public GitHub repo immediately after CEO approval. (2) Use mc alias 'factory' for MinIO. (3) poll-leads runs every 3 min. (4) Jobs without build output → CTO_ESCALATE. (5) No leading slash for Telegram slash commands.", ["pipeline", "rules"], "Pipeline Rules"),
        ("pipeline:tiers", "TIER DEFINITIONS — MICRO: <$500 / <1 week. MEDIUM: $500-$5K / 1-4 weeks. LARGE: >$5K / 1+ month.", ["pipeline", "tiers"], "Tier Definitions"),
        ("pipeline:states", "JOB STATES — INTAKE → BUILDING → DRAFT → REVIEW → DELIVERED. CTO_ESCALATE when no build output after approval.", ["pipeline", "states"], "Job States"),
        ("pipeline:minio", "MINIO SETUP — mc alias 'factory' in ~/.mc/config.json. Buckets: leads/incoming (R/W), leads/processed (R/W), jobs (R), builds (R). mc ls key has no path prefix.", ["pipeline", "minio"], "MinIO Config"),
        ("pipeline:github", "GITHUB — User 9KMan. PAT stored in ~/.netrc. Repo: github.com/9KMan. Each BUILDING job gets its own public repo after approval.", ["pipeline", "github"], "GitHub Config"),
        ("pipeline:bug:mc_ls_key", "BUG FIX: mc ls key never has path prefix. Use filename only. Download/archive must use full path like 'incoming/filename.ext'. Fixed 2026-04-12.", ["pipeline", "bug", "fixed"], "Bug: mc ls key"),
        ("pipeline:bug:job_id_uuid", "BUG FIX: job_id uses uuid suffix to avoid collisions. Use full job_id from jobs.json, never hardcode. Fixed 2026-04-12.", ["pipeline", "bug", "fixed"], "Bug: job_id collisions"),
    ]
    for key, content, tags, title in baseline:
        store(key, content, tags=tags, title=title)
    return True

def get_context_for_job(job_id: str) -> dict:
    """Get all relevant memories before starting a BUILD phase."""
    return {"job_memories": search(job_id)}

def get_context_for_lead(client: str) -> dict:
    """Get all relevant memories before qualifying a lead."""
    return get_client_memories(client)

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Commands: store|search|list|stats|seed|client_mem|job_result|lead|rule|context_job|context_lead")
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd == "store":
        key = sys.argv[2] if len(sys.argv) > 2 else "test:key"
        content = sys.argv[3] if len(sys.argv) > 3 else "test content"
        tags = sys.argv[4].split(",") if len(sys.argv) > 4 else []
        ok = store(key, content, tags)
        print(f"Stored {key}: {ok}")
    elif cmd == "search":
        q = sys.argv[2] if len(sys.argv) > 2 else ""
        print(json.dumps(search(q), indent=2))
    elif cmd == "list":
        print(json.dumps(list_all(), indent=2))
    elif cmd == "stats":
        print(json.dumps(stats(), indent=2))
    elif cmd == "seed":
        ok = seed_pipeline_baseline()
        print(f"Seeded: {ok}")
    elif cmd == "client_mem":
        client = sys.argv[2] if len(sys.argv) > 2 else ""
        print(json.dumps(get_client_memories(client), indent=2))
    elif cmd == "job_result":
        job_id = sys.argv[2] if len(sys.argv) > 2 else "JOB-TEST"
        outcome = sys.argv[3] if len(sys.argv) > 3 else "approved"
        ok = store_job_result(job_id, {"note": "cli"}, outcome)
        print(f"Stored: {ok}")
    elif cmd == "lead":
        client = sys.argv[2] if len(sys.argv) > 2 else "TestClient"
        outcome = sys.argv[3] if len(sys.argv) > 3 else "qualified"
        ok = store_lead(client, {"budget": "test"}, outcome)
        print(f"Stored: {ok}")
    elif cmd == "rule":
        rule_key = sys.argv[2] if len(sys.argv) > 2 else "test"
        rule_content = sys.argv[3] if len(sys.argv) > 3 else "test rule"
        ok = store_pipeline_rule(rule_key, rule_content)
        print(f"Stored: {ok}")
    elif cmd == "context_job":
        job_id = sys.argv[2] if len(sys.argv) > 2 else ""
        print(json.dumps(get_context_for_job(job_id), indent=2))
    elif cmd == "context_lead":
        client = sys.argv[2] if len(sys.argv) > 2 else ""
        print(json.dumps(get_context_for_lead(client), indent=2))
    else:
        print(f"Unknown: {cmd}")
