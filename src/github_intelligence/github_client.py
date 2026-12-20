
from pathlib import PurePosixPath
from urllib.parse import urlparse, quote

import requests

from .config import (
    GITHUB_API_BASE_URL,
    REQUEST_TIMEOUT,
    SUPPORTED_EXTENSIONS,
    IGNORED_DIRECTORIES,
    MAX_FILE_SIZE,
    get_github_headers
)


class GitHubClientError(Exception):
    """Raised when a GitHub API operation fails."""


def parse_repository_url(repository_url):
    """Extract owner and repository name from a public GitHub URL."""

    parsed = urlparse(repository_url.strip())

    if parsed.scheme != "https":
        raise ValueError("Please provide a valid HTTPS GitHub URL.")

    if parsed.netloc.lower() != "github.com":
        raise ValueError("Only github.com repository URLs are supported.")

    parts = parsed.path.strip("/").split("/")

    if len(parts) != 2 or not all(parts):
        raise ValueError("Invalid repository URL. Expected: owner/repository")

    owner, repository = parts

    if repository.endswith(".git"):
        repository = repository[:-4]

    if not owner or not repository:
        raise ValueError("Repository owner or name is missing.")

    return owner, repository


class GitHubClient:

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(get_github_headers())

    def _get(self, endpoint):
        url = f"{GITHUB_API_BASE_URL}{endpoint}"

        try:
            response = self.session.get(
                url,
                timeout=REQUEST_TIMEOUT
            )

            if response.status_code == 404:
                raise GitHubClientError(
                    "Repository not found or inaccessible."
                )

            if response.status_code == 403:
                raise GitHubClientError(
                    "GitHub API rate limit reached or access denied."
                )

            response.raise_for_status()
            return response.json()

        except requests.RequestException as error:
            raise GitHubClientError(
                f"Unable to communicate with GitHub: {error}"
            ) from error

    def get_repository_info(self, owner, repository):
        """Retrieve basic repository information."""

        endpoint = f"/repos/{quote(owner, safe='')}/{quote(repository, safe='')}"
        data = self._get(endpoint)

        return {
            "name": data["name"],
            "full_name": data["full_name"],
            "description": data.get("description"),
            "default_branch": data["default_branch"],
            "language": data.get("language"),
            "stars": data["stargazers_count"],
            "forks": data["forks_count"],
            "open_issues": data["open_issues_count"],
            "html_url": data["html_url"],
            "size": data["size"]
        }

    def get_repository_tree(self, owner, repository, branch):
        """Retrieve the repository's complete file tree."""

        endpoint = (
            f"/repos/{quote(owner, safe='')}/"
            f"{quote(repository, safe='')}/git/trees/"
            f"{quote(branch, safe='')}?recursive=1"
        )

        data = self._get(endpoint)

        files = []

        for item in data.get("tree", []):
            files.append({
                "path": item["path"],
                "type": item["type"],
                "size": item.get("size"),
                "sha": item["sha"]
            })

        return {
            "files": files,
            "truncated": data.get("truncated", False)
        }

    def get_file_content(self, owner, repository, file_path):
        """Retrieve the content of an individual repository file."""

        endpoint = (
            f"/repos/{quote(owner, safe='')}/"
            f"{quote(repository, safe='')}/contents/"
            f"{quote(file_path, safe='/')}"
        )

        data = self._get(endpoint)

        if data.get("type") != "file":
            raise GitHubClientError(
                "The requested path is not a file."
            )

        if data.get("encoding") != "base64":
            raise GitHubClientError(
                "Unsupported file content encoding."
            )

        import base64

        content = base64.b64decode(data["content"])

        return content.decode("utf-8")

    def get_repository_files(self, owner, repository, tree):
        """Retrieve supported source files from a repository."""

        repository_files = []

        for item in tree:

            # Only process actual files, not directories.
            if item["type"] != "blob":
                continue

            file_path = item["path"]
            path = PurePosixPath(file_path)

            # Skip files inside ignored directories.
            if any(
                part in IGNORED_DIRECTORIES
                for part in path.parts
            ):
                continue

            # Skip unsupported file extensions.
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue

            # Skip files that exceed the size limit.
            file_size = item.get("size") or 0

            if file_size > MAX_FILE_SIZE:
                continue

            try:
                content = self.get_file_content(
                    owner,
                    repository,
                    file_path
                )

                repository_files.append({
                    "path": file_path,
                    "content": content
                })

            except (GitHubClientError, UnicodeDecodeError) as error:
                print(f"Skipping {file_path}: {error}")

        return repository_files

    def analyze_repository(self, repository_url):
        """Fetch repository metadata and its file structure."""

        owner, repository = parse_repository_url(repository_url)

        info = self.get_repository_info(owner, repository)

        tree_data = self.get_repository_tree(
            owner,
            repository,
            info["default_branch"]
        )

        return {
            "repository": info,
            "files": tree_data["files"],
            "truncated": tree_data["truncated"]
        }
