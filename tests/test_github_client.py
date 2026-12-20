
import pytest

from src.github_intelligence.github_client import parse_repository_url


def test_valid_repository_url():
    owner, repository = parse_repository_url(
        "https://github.com/psf/requests"
    )

    assert owner == "psf"
    assert repository == "requests"


def test_repository_url_with_git_extension():
    owner, repository = parse_repository_url(
        "https://github.com/psf/requests.git"
    )

    assert owner == "psf"
    assert repository == "requests"


def test_invalid_http_url():
    with pytest.raises(ValueError):
        parse_repository_url(
            "http://github.com/psf/requests"
        )


def test_invalid_domain():
    with pytest.raises(ValueError):
        parse_repository_url(
            "https://gitlab.com/psf/requests"
        )


def test_invalid_repository_url():
    with pytest.raises(ValueError):
        parse_repository_url(
            "https://github.com/psf"
        )


def test_url_with_extra_path():
    with pytest.raises(ValueError):
        parse_repository_url(
            "https://github.com/psf/requests/issues"
        )
