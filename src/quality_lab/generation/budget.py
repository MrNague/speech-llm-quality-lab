"""Hard spending cap, shared by every run on this computer.

Before a call, its highest possible cost is written to the ledger. After the
call, the real cost replaces it. A crash or a timeout therefore leaves the
highest cost in the ledger: the total can be too high, never too low.
"""
import json
import os
import uuid

VAT = 1.19  # German VAT, added to the provider's prices
OVERHEAD_TOKENS = 1000  # tokens the provider adds, for example for the JSON schema


class BudgetExceeded(Exception):
    pass


def cost_eur(usd_per_mtok, input_tokens, output_tokens):
    """One dollar is counted as one euro, which overestimates while the euro is stronger."""
    return (input_tokens * usd_per_mtok[0] + output_tokens * usd_per_mtok[1]) / 1e6 * VAT


def highest_cost(llm, *texts):
    # A token is at least one byte, so the byte count is never below the token count.
    size = sum(len(text.encode("utf-8")) for text in texts)
    return cost_eur(llm.usd_per_mtok, size + OVERHEAD_TOKENS, llm.max_tokens)


class Budget:
    def __init__(self, path, cap_eur):
        self.path, self.cap = path, cap_eur

    def spent(self):
        """A damaged ledger raises ValueError: without a known total, no call is made."""
        if not self.path.exists():
            return 0.0
        entries = {}
        for line in self.path.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            amount = entry["eur"]
            if not isinstance(amount, (int, float)) or not 0 <= amount < float("inf"):
                raise ValueError("Damaged spending ledger")
            entries[entry["id"]] = amount
        return sum(entries.values())

    def reserve(self, eur):
        spent = self.spent()
        if eur > 0 and spent + eur > self.cap:  # a free call is always possible
            raise BudgetExceeded
        key = str(uuid.uuid4())
        self._write(key, eur)
        return key

    def settle(self, key, eur):
        self._write(key, eur)

    def _write(self, key, eur):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as ledger:
            ledger.write(json.dumps({"id": key, "eur": eur}) + "\n")
            ledger.flush()
            os.fsync(ledger.fileno())
