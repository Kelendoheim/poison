from poison.safety.challenge import looks_like_challenge
from poison.safety.denylist import DEFAULT_DENYLIST as D
from poison.safety.robots import RobotsPolicy


def test_denylist_words_and_prefixes():
    assert D.mentions_denied("Best online casino bonuses")
    assert D.mentions_denied("/health/diagnosis-guide")
    assert D.mentions_denied("HIV testing")
    assert not D.mentions_denied("Smart home hive thermostat review")
    assert not D.mentions_denied("Standard sourdough loaf")


def test_challenge_detection():
    assert looks_like_challenge("Just a moment...", "", 503)
    assert looks_like_challenge("Home", "Please verify you are human", 200)
    assert looks_like_challenge("Home", "", 429)
    assert looks_like_challenge("Forbidden", "nope", 403)
    long_article = "captcha history " * 400
    assert not looks_like_challenge("The history of CAPTCHA", long_article, 200)
    assert not looks_like_challenge("Sourdough basics", "flour water salt", 200)


def test_robots_policy_caches_and_obeys():
    calls = []

    def fetch(url):
        calls.append(url)
        return 200, "User-agent: *\nDisallow: /private/\n"

    r = RobotsPolicy(fetch)
    assert r.allowed("https://example.com/garden")
    assert not r.allowed("https://example.com/private/x")
    assert calls == ["https://example.com/robots.txt"]


def test_robots_missing_means_allowed():
    r = RobotsPolicy(lambda url: (404, ""))
    assert r.allowed("https://example.com/anything")
