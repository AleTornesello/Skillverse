"""The subset of GitHub REST API responses the scanner relies on."""

from pydantic import BaseModel, Field


class GitHubOwner(BaseModel):
    login: str


class GitHubRepository(BaseModel):
    full_name: str
    name: str
    owner: GitHubOwner
    private: bool
    html_url: str
    description: str | None = None
    default_branch: str
    stargazers_count: int = 0
    language: str | None = None
    topics: list[str] = Field(default_factory=list)


class GitHubSearchRepository(BaseModel):
    full_name: str
    private: bool


class GitHubCodeSearchItem(BaseModel):
    path: str
    repository: GitHubSearchRepository


class GitHubCodeSearchPage(BaseModel):
    total_count: int
    incomplete_results: bool = False
    items: list[GitHubCodeSearchItem]


class GitHubCommitRef(BaseModel):
    sha: str


class GitHubBranch(BaseModel):
    name: str
    commit: GitHubCommitRef


class GitHubTreeEntry(BaseModel):
    path: str
    type: str
    size: int | None = None


class GitHubTree(BaseModel):
    sha: str
    tree: list[GitHubTreeEntry]
    truncated: bool = False
