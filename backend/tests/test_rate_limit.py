"""Rate limit tests: unit + endpoint smoke."""

from __future__ import annotations


def test_rate_limiter_allows_under_cap():
    from backend.app.core.rate_limit import RateLimiter
    rl = RateLimiter(max_hits=3, window_seconds=60)
    assert rl.check("k")[0]
    assert rl.check("k")[0]
    assert rl.check("k")[0]
    allowed, retry = rl.check("k")
    assert not allowed
    assert retry > 0


def test_rate_limiter_isolates_keys():
    from backend.app.core.rate_limit import RateLimiter
    rl = RateLimiter(max_hits=1, window_seconds=60)
    assert rl.check("a")[0]
    assert not rl.check("a")[0]
    # Different key: fresh bucket.
    assert rl.check("b")[0]


def test_login_endpoint_blocks_after_5_attempts(client):
    """Six login attempts in a row -> 429 on the sixth.

    Mongo is off in tests so the first 5 return 503 (auth_unavailable),
    but the rate limiter runs BEFORE the service, so attempts still count.
    """
    for i in range(5):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "a@b.com", "password": "abcdef1234"},
        )
        # Rate limiter is fine; service returns 503 because Mongo is off.
        assert r.status_code == 503, f"attempt {i + 1} unexpectedly {r.status_code}"

    r = client.post(
        "/api/v1/auth/login",
        json={"email": "a@b.com", "password": "abcdef1234"},
    )
    assert r.status_code == 429
    body = r.json()
    assert body["code"] == "rate_limited"
    assert body["details"]["retry_after_seconds"] > 0