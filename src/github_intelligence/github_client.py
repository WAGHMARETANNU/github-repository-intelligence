import io
import zipfile

from pathlib import PurePosixPath
from urllib.parse import urlparse, quote

import requests

from .config import (
    GITHUB_API_BASE_URL,
    REQUEST_TIMEOUT,
    SUPPORTED_EXTENSIONS,
    IGNORED_DIRECTORIES,
    MAX_FILE_SIZE,
    MAX_ARCHIVE_SIZE,
    MAX_TOTAL_EXTRACTED_SIZE,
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

    def download_repository_archive(self, owner, repository, branch):
        """Download the repository as a ZIP archive."""

        endpoint = (
            f"/repos/{quote(owner, safe='')}/"
            f"{quote(repository, safe='')}/zipball/"
            f"{quote(branch, safe='')}"
        )

        url = f"{GITHUB_API_BASE_URL}{endpoint}"

        try:
            with self.session.get(
                url,
                timeout=REQUEST_TIMEOUT,
                stream=True
            ) as response:

                if response.status_code == 404:
                    raise GitHubClientError(
                        "Repository or branch not found."
                    )

                if response.status_code == 403:
                    raise GitHubClientError(
                        "GitHub API rate limit reached or access denied."
                    )

                response.raise_for_status()

                archive = io.BytesIO()
                downloaded_size = 0

                for chunk in response.iter_content(chunk_size=8192):
                    if not chunk:
                        continue

                    downloaded_size += len(chunk)

                    if downloaded_size > MAX_ARCHIVE_SIZE:
                        raise GitHubClientError(
                            "Repository archive exceeds the 50 MB limit."
                        )

                    archive.write(chunk)

                archive.seek(0)
                return archive

        except requests.RequestException as error:
            raise GitHubClientError(
                f"Unable to download repository archive: {error}"
            ) from error

    
    def extract_repository_files(self, archive):
        """Extract supported source files from a ZIP archive."""

        repository_files = []
        total_extracted_size = 0


        try:
            with zipfile.ZipFile(archive) as zip_file:


                for item in zip_file.infolist():

                    # Skip directories.
                    if item.is_dir():
                        continue

                    # Parse the file path.
                    path = PurePosixPath(item.filename)

                    # Skip unsafe archive paths.
                    if path.is_absolute() or ".." in path.parts:
                        continue

                    # Skip files inside ignored directories.
                    if any(
                        part in IGNORED_DIRECTORIES
                        for part in path.parts
                    ):
                        continue

                    # Skip unsupported file extensions.
                    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                        continue

                    # Skip files larger than the size limit.
                    if item.file_size > MAX_FILE_SIZE:
                        continue

                    # Skip files that exceed the total extraction limit.
                    if (
                        total_extracted_size + item.file_size
                        > MAX_TOTAL_EXTRACTED_SIZE
                    ):
                        continue
                    

                    try:
                        content = zip_file.read(item).decode("utf-8")

                        # Remove the automatically generated root folder.
                        relative_path = str(
                            PurePosixPath(*path.parts[1:])
                        )

                        repository_files.append({
                            "path": relative_path,
                            "content": content
                        })
                        total_extracted_size += item.file_size

                    except (UnicodeDecodeError, OSError) as error:
                        print(
                            f"Skipping {item.filename}: {error}"
                        )

        except zipfile.BadZipFile as error:
            raise GitHubClientError(
                "Downloaded repository archive is invalid."
            ) from error

        return repository_files


    def analyze_repository(self, repository_url):
        """Fetch repository metadata and download supported files."""

        owner, repository = parse_repository_url(repository_url)

        info = self.get_repository_info(owner, repository)

        archive = self.download_repository_archive(
            owner,
            repository,
            info["default_branch"]
        )

        repository_files = self.extract_repository_files(archive)

        return {
            "repository": info,
            "files": repository_files
        }
