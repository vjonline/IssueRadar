import os

DEFAULT_REPOS = [
    "rapid7/metasploit-framework",
    "fortra/impacket",
    "SpecterOps/BloodHound",
    "mitmproxy/mitmproxy",
]

def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}

def repositories():
    raw = os.getenv("GITHUB_REPOS", "")
    return [item.strip() for item in raw.split(",") if item.strip()] or DEFAULT_REPOS
