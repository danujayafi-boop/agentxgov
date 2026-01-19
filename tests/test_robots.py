from urllib.robotparser import RobotFileParser

from app.utils.http import is_allowed_by_robots


def test_robots_default_disallow():
    assert is_allowed_by_robots(None, "https://example.gov/path") is False


def test_robots_allow():
    parser = RobotFileParser()
    parser.parse(["User-agent: *", "Disallow:"])
    assert is_allowed_by_robots(parser, "https://example.gov/path") is True


def test_robots_disallow():
    parser = RobotFileParser()
    parser.parse(["User-agent: *", "Disallow: /private"])
    assert is_allowed_by_robots(parser, "https://example.gov/private/data") is False
