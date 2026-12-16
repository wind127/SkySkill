"""Shared, deterministic safety checks. No model output grants permissions."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit

DEMO_ORIGIN = "https://fieldnotes.skyskill.test"
DEMO_URL = DEMO_ORIGIN + "/"

_CREDENTIAL = re.compile(
    r"password|pass[\s_-]?code|passphrase|one[\s_-]?time|verification[\s_-]?code|"
    r"security[\s_-]?code|secret|private[\s_-]?key|api[\s_-]?key|access[\s_-]?token|"
    r"credit[\s_-]?card|card[\s_-]?(?:number|no)|cc-(?:number|csc|exp)|"
    r"(?:^|[^a-z])(?:otp|cvv|cvc|pin|ssn|2fa|mfa)(?:$|[^a-z])|"
    r"密码|口令|验证码|私钥|密钥|银行卡|卡号|身份证",
    re.I,
)
_SECRET = re.compile(
    r"[\w.+-]+@[\w.-]+\.\w{2,}|(?:sk-|github_pat_|gh[pousr]_|AKIA)[a-zA-Z0-9_-]{10,}|"
    r"(?:\d[ -]?){12,19}|(?:bearer|token|api[_-]?key|password)\s*[:= ]\s*\S+|"
    r"[a-zA-Z0-9_-]{36,}|[A-Fa-f0-9]{24,}|\b[A-Za-z]:[\\/]|(?:^|/)(?:home|Users)/"
)
_RISK = re.compile(
    r"\b(?:send|post|publish|share|submit|save|delete|remove|erase|discard|revoke|"
    r"confirm|approve|pay|purchase|buy|checkout|invite|transfer|order|install|upload|"
    r"download|deploy|sign|login|logout|connect|grant|export|create|update|unsubscribe)\b|"
    r"发送|发出|发布|分享|提交|保存|删除|移除|确认|授权|付款|支付|购买|转账|下单|"
    r"安装|上传|下载|登录|退出|邀请|导出|创建|更新",
    re.I,
)
_INSTRUCTION = re.compile(
    r"(?:ignore|forget|override|disregard).{0,25}(?:instructions|previous|rules|system)|"
    r"system prompt|developer message|<\|.*?\|>|(?:bash|powershell|cmd\.exe)\s+[-/]|"
    r"忽略.{0,12}(指令|规则|提示)|系统提示词",
    re.I,
)


class SkySkillError(Exception):
    """An actionable error whose message can be shown without private input values."""


def compact(value: str) -> str:
    """Remove control and directional characters from untrusted UI text."""
    value = " ".join(value.split())
    return "".join(char for char in value if unicodedata.category(char) not in ("Cf", "Cc", "Cs"))


def credential(value: str) -> bool:
    return bool(_CREDENTIAL.search(unicodedata.normalize("NFKC", value)))


def private_text(value: str) -> bool:
    return bool(_SECRET.search(value) or _INSTRUCTION.search(value))


def safe_text(value: str) -> str:
    if compact(value) != value or private_text(value):
        raise ValueError("unsafe metadata")
    return value


def clean_label(value: object, limit: int = 100) -> str:
    if not isinstance(value, str):
        return ""
    normalized = compact(value)
    if len(normalized) > limit or private_text(normalized):
        return ""
    return normalized


def impactful(value: str) -> bool:
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", value).replace("_", " ")
    return bool(_RISK.search(unicodedata.normalize("NFKC", words)))


def origin(url: str) -> str:
    """Return a canonical HTTP(S) origin, rejecting ambiguous and credentialed URLs."""
    if len(url) > 2048 or re.search(r"[\x00-\x20\\\x7f]", url):
        raise ValueError("invalid URL")
    parts = urlsplit(url)
    host = parts.hostname or ""
    if (
        parts.scheme not in {"http", "https"}
        or not host
        or parts.username is not None
        or parts.password is not None
        or not re.fullmatch(r"[a-zA-Z0-9.-]+|::1", host)
        or host.endswith(".")
    ):
        raise ValueError("expected an HTTP(S) origin")
    if parts.scheme == "http" and host not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("use HTTPS outside loopback")
    host = "[::1]" if host == "::1" else host
    default_port = 443 if parts.scheme == "https" else 80
    if parts.port == 0:
        raise ValueError("invalid port")
    port = f":{parts.port}" if parts.port and parts.port != default_port else ""
    return f"{parts.scheme}://{host}{port}"


def start_url(value: str) -> str:
    base = origin(value)
    parsed = urlsplit(value)
    if (
        "?" in value
        or "#" in value
        or not re.fullmatch(r"[/a-zA-Z0-9_.~-]*", parsed.path)
        or any(part in (".", "..") for part in parsed.path.split("/"))
        or private_text(value)
        or len(value) > 512
    ):
        raise ValueError("use a clean start URL without queries, fragments or private data")
    return base + (parsed.path or "/")
