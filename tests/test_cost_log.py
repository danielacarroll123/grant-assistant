"""Tests for cost_log.py (no network, log goes to a temp folder)."""
import json

import pytest

import cost_log as cl

H = "claude-haiku-5-5"


def test_haiku_price_below_threshold():
    # 10,000 in * $0.10 + 2,000 out * $0.50 per million
    assert cl.cost_usd(H, 10_000, 2_000) == pytest.approx(0.001 + 0.001)


def test_haiku_threshold_is_inclusive_at_100k():
    assert cl.cost_usd(H, 100_000, 0) == pytest.approx(0.01)
    # one token over: the whole prompt AND the output use the higher rate
    assert cl.cost_usd(H, 100_001, 1_000) == pytest.approx(100_001 * 0.5 / 1e6 + 1_000 * 2.5 / 1e6)


def test_cache_tokens_count_towards_the_tier():
    # 60K fresh + 50K cache read = 110K prompt: higher tier for everything
    got = cl.cost_usd(H, 60_000, 0, cache_read_tokens=50_000)
    assert got == pytest.approx(110_000 * 0.5 / 1e6)


def test_sonnet_has_no_tier():
    assert cl.cost_usd("claude-sonnet-5-5", 1_000_000, 0) == pytest.approx(2.0)


def test_unknown_model_is_a_clear_error():
    with pytest.raises(cl.CostLogError, match="No price known"):
        cl.cost_usd("claude-mystery", 1, 1)


def test_guard_refuses_over_50k_and_allows_at_limit():
    cl.check_input_size(50_000)
    with pytest.raises(cl.CostLogError, match="too large to send"):
        cl.check_input_size(50_001)


def test_estimate_is_pessimistic():
    text = "a" * 3_000
    assert cl.estimate_tokens(text) >= 1_000


def test_log_and_summary(tmp_path):
    p = tmp_path / "log.jsonl"
    r1 = cl.log_run("ranking", H, 10_000, 2_000, n_calls=20, seconds=3.2, path=p)
    r2 = cl.log_run("ranking", H, 10_000, 2_000, n_calls=20, cached=True, path=p)
    assert r1.cost_usd == pytest.approx(0.002) and not r1.cached
    assert r2.cached and "From cache" in r2.line()
    s = cl.summary(p)
    assert s["runs"] == 2 and s["billed_runs"] == 1
    assert s["billed_usd"] == pytest.approx(0.002)  # the cached run adds nothing
    assert s["input_tokens"] == 10_000


def test_corrupt_log_lines_are_skipped(tmp_path):
    p = tmp_path / "log.jsonl"
    cl.log_run("ranking", H, 1_000, 100, path=p)
    with p.open("a") as f:
        f.write("{not json\n[]\n" + json.dumps({"no": "cost"}) + "\n")
    assert cl.summary(p)["runs"] == 1


def test_missing_log_is_empty(tmp_path):
    assert cl.summary(tmp_path / "nope.jsonl")["runs"] == 0


def test_log_never_contains_text_fields(tmp_path):
    p = tmp_path / "log.jsonl"
    cl.log_run("ranking", H, 1, 1, path=p)
    keys = set(json.loads(p.read_text()))
    assert keys == {"time", "step", "model", "input_tokens", "output_tokens", "cost_usd",
                    "billed_usd", "n_calls", "cached", "seconds", "prices_verified_on"}


