import pytest

from app.ai.quota import LocalQuotaStore, QuotaExhausted, QuotaGuard


def test_daily_budget_enforced(tmp_path):
    g = QuotaGuard(LocalQuotaStore(tmp_path / "q.json"), rpm=100, rpd=2)
    g.acquire("m"); g.acquire("m")
    with pytest.raises(QuotaExhausted):
        g.acquire("m")
    assert g.remaining_today("other") == 2
