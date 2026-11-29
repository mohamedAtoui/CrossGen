"""Per-run reservation accounting shared by concurrent stage calls."""
from contextvars import ContextVar
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class RunBudget:
    limit_usd: Decimal
    call_limit_usd: Decimal
    charged_or_reserved: Decimal = Decimal("0")
    calls: list[dict] = field(default_factory=list)
    blocked: bool = False

    def reserve(self) -> int:
        if self.limit_usd <= 0 or self.call_limit_usd <= 0:
            raise ValueError("budget limits must be positive")
        if self.charged_or_reserved + self.call_limit_usd > self.limit_usd:
            self.blocked = True
            raise RuntimeError("experiment cost ceiling exhausted")
        self.charged_or_reserved += self.call_limit_usd
        self.calls.append({"reserved_usd": str(self.call_limit_usd), "reported_cost_usd": None,
                           "input_tokens": None, "output_tokens": None})
        return len(self.calls) - 1

    def finish(self, index: int, payload: dict | None, seconds: float, failed: bool) -> None:
        record = self.calls[index]
        record.update(wall_seconds=seconds, failed=failed)
        if payload is None:
            return  # Unknown usage retains the complete reservation.
        usage = payload.get("usage", {})
        if isinstance(usage, dict):
            for key in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"):
                if key in usage:
                    record[key] = usage[key]
        cost = payload.get("total_cost_usd")
        if cost is not None:
            cost = Decimal(str(cost))
            if not cost.is_finite() or cost < 0:
                raise RuntimeError("invalid provider cost metadata")
            self.charged_or_reserved += cost - self.call_limit_usd
            record["reported_cost_usd"] = str(cost)
            if cost > self.call_limit_usd:
                self.blocked = True
                raise RuntimeError("provider reported cost above the per-call ceiling")


ACTIVE_BUDGET: ContextVar[RunBudget | None] = ContextVar("crossgen_budget", default=None)
