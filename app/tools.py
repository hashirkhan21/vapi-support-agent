"""The agent's tools. One definition serves three places:

1. the Vapi webhook (app.server) runs them when the assistant calls a tool,
2. scripts/build_assistant.py turns TOOL_SPECS into Vapi tool configs,
3. the eval runner exposes the same specs to the model under test.

Every result is a short sentence the assistant can read out loud.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from typing import Any

from app import data

_ticket_counter = itertools.count(5001)


def normalize_order_id(raw: str) -> str:
    """Callers say "M C ten forty two" or "mc1042"; the transcriber returns odd forms."""
    text = str(raw or "").upper()
    digits = "".join(re.findall(r"\d", text))
    if not digits:
        return ""
    return f"MC-{digits.zfill(4)}"


def lookup_order(order_id: str, zip_code: str = "") -> str:
    oid = normalize_order_id(order_id)
    order = data.ORDERS.get(oid)
    if not order:
        return f"No order found for {oid or 'that number'}. Ask the caller to repeat the order number, it starts with MC."
    if zip_code and str(zip_code).strip() != order["zip"]:
        return "That ZIP code does not match the order. Ask the caller to confirm the ZIP code; do not share order details yet."
    items = ", ".join(order["items"])
    if order["status"] == "shipped":
        return f"Order {oid} ({items}) shipped with {order['carrier']} and should arrive {order['eta']}."
    if order["status"] == "processing":
        return f"Order {oid} ({items}) is being packed and should ship soon, arriving around {order['eta']}."
    delivered = order["delivered_on"].strftime("%B %-d")
    return f"Order {oid} ({items}) was delivered on {delivered}."


def start_return(order_id: str, reason: str = "") -> str:
    oid = normalize_order_id(order_id)
    order = data.ORDERS.get(oid)
    if not order:
        return f"No order found for {oid or 'that number'}. Ask for the order number again."
    if order["status"] != "delivered":
        return f"Order {oid} has not been delivered yet, so it cannot be returned. Offer to help once it arrives."
    age = (data.TODAY - order["delivered_on"]).days
    if age > data.RETURN_WINDOW_DAYS:
        return (
            f"Order {oid} was delivered {age} days ago, outside the {data.RETURN_WINDOW_DAYS}-day return window. "
            "Do not promise a refund. Offer to transfer the caller to a person who can review exceptions."
        )
    return f"Return started for order {oid}. A free return label is on its way to the caller's email. The refund goes back to the original payment once the item arrives."


def get_policy(topic: str) -> str:
    key = str(topic or "").strip().lower()
    aliases = {"return": "returns", "refund": "returns", "delivery": "shipping", "open": "hours", "damage": "damaged", "broken": "damaged"}
    for word, target in aliases.items():
        if word in key:
            key = target
            break
    return data.POLICIES.get(key, "No policy on that topic. Offer to create a ticket or transfer to a person.")


def create_ticket(summary: str, order_id: str = "", callback_number: str = "") -> str:
    number = next(_ticket_counter)
    oid = normalize_order_id(order_id) if order_id else ""
    ref = f" for order {oid}" if oid else ""
    return f"Ticket T-{number} created{ref}. The team replies within one business day."


HANDLERS: dict[str, Callable[..., str]] = {
    "lookup_order": lookup_order,
    "start_return": start_return,
    "get_policy": get_policy,
    "create_ticket": create_ticket,
}

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "lookup_order",
        "description": "Look up an order's status and delivery date. Ask for the order number (starts with MC) and the ZIP code first.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order number, e.g. MC-1042"},
                "zip_code": {"type": "string", "description": "Billing ZIP code to confirm identity"},
            },
            "required": ["order_id", "zip_code"],
        },
    },
    {
        "name": "start_return",
        "description": "Start a return for a delivered order. Only call after the caller confirms they want to return it.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "get_policy",
        "description": "Read a store policy: returns, shipping, hours or damaged.",
        "parameters": {
            "type": "object",
            "properties": {"topic": {"type": "string", "enum": ["returns", "shipping", "hours", "damaged"]}},
            "required": ["topic"],
        },
    },
    {
        "name": "create_ticket",
        "description": "Create a support ticket for something that needs follow-up, such as a damaged item.",
        "parameters": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "order_id": {"type": "string"},
                "callback_number": {"type": "string"},
            },
            "required": ["summary"],
        },
    },
]

# Vapi's built-in transfer tool. Vapi handles it itself (no webhook call);
# the eval runner exposes it to the model so handoffs can be scored.
TRANSFER_SPEC: dict[str, Any] = {
    "name": "transferCall",
    "description": "Transfer the caller to a human agent. Use for billing disputes, angry callers, exceptions to policy, or when the caller asks for a person.",
    "parameters": {
        "type": "object",
        "properties": {
            "destination": {"type": "string", "enum": ["support_team"]},
            "summary": {"type": "string", "description": "One sentence for the human agent: who is calling and why"},
        },
        "required": ["destination", "summary"],
    },
}


def run_tool(name: str, arguments: dict[str, Any] | None) -> str:
    handler = HANDLERS.get(name)
    if handler is None:
        return f"Unknown tool {name}."
    args = arguments or {}
    allowed = TOOL_SPEC_PARAMS.get(name, set())
    clean = {k: v for k, v in args.items() if k in allowed}
    try:
        return handler(**clean)
    except TypeError:
        return f"Missing details for {name}. Ask the caller for them."


TOOL_SPEC_PARAMS = {spec["name"]: set(spec["parameters"]["properties"]) for spec in TOOL_SPECS}
