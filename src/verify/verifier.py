"""推断验证器 — Phase 2 骨架

验证从推断引擎产出的目标是否真实存在。
当前提供基础实现：域名 DNS 查询、HTTP 探测。
后续可扩展：Nmap 扫描、SSH banner、SSL 证书验证等。
"""

from dataclasses import dataclass
from enum import Enum
import asyncio
import socket



class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    REFUTED = "refuted"
    UNKNOWN = "unknown"  # couldn't verify (timeout/network error/...)
    PENDING = "pending"


@dataclass
class VerificationResult:
    original_inference: dict
    method: str
    status: VerificationStatus
    evidence: str = ""
    response_data: dict | None = None
    error: str | None = None


class InferenceVerifier:
    """Verifies inference results by probing the target."""

    def __init__(self, timeout: float = 5.0):
        self.timeout = timeout

    async def verify_all(self, inferences: list[dict]) -> list[VerificationResult]:
        """Run verification for each suitable inference in parallel."""
        tasks = []
        for inf in inferences:
            method = self._pick_method(inf)
            if method:
                tasks.append(self._verify_one(inf, method))
        return await asyncio.gather(*tasks)

    def _pick_method(self, inference: dict) -> str | None:
        """Pick the appropriate verification method based on entity type."""
        etype = inference.get("entity_type", "")

        if etype == "subdomain":
            return "dns_lookup"
        elif etype == "service" and ":" in inference.get("name", ""):
            return "tcp_connect"
        elif etype == "technology":
            # Cannot directly verify a technology — skip
            return None
        return None

    async def _verify_one(self, inf: dict, method: str) -> VerificationResult:
        if method == "dns_lookup":
            return await self._verify_dns(inf)
        elif method == "tcp_connect":
            return await self._verify_tcp(inf)
        return VerificationResult(
            original_inference=inf,
            method=method,
            status=VerificationStatus.UNKNOWN,
            error="Unknown method",
        )

    async def _verify_dns(self, inf: dict) -> VerificationResult:
        """Verify a subdomain exists via DNS resolution."""
        hostname = inf.get("name", "")
        try:
            loop = asyncio.get_event_loop()
            await loop.getaddrinfo(hostname, None)
            return VerificationResult(
                original_inference=inf,
                method="dns_lookup",
                status=VerificationStatus.VERIFIED,
                evidence=f"DNS resolved: {hostname}",
            )
        except socket.gaierror:
            return VerificationResult(
                original_inference=inf,
                method="dns_lookup",
                status=VerificationStatus.REFUTED,
                evidence=f"DNS not found: {hostname}",
            )

    async def _verify_tcp(self, inf: dict) -> VerificationResult:
        """Verify a service by TCP connect to host:port."""
        name = inf.get("name", "")
        if ":" not in name:
            return VerificationResult(
                original_inference=inf,
                method="tcp_connect",
                status=VerificationStatus.UNKNOWN,
                error="No port in service name",
            )

        host, port_str = name.rsplit(":", 1)
        try:
            port = int(port_str)
        except ValueError:
            return VerificationResult(
                original_inference=inf,
                method="tcp_connect",
                status=VerificationStatus.UNKNOWN,
                error=f"Invalid port: {port_str}",
            )

        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=self.timeout,
            )
            writer.close()
            await writer.wait_closed()
            return VerificationResult(
                original_inference=inf,
                method="tcp_connect",
                status=VerificationStatus.VERIFIED,
                evidence=f"TCP connected: {host}:{port}",
            )
        except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
            return VerificationResult(
                original_inference=inf,
                method="tcp_connect",
                status=VerificationStatus.REFUTED,
                evidence=f"TCP failed: {host}:{port}",
            )
