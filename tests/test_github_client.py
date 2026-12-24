import io
import zipfile

import pytest

from src.github_intelligence.github_client import (
    GitHubClient,
    GitHubClientError,
    parse_repository_url
)
def create_test_archive(files):
    """Create a ZIP archive in memory for testing."""

    archive = io.BytesIO()

    with zipfile.ZipFile(archive, "w") as zip_file:
        for file_path, content in files.items():
            zip_file.writestr(file_path, content)

    archive.seek(0)

    return archive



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
def test_extract_supported_files():

    archive = create_test_archive({
        "test-repo/src/main.py": "print('Hello')",
        "test-repo/README.md": "# Test Repository"
    })

    client = GitHubClient()

    files = client.extract_repository_files(archive)

    assert len(files) == 2

    assert files[0]["path"] == "src/main.py"
    assert files[0]["content"] == "print('Hello')"

    assert files[1]["path"] == "README.md"
    assert files[1]["content"] == "# Test Repository"


def test_extract_ignores_directories():
    archive = create_test_archive({
        "test-repo/src/main.py": "print('Hello')",
        "test-repo/node_modules/package.py": "ignored",
        "test-repo/.venv/config.py": "ignored",
        "test-repo/__pycache__/cache.py": "ignored"
    })

    client = GitHubClient()
    files = client.extract_repository_files(archive)

    assert len(files) == 1
    assert files[0]["path"] == "src/main.py"


def test_extract_ignores_unsupported_extensions():
    archive = create_test_archive({
        "test-repo/main.py": "print('Hello')",
        "test-repo/image.png": "fake image",
        "test-repo/program.exe": "fake executable",
        "test-repo/archive.zip": "fake archive"
    })

    client = GitHubClient()
    files = client.extract_repository_files(archive)

    assert len(files) == 1
    assert files[0]["path"] == "main.py"


def test_extract_ignores_oversized_files():
    archive = create_test_archive({
        "test-repo/small.py": "print('Hello')",
        "test-repo/large.py": "x" * 500_001
    })

    client = GitHubClient()
    files = client.extract_repository_files(archive)

    assert len(files) == 1
    assert files[0]["path"] == "small.py"


def test_extract_invalid_archive():
    archive = io.BytesIO(b"This is not a ZIP archive")

    client = GitHubClient()

    with pytest.raises(GitHubClientError):
        client.extract_repository_files(archive)

def test_extract_respects_total_size_limit(monkeypatch):

    import src.github_intelligence.github_client as github_module

    monkeypatch.setattr(
        github_module,
        "MAX_TOTAL_EXTRACTED_SIZE",
        10
    )

    archive = create_test_archive({
        "test-repo/first.py": "12345678",
        "test-repo/second.py": "abcdefgh"
    })

    client = GitHubClient()
    files = client.extract_repository_files(archive)

    assert len(files) == 1
    assert files[0]["path"] == "first.py"