from app import tools


def test_normalize_order_id_handles_spoken_forms():
    assert tools.normalize_order_id("M C ten forty two") == ""  # words, no digits: ask again
    assert tools.normalize_order_id("mc 1042") == "MC-1042"
    assert tools.normalize_order_id("MC-0988") == "MC-0988"
    assert tools.normalize_order_id("988") == "MC-0988"


def test_lookup_order_needs_matching_zip_before_details():
    wrong = tools.lookup_order("MC-1042", "12345")
    assert "does not match" in wrong
    assert "December 29" not in wrong and "UPS" not in wrong
    right = tools.lookup_order("mc1042", "89101")
    assert "UPS" in right and "December 29" in right


def test_lookup_unknown_order():
    assert "No order found" in tools.lookup_order("MC-9999", "89101")


def test_return_window():
    assert "Return started" in tools.start_return("MC-0988")
    outside = tools.start_return("MC-0871")
    assert "outside" in outside and "Do not promise a refund" in outside
    assert "not been delivered" in tools.start_return("MC-1042")


def test_policy_aliases():
    assert "3 to 6" in tools.get_policy("delivery")
    assert "30 days" in tools.get_policy("refund")
    assert "No policy" in tools.get_policy("warranty")


def test_run_tool_drops_unknown_args_and_reports_missing():
    assert "UPS" in tools.run_tool("lookup_order", {"order_id": "MC-1042", "zip_code": "89101", "extra": 1})
    assert "Missing details" in tools.run_tool("lookup_order", {})
    assert "Unknown tool" in tools.run_tool("delete_everything", {})


def test_specs_match_handlers():
    assert {s["name"] for s in tools.TOOL_SPECS} == set(tools.HANDLERS)
