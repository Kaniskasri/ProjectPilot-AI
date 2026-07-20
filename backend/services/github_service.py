"""Repository Collector -- gathers a concise GitHub repository context.

Per ``docs/07_Agent_Workflow.md`` Step 3, the goal is a compact summary
(repo metadata, recent commits, README, key source files) rather than the
entire repository, so the payload stays small enough for a single Bedrock
prompt.
"""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass, field

import requests

from backend.config import get_settings
from backend.utils.logger import get_logger
from backend.utils.validator import parse_github_repository

logger = get_logger(__name__)

# Extensions considered representative "source" files when sampling the
# repository tree for the AI prompt.
_SOURCE_EXTENSIONS = (
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rb", ".rs",
    ".json", ".yml", ".yaml", ".toml", ".md",
)


class GitHubServiceError(RuntimeError):
    """Raised when the GitHub API cannot fulfil a repository collection request."""


@dataclass
class RepositoryContext:
    repository: str
    owner: str
    default_branch: str
    description: str
    language: str
    topics: list[str]
    recent_commits: list[str]
    readme_excerpt: str
    file_paths: list[str]
    files_analyzed: int = field(init=False)

    def __post_init__(self) -> None:
        self.files_analyzed = len(self.file_paths)

    def to_prompt_text(self) -> str:
        """Render the context as plain text suitable for a Bedrock prompt."""

        commits = "\n".join(f"- {c}" for c in self.recent_commits) or "- (no commits found)"
        files = "\n".join(f"- {p}" for p in self.file_paths) or "- (no files sampled)"
        return (
            f"Project: {self.repository}\n"
            f"Primary language: {self.language or 'unknown'}\n"
            f"Topics: {', '.join(self.topics) or 'none'}\n"
            f"Default branch: {self.default_branch}\n\n"
            f"Description:\n{self.description or '(none)'}\n\n"
            f"README excerpt:\n{self.readme_excerpt or '(no README found)'}\n\n"
            f"Recent commits:\n{commits}\n\n"
            f"Repository files ({self.files_analyzed} sampled):\n{files}\n"
        )


class GitHubService:
    def __init__(self, token: str | None = None) -> None:
        settings = get_settings()
        self._settings = settings
        self._base_url = settings.github_api_base_url.rstrip("/")
        self._session = requests.Session()
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._session.headers.update(headers)

    def _get(self, path: str, **kwargs) -> requests.Response:
        url = f"{self._base_url}{path}"
        settings = self._settings
        last_error: Exception | None = None

        for attempt in range(1, settings.retry_max_attempts + 1):
            try:
                response = self._session.get(
                    url, timeout=settings.http_timeout_seconds, **kwargs
                )
            except requests.RequestException as exc:
                last_error = exc
                logger.warning(
                    "github_request_failed",
                    extra={"url": url, "attempt": attempt, "error": str(exc)},
                )
            else:
                if response.status_code == 404:
                    raise GitHubServiceError(f"GitHub resource not found: {path}")
                if response.status_code == 403 and "rate limit" in response.text.lower():
                    raise GitHubServiceError("GitHub API rate limit exceeded")
                if response.ok:
                    return response
                last_error = GitHubServiceError(
                    f"GitHub API error {response.status_code} for {path}: {response.text[:200]}"
                )

            if attempt < settings.retry_max_attempts:
                time.sleep(settings.retry_backoff_seconds * attempt)

        assert last_error is not None
        raise GitHubServiceError(str(last_error)) from last_error

    def build_repository_context(
        self, repository: str, branch: str | None = None
    ) -> RepositoryContext:
        owner, repo = parse_github_repository(repository)
        settings = self._settings

        repo_info = self._get(f"/repos/{owner}/{repo}").json()
        default_branch = branch or repo_info.get("default_branch", "main")

        commits = self._fetch_recent_commits(owner, repo, default_branch)
        readme_excerpt = self._fetch_readme_excerpt(owner, repo, default_branch)
        file_paths = self._fetch_file_paths(owner, repo, default_branch)

        logger.info(
            "repository_context_built",
            extra={
                "repository": f"{owner}/{repo}",
                "commits": len(commits),
                "files_analyzed": len(file_paths),
            },
        )

        return RepositoryContext(
            repository=repo,
            owner=owner,
            default_branch=default_branch,
            description=repo_info.get("description") or "",
            language=repo_info.get("language") or "",
            topics=repo_info.get("topics", []) or [],
            recent_commits=commits,
            readme_excerpt=readme_excerpt,
            file_paths=file_paths,
        )

    def _fetch_recent_commits(self, owner: str, repo: str, branch: str) -> list[str]:
        limit = self._settings.max_commits_to_analyze
        try:
            commits = self._get(
                f"/repos/{owner}/{repo}/commits",
                params={"sha": branch, "per_page": limit},
            ).json()
        except GitHubServiceError:
            logger.warning("github_commits_unavailable", extra={"repository": f"{owner}/{repo}"})
            return []

        return [
            commit["commit"]["message"].splitlines()[0]
            for commit in commits
            if commit.get("commit", {}).get("message")
        ]

    def _fetch_readme_excerpt(self, owner: str, repo: str, branch: str) -> str:
        try:
            data = self._get(
                f"/repos/{owner}/{repo}/readme", params={"ref": branch}
            ).json()
        except GitHubServiceError:
            return ""

        content = data.get("content", "")
        try:
            decoded = base64.b64decode(content).decode("utf-8", errors="replace")
        except (ValueError, TypeError):
            return ""

        max_bytes = self._settings.max_file_bytes
        return decoded[:max_bytes]

    def _fetch_file_paths(self, owner: str, repo: str, branch: str) -> list[str]:
        try:
            tree = self._get(
                f"/repos/{owner}/{repo}/git/trees/{branch}", params={"recursive": "1"}
            ).json()
        except GitHubServiceError:
            logger.warning("github_tree_unavailable", extra={"repository": f"{owner}/{repo}"})
            return []

        limit = self._settings.max_files_to_analyze
        paths = [
            entry["path"]
            for entry in tree.get("tree", [])
            if entry.get("type") == "blob" and entry["path"].endswith(_SOURCE_EXTENSIONS)
        ]
        return paths[:limit]
