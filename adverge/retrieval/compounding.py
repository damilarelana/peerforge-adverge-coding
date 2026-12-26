"""Compounding research layer (Part 361).

Observatory: append-only research outcome records and adapter patterns.
BlindSpotAtlas: persistent failure regions with deterministic embeddings.
MageroCycle: blind -> observe -> informed, applied to the next session only.

Stdlib only. No network, no NumPy, no placeholders.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional

DISTANCE_THRESHOLD = 0.3


class ResearchObservatory:
    def __init__(self, data_dir: Path, min_samples: int = 5):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.min_samples = max(1, int(min_samples))

    def collect(self, session: Dict) -> str:
        record = {
            "session_id": str(session.get("task_id", ""))[:64],
            "timestamp": time.time(),
            "adapters": self._adapters(session),
            "grounding": self._grounding(session),
            "refutation": self._refutation(session),
        }
        path = self.data_dir / ("%d-%d.json" % (int(time.time() * 1000),
                                                os.getpid()))
        counter = 1
        while path.exists():
            path = self.data_dir / ("%d-%d-%d.json" % (
                int(time.time() * 1000), os.getpid(), counter))
            counter += 1
        path.write_text(json.dumps(record, indent=2, sort_keys=True),
                        encoding="utf-8")
        return str(path)

    def _adapters(self, session: Dict) -> List[Dict]:
        out: List[Dict] = []
        for sub in session.get("sub_questions", []):
            for round_row in sub.get("rounds", []):
                for record in round_row.get("records", []):
                    out.append({
                        "adapter": record.get("retrieved_by", "unknown"),
                        "verdict": record.get("verdict", "unknown"),
                        "evidence_level": record.get("evidence_level", 0),
                    })
        return out

    def _grounding(self, session: Dict) -> List[Dict]:
        counts: Dict[str, int] = {}
        for sub in session.get("sub_questions", []):
            for claim in sub.get("claims", []):
                tier = claim.get("tier", "unverified")
                counts[tier] = counts.get(tier, 0) + 1
        return [{"tier": key, "count": value}
                for key, value in sorted(counts.items())]

    def _refutation(self, session: Dict) -> List[Dict]:
        out: List[Dict] = []
        for sub in session.get("sub_questions", []):
            for round_row in sub.get("rounds", []):
                if round_row.get("round") != 3:
                    continue
                contradicted = sum(
                    1 for record in round_row.get("records", [])
                    if record.get("verdict") == "ok" and record.get("contradicts")
                )
                out.append({"round": 3, "contradicting_hits": contradicted})
        return out

    def patterns_for(self, k: int = 3) -> List[Dict]:
        files = sorted(self.data_dir.glob("*.json"))
        if len(files) < self.min_samples:
            return []
        stats: Dict[str, Dict[str, int]] = {}
        for path in files:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for adapter in record.get("adapters", []):
                if adapter.get("verdict") != "ok":
                    continue
                name = str(adapter.get("adapter", "unknown"))
                row = stats.setdefault(name, {"count": 0, "hq": 0})
                row["count"] += 1
                if adapter.get("evidence_level") in (1, 2):
                    row["hq"] += 1
        ranked = sorted(stats.items(),
                        key=lambda item: (-item[1]["count"], -item[1]["hq"],
                                          item[0]))
        return [{"adapter": name, **row} for name, row in ranked[:max(0, int(k))]
                if row["count"] >= self.min_samples]


class BlindSpotAtlas:
    def __init__(self, data_dir: Path, min_confidence: float = 0.5,
                 warn_count: int = 3, refuse_count: int = 5,
                 refuse_enabled: bool = False):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.min_confidence = float(min_confidence)
        self.warn_count = int(warn_count)
        self.refuse_count = int(refuse_count)
        self.refuse_enabled = bool(refuse_enabled)

    @staticmethod
    def _embed_python(text: str) -> List[float]:
        blocks = []
        seed = str(text).encode("utf-8")
        for index in range(4):
            blocks.append(hashlib.sha256(seed + bytes([index])).digest())
        raw = b"".join(blocks)[:128]
        return [byte / 255.0 for byte in raw]

    def log_failure(self, question: str, failure_type: str,
                    details: Dict) -> str:
        embedding = self._embed(question)
        digest = hashlib.sha256(
            ("%s|%s" % (failure_type, embedding[:8])).encode("utf-8")
        ).hexdigest()[:12]
        region_id = "REG-" + digest
        path = self.data_dir / (region_id + ".json")
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
            data["count"] = int(data.get("count", 0)) + 1
            data["last_seen"] = time.time()
            data["sample_details"] = (
                list(data.get("sample_details", [])) + [details])[-5:]
        else:
            data = {
                "region_id": region_id,
                "question": str(question)[:200],
                "failure_type": failure_type,
                "embedding": embedding,
                "count": 1,
                "first_seen": time.time(),
                "last_seen": time.time(),
                "sample_details": [details],
            }
        path.write_text(json.dumps(data, indent=2, sort_keys=True),
                        encoding="utf-8")
        return region_id

    @staticmethod
    def _embed(text: str) -> List[float]:
        """One 128-dim vector. The same SHA-256 expansion, computed natively when built."""
        from adverge.native import embed as _native_embed

        native = _native_embed.embed_text(text)
        if native is not None:
            return native
        return BlindSpotAtlas._embed_python(text)

    def query(self, question: str) -> Optional[List[Dict]]:
        embedding = self._embed(question)
        hits: List[Dict] = []
        for path in self.data_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            center = data.get("embedding")
            if not isinstance(center, list) or len(center) != len(embedding):
                continue
            distance = sum((a - b) ** 2 for a, b in zip(embedding, center)) ** 0.5
            if distance < DISTANCE_THRESHOLD:
                hits.append({**data, "distance": distance,
                             "confidence": max(0.0, 1.0 - distance)})
        if not hits:
            return None
        hits.sort(key=lambda row: row["distance"])
        return hits

    def decision(self, question: str) -> Dict:
        hits = self.query(question) or []
        if not hits:
            return {"state": "clear", "count": 0, "confidence": 0.0}
        count = max(int(row.get("count", 1)) for row in hits)
        confidence = max(float(row.get("confidence", 0.0)) for row in hits)
        if (self.refuse_enabled and count >= self.refuse_count
                and confidence >= self.min_confidence):
            return {"state": "refused", "count": count,
                    "confidence": confidence,
                    "reason": "blind_spot"}
        if count >= self.warn_count and confidence >= self.min_confidence:
            return {"state": "warn", "count": count,
                    "confidence": confidence}
        return {"state": "clear", "count": count, "confidence": confidence}


class MageroCycle:
    PHASES = ("blind", "observe", "informed")

    def __init__(self, state_path: Path, cycle_length: int = 10,
                 observatory: Optional[ResearchObservatory] = None,
                 atlas: Optional[BlindSpotAtlas] = None):
        self.state_path = Path(state_path)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.cycle_length = max(1, int(cycle_length))
        self.observatory = observatory
        self.atlas = atlas
        self.degraded = observatory is None or atlas is None

    def _load(self) -> Dict:
        if not self.state_path.exists():
            return {"sessions_since_rotate": 0, "phase": "blind"}
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"sessions_since_rotate": 0, "phase": "blind"}
        if data.get("phase") not in self.PHASES:
            return {"sessions_since_rotate": 0, "phase": "blind"}
        return data

    def _save(self, state: Dict) -> None:
        fd, temporary = tempfile.mkstemp(dir=str(self.state_path.parent),
                                         prefix=".magero-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(state, handle, indent=2, sort_keys=True)
            os.replace(temporary, self.state_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def current_phase(self) -> str:
        if self.degraded:
            return "informed"
        return self._load().get("phase", "blind")

    def rotate(self) -> Dict:
        """Advance one phase now; the change applies to the next session."""
        state = self._load()
        index = self.PHASES.index(state.get("phase", "blind"))
        state["phase"] = self.PHASES[(index + 1) % len(self.PHASES)]
        state["sessions_since_rotate"] = 0
        self._save(state)
        return {"phase": state["phase"], "sessions_since_rotate": 0}

    def record_session(self, session: Dict) -> Dict:
        if self.degraded:
            return {"phase": "informed", "sessions_since_rotate": 0,
                    "degraded": True, "observatory": "absent", "atlas": "absent"}
        state = self._load()
        # Compounding is an observer of the run, never a gate on it: a disk
        # error is reported to the caller as `failed`, and the run continues.
        observatory_status = "skipped"
        atlas_status = "skipped"
        if state.get("phase") == "observe" and self.observatory is not None:
            try:
                self.observatory.collect(session)
                observatory_status = "recorded"
            except OSError as exc:
                observatory_status = "failed:%s" % type(exc).__name__
        if state.get("phase") == "observe" and self.atlas is not None and \
                session.get("status") in ("halted", "failed"):
            try:
                self.atlas.log_failure(
                    question=str(session.get("question", "")),
                    failure_type=str(session.get("halted_reason")
                                     or "verification_failed"),
                    details={"phase": session.get("phase")},
                )
                atlas_status = "recorded"
            except OSError as exc:
                atlas_status = "failed:%s" % type(exc).__name__
        state["sessions_since_rotate"] = int(
            state.get("sessions_since_rotate", 0)) + 1
        if state["sessions_since_rotate"] >= self.cycle_length:
            index = self.PHASES.index(state.get("phase", "blind"))
            state["phase"] = self.PHASES[(index + 1) % len(self.PHASES)]
            state["sessions_since_rotate"] = 0
        self._save(state)
        return {"phase": state["phase"],
                "sessions_since_rotate": state["sessions_since_rotate"],
                "degraded": False,
                "observatory": observatory_status,
                "atlas": atlas_status}


__all__ = ["DISTANCE_THRESHOLD", "ResearchObservatory", "BlindSpotAtlas",
           "MageroCycle"]
