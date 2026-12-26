"""Scholarly and web connector contracts (Part 361).

Connectors build a request, enforce a per-connector token bucket, and parse the
provider's documented JSON/XML into `SourceRecord`s. Transport is injected: no
module import reaches the network, and a missing transport is a named error,
not an empty result.

Stdlib only. No placeholders.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from .source_registry import SourceRecord

Request = Callable[[str, str, Dict[str, str], bytes, float], bytes]


class ConnectorError(RuntimeError):
    """A connector could not complete a request."""


class TransportStatusError(RuntimeError):
    """The injected transport saw an HTTP status it wants the connector to see.

    A transport returns bytes on success; this exception is how a 429 or a 503
    reaches the retry policy without the connector parsing provider prose.
    """

    def __init__(self, status: int, retry_after: float = 0.0):
        super().__init__("HTTP %s" % status)
        self.status = int(status)
        self.retry_after = float(retry_after or 0.0)


class TokenBucket:
    def __init__(self, rate_per_second: float, capacity: float = 1.0):
        self.rate = max(0.0, float(rate_per_second))
        self.capacity = max(1.0, float(capacity))
        self.tokens = self.capacity
        self.updated = time.monotonic()

    def take(self, now: Optional[float] = None) -> bool:
        current = time.monotonic() if now is None else float(now)
        elapsed = max(0.0, current - self.updated)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.updated = current
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False


def _first(value, default=""):
    if isinstance(value, list):
        return value[0] if value else default
    return value if value is not None else default


@dataclass
class HttpConnector:
    name: str
    base_url: str
    rate_per_second: float = 1.0
    method: str = "GET"
    request: Optional[Request] = None
    headers: Optional[Dict[str, str]] = None
    excluded_domains: Optional[List[str]] = None
    requires_env: Optional[str] = None
    max_attempts: int = 3
    sleep: Optional[Callable[[float], None]] = None

    def __post_init__(self) -> None:
        self.bucket = TokenBucket(self.rate_per_second)

    def build_url(self, query: str) -> str:
        raise NotImplementedError

    def build_body(self, query: str) -> bytes:
        return b""

    def parse(self, payload: bytes) -> List[SourceRecord]:
        raise NotImplementedError

    def _host(self, url: str) -> str:
        return (urllib.parse.urlsplit(url).hostname or "").lower()

    def _check_policy(self, url: str) -> None:
        """Refuse an excluded domain before the request leaves the process."""
        host = self._host(url)
        for domain in self.excluded_domains or []:
            entry = str(domain).strip().lower()
            if entry and (host == entry or host.endswith("." + entry)):
                raise ConnectorError("%s: policy_blocked:%s" % (self.name, host))

    def _auth_headers(self) -> Dict[str, str]:
        """Resolve the key at call time; never persist it on the connector."""
        headers = dict(self.headers or {})
        if self.requires_env and not headers.get("Authorization"):
            key = os.environ.get(self.requires_env, "")
            if not key:
                raise ConnectorError(
                    "%s: key_unset:%s" % (self.name, self.requires_env))
            headers["Authorization"] = "Bearer %s" % key
        return headers

    def search(self, query: str) -> List[SourceRecord]:
        if not self.bucket.take():
            raise ConnectorError("%s: rate_limited" % self.name)
        url = self.build_url(query)
        self._check_policy(url)
        headers = self._auth_headers()
        if self.request is None:
            raise ConnectorError("%s: transport_not_configured" % self.name)
        body = self.build_body(query)
        wait = self.sleep or time.sleep
        last_status = None
        for attempt in range(max(1, int(self.max_attempts))):
            try:
                payload = self.request(url, self.method, dict(headers), body, 20.0)
                try:
                    return self.parse(payload)
                except ValueError as exc:
                    raise ConnectorError(
                        "%s: parse_failed: %s" % (self.name, exc)) from exc
            except TransportStatusError as exc:
                last_status = exc.status
                if exc.status not in (429, 503) or attempt + 1 >= self.max_attempts:
                    break
                wait(exc.retry_after or (0.5 * (2 ** attempt)))
        raise ConnectorError("%s: rate_limited:%s" % (self.name, last_status))


class EuropePMCConnector(HttpConnector):
    def __init__(self, request: Optional[Request] = None,
                 excluded_domains: Optional[List[str]] = None):
        super().__init__("europe_pmc",
                         "https://www.ebi.ac.uk/europepmc/webservices/rest",
                         rate_per_second=10.0, request=request,
                         excluded_domains=excluded_domains)

    def build_url(self, query: str) -> str:
        return self.base_url + "/search?" + urllib.parse.urlencode(
            {"query": query, "format": "json", "pageSize": 25})

    def parse(self, payload: bytes) -> List[SourceRecord]:
        data = json.loads(payload.decode("utf-8"))
        out = []
        for row in ((data.get("resultList") or {}).get("result") or []):
            rid = str(row.get("id") or row.get("pmid") or "")
            out.append(SourceRecord(
                id=rid, title=str(row.get("title") or ""),
                url="https://europepmc.org/article/%s" % rid,
                retrieved_by=self.name, retrieved_at=time.time(), verdict="ok",
                evidence_level=1 if row.get("pubType") else 0,
                abstract_only=bool(row.get("abstractText")),
                text=str(row.get("abstractText") or "")))
        return out


class OpenAlexConnector(HttpConnector):
    def __init__(self, request: Optional[Request] = None,
                 excluded_domains: Optional[List[str]] = None):
        super().__init__("openalex", "https://api.openalex.org",
                         rate_per_second=10.0, request=request,
                         excluded_domains=excluded_domains)

    def build_url(self, query: str) -> str:
        return self.base_url + "/works?" + urllib.parse.urlencode(
            {"search": query, "per-page": 25})

    def parse(self, payload: bytes) -> List[SourceRecord]:
        data = json.loads(payload.decode("utf-8"))
        out = []
        for row in data.get("results") or []:
            rid = str(row.get("id") or "").rsplit("/", 1)[-1]
            out.append(SourceRecord(
                id=rid, title=str(row.get("title") or ""),
                url=str(row.get("id") or ""), retrieved_by=self.name,
                retrieved_at=time.time(), verdict="ok",
                evidence_level=1 if row.get("type") == "article" else 0,
                text=str(row.get("abstract_inverted_index") or "")))
        return out


class CrossrefConnector(HttpConnector):
    def __init__(self, request: Optional[Request] = None,
                 excluded_domains: Optional[List[str]] = None):
        super().__init__("crossref", "https://api.crossref.org",
                         rate_per_second=2.0, request=request,
                         excluded_domains=excluded_domains)

    def build_url(self, query: str) -> str:
        return self.base_url + "/works?" + urllib.parse.urlencode(
            {"query": query, "rows": 25})

    def parse(self, payload: bytes) -> List[SourceRecord]:
        data = json.loads(payload.decode("utf-8"))
        out = []
        for row in ((data.get("message") or {}).get("items") or []):
            rid = str(row.get("DOI") or "")
            out.append(SourceRecord(
                id=rid, title=str(_first(row.get("title")) or ""),
                url=str(row.get("URL") or ""), retrieved_by=self.name,
                retrieved_at=time.time(), verdict="ok",
                evidence_level=1 if row.get("DOI") else 0,
                text=str(row.get("abstract") or "")))
        return out


class ClinicalTrialsConnector(HttpConnector):
    def __init__(self, request: Optional[Request] = None,
                 excluded_domains: Optional[List[str]] = None):
        super().__init__("clinical_trials",
                         "https://clinicaltrials.gov/api/v2",
                         rate_per_second=2.0, request=request,
                         excluded_domains=excluded_domains)

    def build_url(self, query: str) -> str:
        return self.base_url + "/studies?" + urllib.parse.urlencode(
            {"query.term": query, "pageSize": 25, "format": "json"})

    def parse(self, payload: bytes) -> List[SourceRecord]:
        data = json.loads(payload.decode("utf-8"))
        out = []
        for row in data.get("studies") or []:
            protocol = row.get("protocolSection") or {}
            ident = protocol.get("identificationModule") or {}
            rid = str(ident.get("nctId") or "")
            out.append(SourceRecord(
                id=rid, title=str(ident.get("briefTitle") or ""),
                url="https://clinicaltrials.gov/study/" + rid,
                retrieved_by=self.name, retrieved_at=time.time(), verdict="ok",
                evidence_level=1, text=str(ident.get("officialTitle") or "")))
        return out


class OpenFDAConnector(HttpConnector):
    def __init__(self, request: Optional[Request] = None,
                 excluded_domains: Optional[List[str]] = None):
        super().__init__("openfda", "https://api.fda.gov",
                         rate_per_second=4.0, request=request,
                         excluded_domains=excluded_domains)

    def build_url(self, query: str) -> str:
        return self.base_url + "/drug/event.json?" + urllib.parse.urlencode(
            {"search": query, "limit": 25})

    def parse(self, payload: bytes) -> List[SourceRecord]:
        data = json.loads(payload.decode("utf-8"))
        out = []
        for index, row in enumerate(data.get("results") or []):
            rid = str(row.get("safetyreportid") or "openfda-%d" % index)
            out.append(SourceRecord(
                id=rid, title="openFDA drug event %s" % rid,
                url="https://open.fda.gov/", retrieved_by=self.name,
                retrieved_at=time.time(), verdict="ok", evidence_level=1,
                text=str(row.get("patient") or "")))
        return out


class PubMedConnector(HttpConnector):
    def __init__(self, request: Optional[Request] = None,
                 email: str = "", tool: str = "peerforge",
                 excluded_domains: Optional[List[str]] = None):
        super().__init__("pubmed", "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
                         rate_per_second=3.0, request=request,
                         excluded_domains=excluded_domains)
        self.email = email
        self.tool = tool

    def build_url(self, query: str) -> str:
        params = {"db": "pubmed", "term": query, "retmode": "json",
                  "retmax": 25, "tool": self.tool}
        if self.email:
            params["email"] = self.email
        return self.base_url + "/esearch.fcgi?" + urllib.parse.urlencode(params)

    def parse(self, payload: bytes) -> List[SourceRecord]:
        data = json.loads(payload.decode("utf-8"))
        result = data.get("esearchresult") or {}
        out = []
        for pmid in result.get("idlist") or []:
            rid = str(pmid)
            out.append(SourceRecord(
                id="pmid:" + rid, title="PubMed %s" % rid,
                url="https://pubmed.ncbi.nlm.nih.gov/%s/" % rid,
                retrieved_by=self.name, retrieved_at=time.time(), verdict="ok",
                evidence_level=1, text=""))
        return out


class DeepSeekSearchConnector(HttpConnector):
    def __init__(self, request: Optional[Request] = None,
                 api_key: str = "", excluded_domains: Optional[List[str]] = None):
        headers = {"Authorization": "Bearer %s" % api_key} if api_key else {}
        super().__init__("deepseek_search",
                         "https://api.deepseek.com/v1/tools/search",
                         rate_per_second=10.0, method="POST",
                         request=request, headers=headers,
                         excluded_domains=excluded_domains,
                         requires_env="DEEPSEEK_API_KEY")

    def build_url(self, query: str) -> str:
        return self.base_url

    def build_body(self, query: str) -> bytes:
        return json.dumps({"query": query, "max_results": 25}).encode("utf-8")

    def parse(self, payload: bytes) -> List[SourceRecord]:
        data = json.loads(payload.decode("utf-8"))
        out = []
        for index, row in enumerate(data.get("results") or []):
            rid = str(row.get("url") or row.get("id") or "web-%d" % index)
            out.append(SourceRecord(
                id=rid, title=str(row.get("title") or ""),
                url=str(row.get("url") or ""), retrieved_by=self.name,
                retrieved_at=time.time(), verdict="ok",
                evidence_level=0, text=str(row.get("snippet") or "")))
        return out


def default_connectors(request: Optional[Request] = None,
                        pubmed_email: str = "",
                        excluded_domains: Optional[List[str]] = None
                        ) -> Dict[str, HttpConnector]:
    excluded = list(excluded_domains or [])
    connectors = [
        EuropePMCConnector(request, excluded),
        OpenAlexConnector(request, excluded), CrossrefConnector(request, excluded),
        ClinicalTrialsConnector(request, excluded),
        OpenFDAConnector(request, excluded),
        PubMedConnector(request, email=pubmed_email, excluded_domains=excluded),
    ]
    return {connector.name: connector.search for connector in connectors}


__all__ = [
    "ConnectorError", "TransportStatusError", "TokenBucket", "HttpConnector",
    "EuropePMCConnector", "OpenAlexConnector", "CrossrefConnector",
    "ClinicalTrialsConnector", "OpenFDAConnector", "PubMedConnector",
    "DeepSeekSearchConnector", "default_connectors",
]
