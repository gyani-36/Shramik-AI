from decimal import Decimal, InvalidOperation
from typing import Any

from app.agents.base import GeminiAgent


class WageAgent(GeminiAgent):
    def analyze(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        context = context or {}
        calculation = self._calculate_discrepancy(context)
        if isinstance(calculation, dict) and calculation.get("ok") is False:
            return calculation

        prompt = self._prompt(
            "Analyze the worker's wage question and identify any possible "
            "discrepancy using only the supplied facts. Return keys: category, "
            "summary, possible_discrepancy, recommended_next_step. If amounts "
            "are missing, say so instead of estimating.",
            query,
            context,
        )
        result = self.generate_json(agent="wage", prompt=prompt)
        if result["ok"] and calculation is not None:
            result["data"]["calculation"] = calculation
        return result

    @staticmethod
    def _calculate_discrepancy(
        context: dict[str, Any],
    ) -> dict[str, str] | dict[str, Any] | None:
        expected = context.get("expected_amount")
        received = context.get("received_amount")
        if expected is None or received is None:
            return None

        try:
            expected_amount = Decimal(str(expected))
            received_amount = Decimal(str(received))
        except (InvalidOperation, ValueError):
            return GeminiAgent._error(
                "wage",
                "invalid_wage_amount",
                "expected_amount and received_amount must be valid numbers.",
            )

        if not expected_amount.is_finite() or not received_amount.is_finite():
            return GeminiAgent._error(
                "wage",
                "invalid_wage_amount",
                "expected_amount and received_amount must be finite numbers.",
            )

        difference = expected_amount - received_amount
        if difference > 0:
            status = "underpaid"
        elif difference < 0:
            status = "overpaid"
        else:
            status = "matched"
        return {
            "expected_amount": str(expected_amount),
            "received_amount": str(received_amount),
            "difference": str(difference),
            "currency": str(context.get("currency", "INR")),
            "status": status,
        }
