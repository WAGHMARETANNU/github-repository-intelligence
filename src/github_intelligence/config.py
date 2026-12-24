

import os
from dotenv import load_dotenv

load_dotenv()

GITHUB_API_BASE_URL = "https://api.github.com"

REQUEST_TIMEOUT = 20

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

def get_github_headers():
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    return headers

SUPPORTED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".cpp",
    ".c",
    ".h",
    ".go",
    ".rs",
    ".php",
    ".rb",
    ".html",
    ".css",
    ".sql",
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml"
}

IGNORED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".idea",
    ".vscode",
    "dist",
    "build"
}

MAX_FILE_SIZE = 500_000

MAX_ARCHIVE_SIZE = 50 * 1024 * 1024  # 50 MB

MAX_TOTAL_EXTRACTED_SIZE = 100 * 1024 * 1024  # 100 MB