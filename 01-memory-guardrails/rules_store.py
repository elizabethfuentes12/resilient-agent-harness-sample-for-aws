"""
DynamoDB-backed guardrail rules — change what's allowed WITHOUT redeploying the container.

The guardrail's editable values (valid loyalty tiers, room types, price range) live in a
DynamoDB table instead of in code. Edit a row and the next invocation picks it up. This module
reads those rules, caches them with a short TTL (so we don't hit DynamoDB on every single
validation), and degrades gracefully if DynamoDB is briefly unavailable.

Failure mode (fail-open WITH cache, chosen for availability):
  1. Serve from the in-memory cache while it is fresh (within TTL).
  2. On a cache miss, read DynamoDB.
  3. If DynamoDB read fails, fall back to the last cached rules if we have any.
  4. If we have never successfully read (no cache), fall back to the code DEFAULT_RULES.
So the guardrail NEVER fully disables: the worst case uses the code defaults, not "allow all".
The one honest caveat: if you REMOVED a value in DynamoDB and DynamoDB then fails before we
cached it, the defaults would still accept that value. We log when defaults are used.

Table shape (PK = schema_name):
  { "schema_name": "booking",
    "cabin_classes": ["economy","premium_economy","business","first"],
    "price_min": 0, "price_max": 20000, "fare_tolerance": 0.35 }
"""

import logging
import os
import time

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from guardrail import DEFAULT_RULES, build_schema

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = int(os.environ.get("RULES_CACHE_TTL", "30"))


class GuardrailRulesStore:
    """Reads guardrail rules from DynamoDB with TTL caching and safe fallback.

    Pass `now` a monotonic clock (defaults to time.monotonic) so the cache TTL is testable.
    """

    def __init__(self, table_name: str, schema_name: str = "booking", region: str | None = None,
                 ttl_seconds: int = CACHE_TTL_SECONDS):
        self.table_name = table_name
        self.schema_name = schema_name
        self.ttl_seconds = ttl_seconds
        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)
        self._cached_rules: dict | None = None
        self._cached_at: float = 0.0

    def _read_dynamodb(self) -> dict:
        resp = self._table.get_item(Key={"schema_name": self.schema_name})
        item = resp.get("Item")
        if not item:
            raise KeyError(f"No rules row for schema_name='{self.schema_name}' in {self.table_name}")
        # DynamoDB numbers come back as Decimal; coerce the numeric bounds to float.
        return {
            "cabin_classes": [str(t) for t in item.get("cabin_classes", DEFAULT_RULES["cabin_classes"])],
            "price_min": float(item.get("price_min", DEFAULT_RULES["price_min"])),
            "price_max": float(item.get("price_max", DEFAULT_RULES["price_max"])),
            "fare_tolerance": float(item.get("fare_tolerance", DEFAULT_RULES["fare_tolerance"])),
        }

    def get_rules(self) -> dict:
        """Return current rules: fresh cache -> DynamoDB -> stale cache -> code defaults."""
        now = time.monotonic()
        if self._cached_rules is not None and (now - self._cached_at) < self.ttl_seconds:
            return self._cached_rules
        try:
            rules = self._read_dynamodb()
            self._cached_rules = rules
            self._cached_at = now
            return rules
        except (ClientError, BotoCoreError, KeyError) as e:
            if self._cached_rules is not None:
                logger.warning("Rules read failed (%s); serving last cached rules.", e)
                return self._cached_rules
            logger.warning("Rules read failed (%s) and no cache; using code DEFAULT_RULES.", e)
            return DEFAULT_RULES

    def get_schema(self) -> dict:
        """Return the effective schema (structure + current rules) for the guardrail hook."""
        return build_schema(self.get_rules())


def seed_rules(table_name: str, schema_name: str = "booking", region: str | None = None,
               rules: dict | None = None) -> None:
    """Write the initial rules row. Used by the notebook to provision the table's contents."""
    table = boto3.resource("dynamodb", region_name=region).Table(table_name)
    rules = rules or DEFAULT_RULES
    table.put_item(Item={"schema_name": schema_name, **rules})
