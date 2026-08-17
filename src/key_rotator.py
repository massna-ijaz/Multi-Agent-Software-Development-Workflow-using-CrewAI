"""
key_rotator.py — Automatic Groq API Key Rotation

Patches litellm.completion and litellm.acompletion so that when ANY
RateLimitError or TokenLimitError is raised, the system silently rotates
to the next API key and retries — zero downtime, fully transparent.

Usage (import before any CrewAI/litellm code):
    from src.key_rotator import KeyRotator
    KeyRotator.install()
"""

from __future__ import annotations

import os
import time
import asyncio
import logging

log = logging.getLogger(__name__)


class KeyRotator:
    """
    Singleton that manages a pool of Groq API keys and patches litellm
    completion calls to rotate automatically on rate-limit errors.
    """

    _keys: list[str] = []
    _current: int = 0
    _installed: bool = False

    # ── Public API ────────────────────────────────────────────────────────────

    @classmethod
    def load_keys(cls) -> None:
        """Read all GROQ_API_KEY* variables from the environment."""
        keys: list[str] = []

        # Primary key
        primary = os.getenv("GROQ_API_KEY", "")
        if primary:
            keys.append(primary)

        # Rotation keys 2-10
        for i in range(2, 11):
            k = os.getenv(f"GROQ_API_KEY_{i}", "")
            if k:
                keys.append(k)

        cls._keys = keys
        cls._current = 0
        print(f"[KeyRotator] Loaded {len(keys)} API key(s) for rotation.")

    @classmethod
    def current_key(cls) -> str:
        if not cls._keys:
            raise RuntimeError("KeyRotator: no API keys loaded. Call load_keys() first.")
        return cls._keys[cls._current]

    @classmethod
    def rotate(cls) -> str:
        """Advance to the next key and return it."""
        cls._current = (cls._current + 1) % len(cls._keys)
        key_num = cls._current + 1
        print(f"[KeyRotator] Rotating to API key #{key_num} ...")
        # Also update the environment variable so litellm picks it up
        os.environ["GROQ_API_KEY"] = cls.current_key()
        return cls.current_key()

    @classmethod
    def install(cls) -> None:
        """
        Monkey-patch litellm.completion and litellm.acompletion
        to auto-rotate on RateLimitError / TokenLimitError.
        Only installs once (idempotent).
        """
        if cls._installed:
            return

        cls.load_keys()

        import litellm
        from litellm import RateLimitError

        _orig_completion = litellm.completion
        _orig_acompletion = litellm.acompletion

        # ── Sync wrapper ──────────────────────────────────────────────────────
        def _rotating_completion(*args, **kwargs):
            attempts = len(cls._keys)
            for attempt in range(attempts):
                # Inject current key
                kwargs["api_key"] = cls.current_key()
                try:
                    return _orig_completion(*args, **kwargs)
                except RateLimitError as exc:
                    msg = str(exc)
                    is_token_limit = (
                        "tokens per minute" in msg.lower()
                        or "rate_limit_exceeded" in msg.lower()
                        or "request too large" in msg.lower()
                    )
                    if is_token_limit and attempt < attempts - 1:
                        next_key = cls.rotate()
                        print(f"[KeyRotator] RateLimit hit — switched to key #{cls._current + 1}")
                        time.sleep(0.5)  # tiny back-off
                        continue
                    raise  # re-raise if out of keys or different error
            raise RuntimeError("[KeyRotator] All API keys exhausted.")

        # ── Async wrapper ─────────────────────────────────────────────────────
        async def _rotating_acompletion(*args, **kwargs):
            attempts = len(cls._keys)
            for attempt in range(attempts):
                kwargs["api_key"] = cls.current_key()
                try:
                    return await _orig_acompletion(*args, **kwargs)
                except RateLimitError as exc:
                    msg = str(exc)
                    is_token_limit = (
                        "tokens per minute" in msg.lower()
                        or "rate_limit_exceeded" in msg.lower()
                        or "request too large" in msg.lower()
                    )
                    if is_token_limit and attempt < attempts - 1:
                        cls.rotate()
                        await asyncio.sleep(0.5)
                        continue
                    raise
            raise RuntimeError("[KeyRotator] All API keys exhausted.")

        litellm.completion = _rotating_completion
        litellm.acompletion = _rotating_acompletion
        cls._installed = True
        print("[KeyRotator] Installed — litellm calls will auto-rotate keys on rate limit.")