def test_unwritable_log_does_not_crash(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    r = cl.log_run("ranking", H, 1_000, 100, path=blocker / "sub" / "log.jsonl")
    assert r.cost_usd > 0


def test_every_priced_model_has_request_settings_and_no_sampling_params():
    for model in cl.PRICES:
        s = cl.request_settings(model)
        assert "temperature" not in s and "top_p" not in s and "top_k" not in s
    assert cl.request_settings("claude-haiku-5-5")["thinking"] == {"type": "disabled"}
    assert cl.request_settings("claude-sonnet-5-5")["thinking"] == {"type": "between_tools"}  # "disabled" is a 400 there


def test_unknown_model_settings_error_and_copy_is_fresh():
    with pytest.raises(cl.CostLogError):
        cl.request_settings("claude-mystery")
    cl.request_settings("claude-haiku-5-5")["thinking"]["type"] = "x"
    assert cl.request_settings("claude-haiku-5-5")["thinking"]["type"] == "disabled"


def test_default_model_and_ai_model_override(monkeypatch):
    monkeypatch.delenv("AI_MODEL", raising=False)
    assert cl.current_model() == cl.DEFAULT_MODEL == "claude-haiku-5-5"
    monkeypatch.setenv("AI_MODEL", "claude-sonnet-5-5")
    assert cl.current_model() == "claude-sonnet-5-5"
    monkeypatch.setenv("AI_MODEL", "  ")
    assert cl.current_model() == cl.DEFAULT_MODEL
    monkeypatch.setenv("AI_MODEL", "claude-opus-9")
    with pytest.raises(cl.CostLogError, match="not supported"):
        cl.current_model()


# ---- spending limits ---------------------------------------------------------------------------

def test_running_total_counts_billed_runs_only_and_survives_an_unwritable_log(tmp_path):
    p = tmp_path / "log.jsonl"
    assert cl.total_spent(p) == 0
    cl.log_run("ranking", H, 10_000, 2_000, path=p)
    cl.log_run("ranking", H, 10_000, 2_000, cached=True, path=p)
    assert cl.total_spent(p) == pytest.approx(0.002)
    blocked = tmp_path / "file"
    blocked.write_text("x")
    bad = blocked / "sub" / "log.jsonl"
    cl.log_run("ranking", H, 10_000, 2_000, path=bad)
    cl.log_run("ranking", H, 10_000, 2_000, path=bad)
    assert cl.total_spent(bad) == pytest.approx(0.004)        # still counted although nothing could be written


def test_total_starts_from_the_existing_log_file(tmp_path):
    p = tmp_path / "log.jsonl"
    p.write_text(json.dumps({"billed_usd": 1.5, "cached": False}) + "\n")
    assert cl.total_spent(p) == pytest.approx(1.5)
    cl.log_run("ranking", H, 10_000, 2_000, path=p)
    assert cl.total_spent(p) == pytest.approx(1.502)           # not counted twice


def test_budget_blocks_on_total_with_a_clear_message(tmp_path):
    p = tmp_path / "log.jsonl"
    cl.log_run("ranking", H, 100_000, 2_000_000, path=p)      # $0.01 + $1.00 = $1.01 (prompt up to 100K: low tier)
    b = cl.Budget(total_limit=1.012, log_path=p)
    with pytest.raises(cl.BudgetError, match=r"total AI spending limit.*\$1\.01 used of \$1\.01"):
        b.check(H, 20_000, 8_000)                              # worst case about $0.006 pushes it over
    cl.Budget(total_limit=5.0, log_path=p).check(H, 20_000, 8_000)


def test_budget_blocks_on_session_and_record_counts_billed_only(tmp_path):
    b = cl.Budget(session_limit=0.01, log_path=tmp_path / "l.jsonl")
    b.check(H, 20_000, 8_000)
    b.record(cl.RunCost(H, 1, 1, 0.006, cached=False))
    b.record(cl.RunCost(H, 1, 1, 9.0, cached=True))            # cache hits are free
    assert b.session_spent == pytest.approx(0.006)
    with pytest.raises(cl.BudgetError, match="session's AI spending limit"):
        b.check(H, 20_000, 8_000)


def test_no_limits_means_no_check(tmp_path):
    cl.Budget(log_path=tmp_path / "l").check(H, 10**9, 10**9)


def test_budget_error_is_a_cost_log_error():
    assert issubclass(cl.BudgetError, cl.CostLogError)


# ---- cost summary per step ---------------------------------------------------------------------------

def test_by_step_aggregates_billed_runs_and_averages(tmp_path):
    p = tmp_path / "log.jsonl"
    cl.log_run("ranking", H, 5_000, 3_000, path=p)
    cl.log_run("ranking", H, 7_000, 4_000, path=p)
    cl.log_run("ranking", H, 5_000, 3_000, cached=True, path=p)
    cl.log_run("drafting", H, 17_000, 1_800, path=p)
    s = cl.by_step(p)
    r, d = s["ranking"], s["drafting"]
    assert (r["runs"], r["billed_runs"], r["cached_runs"]) == (3, 2, 1)
    assert (r["input_tokens"], r["output_tokens"]) == (12_000, 7_000)            # the cached run adds nothing
    assert r["billed_usd"] == pytest.approx(12_000 * 0.1e-6 + 7_000 * 0.5e-6)
    assert r["avg_usd"] == pytest.approx(r["billed_usd"] / 2) and r["avg_input_tokens"] == 6_000
    assert d["billed_runs"] == 1 and d["avg_usd"] == pytest.approx(d["billed_usd"])
    assert cl.by_step(tmp_path / "none.jsonl") == {}


def test_by_step_with_only_cached_runs_has_zero_averages(tmp_path):
    p = tmp_path / "log.jsonl"
    cl.log_run("ranking", H, 5_000, 3_000, cached=True, path=p)
    s = cl.by_step(p)["ranking"]
    assert s["billed_runs"] == 0 and s["avg_usd"] == 0.0 and s["billed_usd"] == 0.0


def test_csv_export_has_counts_and_costs_only(tmp_path):
    p = tmp_path / "log.jsonl"
    cl.log_run("ranking", H, 5_000, 3_000, seconds=12.3, path=p)
    lines = cl.log_as_csv(p).splitlines()
    assert lines[0] == ",".join(cl.CSV_COLUMNS)
    assert len(lines) == 2 and ",ranking,claude-haiku-5-5,5000,3000," in lines[1]
    assert cl.log_as_csv(tmp_path / "none").splitlines() == [",".join(cl.CSV_COLUMNS)]


def test_price_table_lists_the_haiku_tiers():
    rows = cl.price_table()
    haiku = [r for r in rows if r["Model"] == "claude-haiku-5-5"]
    assert len(haiku) == 2 and haiku[0]["Input $/M tokens"] == 0.1 and haiku[1]["Output $/M tokens"] == 2.5
    assert "over 100,000" in haiku[1]["Prompt size"]
    assert [r["Prompt size"] for r in rows if r["Model"] == "claude-sonnet-5-5"] == ["any"]
