from decimal import Decimal, InvalidOperation
from typing import Any

from app.agents.base import GeminiAgent


class WageAgent(GeminiAgent):
    def analyze(
        self, query: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        context = context or {}
        missing_amounts = [
            field
            for field in ("expected_amount", "received_amount")
            if context.get(field) is None
        ]
        calculation = self._calculate_discrepancy(context)
        if isinstance(calculation, dict) and calculation.get("ok") is False:
            return calculation

        prompt = self._prompt(
            "Analyze the worker's wage question and identify any possible "
            "discrepancy using only the supplied facts. Return keys: category, "
            "summary, possible_discrepancy, recommended_next_step, "
            "missing_information. If amounts are missing, list them as missing "
            "instead of estimating.",
            query,
            context,
        )
        result = self.generate_json(agent="wage", prompt=prompt)
        if result["ok"]:
            if missing_amounts:
                result["data"]["missing_information"] = missing_amounts
            else:
                result["data"].setdefault("missing_information", [])
            if calculation is not None:
                result["data"]["calculation"] = calculation
        return result

    @staticmethod
    def _calculate_discrepancy(
        context: dict[str, Any],
    ) -> dict[str, str] | dict[str, Any] | None:
        expected = context.get("expected_amount")
        received = context.get("received_amount")
        try:
            expected_amount = Decimal(str(expected)) if expected is not None else None
            received_amount = Decimal(str(received)) if received is not None else None
        except (InvalidOperation, ValueError):
            return GeminiAgent._error(
                "wage",
                "invalid_wage_amount",
                "expected_amount and received_amount must be valid numbers.",
            )

        if any(
            amount is not None and not amount.is_finite()
            for amount in (expected_amount, received_amount)
        ):
            return GeminiAgent._error(
                "wage",
                "invalid_wage_amount",
                "expected_amount and received_amount must be finite numbers.",
            )
        if any(
            amount is not None and amount < 0
            for amount in (expected_amount, received_amount)
        ):
            return GeminiAgent._error(
                "wage",
                "invalid_wage_amount",
                "expected_amount and received_amount must not be negative.",
            )
        if expected_amount is None or received_amount is None:
            return None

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
            "source": "worker_provided_amounts",
            "independently_verified": False,
        }
