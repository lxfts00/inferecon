"""验证模块 — Phase 2 骨架

验证推断结果的方法：
- DNS 查询验证子域名是否存在
- HTTP 探测定向验证服务端口
- Nmap 扫描验证开放端口
"""

from src.verify.verifier import InferenceVerifier, VerificationResult

__all__ = ["InferenceVerifier", "VerificationResult"]
