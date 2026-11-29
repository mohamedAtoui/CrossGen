"""LLM client wrapping `claude -p` CLI subprocess calls."""

from __future__ import annotations

import asyncio
import json
import logging
import time

from .budget import ACTIVE_BUDGET

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-sonnet-4-6"


async def call_claude(
    prompt: str,
    *,
    model: str = DEFAULT_MODEL,
    system_prompt: str | None = None,
    timeout_seconds: float = 120,
) -> str:
    """Call Claude via the `claude -p` CLI and return the result text.

    Uses the Claude Code Max subscription — no API key needed.
    """
    cmd = [
        "claude", "-p", prompt,
        "--output-format", "json",
        "--no-session-persistence",
        "--max-turns", "1",
        "--model", model,
    ]
    budget = ACTIVE_BUDGET.get()
    reservation = budget.reserve() if budget is not None else None
    if budget is not None:
        cmd.extend(["--max-budget-usd", str(budget.call_limit_usd),
                    "--tools", "", "--strict-mcp-config", "--mcp-config", "{}"])
    if system_prompt:
        cmd.extend(["--system-prompt", system_prompt])

    logger.debug("Running: %s", " ".join(cmd[:6]) + "...")

    started = time.perf_counter()
    proc = None
    payload = None
    failed = True
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            proc.kill()
            await proc.communicate()
            raise
        if proc.returncode != 0:
            raise RuntimeError(f"claude -p failed (rc={proc.returncode}): {stderr.decode().strip()}")
        raw = stdout.decode().strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            failed = False
            return raw
        if isinstance(data, dict):
            payload = data
            if data.get("is_error"):
                raise RuntimeError("Claude returned an unsuccessful completion")
            if "result" in data:
                failed = False
                return data["result"]
        failed = False
        return raw
    finally:
        if budget is not None and reservation is not None:
            budget.finish(reservation, payload, time.perf_counter() - started, failed)


def _strip_code_fences(text: str) -> str:
    """Remove markdown code fences from a string, if present."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = [l for l in lines[1:] if not l.strip().startswith("```")]
        cleaned = "\n".join(lines)
    return cleaned


async def call_claude_json(
    prompt: str,
    *,
    model: str = DEFAULT_MODEL,
    system_prompt: str | None = None,
    max_retries: int = 2,
    validation_errors: list[str] | None = None,
) -> dict:
    """Call Claude and parse the response as JSON.

    The prompt should instruct Claude to respond with valid JSON.

    Parameters
    ----------
    prompt:
        The user prompt to send.
    model:
        Model identifier to use.
    system_prompt:
        Optional system prompt.
    max_retries:
        Number of retries on JSON parse or validation failure (default 2).
    validation_errors:
        Optional list of validation error strings from a previous attempt.
        When provided on the *first* call these are included in the prompt so
        the LLM can correct its output.
    """
    current_prompt = prompt

    # If the caller already knows about validation errors, include them
    # in the very first attempt so the model can fix them immediately.
    if validation_errors:
        error_block = "\n".join(f"- {e}" for e in validation_errors)
        current_prompt += (
            "\n\nThe previous response had validation errors — please fix them:\n"
            f"{error_block}"
            "\n\nIMPORTANT: Respond with ONLY valid JSON. No markdown, no explanation."
        )

    last_exception: Exception | None = None

    for attempt in range(1 + max_retries):
        text = await call_claude(
            current_prompt, model=model, system_prompt=system_prompt,
        )

        cleaned = _strip_code_fences(text)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            last_exception = exc
            if attempt < max_retries:
                logger.warning(
                    "JSON parse failed (attempt %d/%d): %s — retrying",
                    attempt + 1,
                    1 + max_retries,
                    exc,
                )
                # Append a stern JSON-only instruction for the retry
                current_prompt = (
                    prompt
                    + "\n\nIMPORTANT: Respond with ONLY valid JSON. "
                    "No markdown, no explanation."
                )

    # All retries exhausted
    raise last_exception  # type: ignore[misc]
