"""What each role may do. Endpoints check permissions, never roles (see `require_permission`)."""

from enum import StrEnum


class Role(StrEnum):
    USER = "user"
    ADMIN = "admin"


class Permission(StrEnum):
    """An action that needs an account, named `<resource>:<action>`."""

    FAVORITES_MANAGE = "favorites:manage"
    ACCOUNT_DELETE = "account:delete"
    # See every report and mark it as read. Sending one needs no account.
    REPORTS_MANAGE = "reports:manage"
    # Every scan with its counts and errors. The date of the last one is public.
    INDEX_JOBS_READ = "index-jobs:read"
    # Start a scan by hand. It spends the GitHub rate limit shared with the scheduled ones.
    INDEX_JOBS_RUN = "index-jobs:run"
    # Choose what scans search for. Removing a query also removes what only it found.
    SCAN_QUERIES_MANAGE = "scan-queries:manage"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.USER: frozenset({Permission.FAVORITES_MANAGE, Permission.ACCOUNT_DELETE}),
    # Admins may do everything, including what is added later.
    Role.ADMIN: frozenset(Permission),
}


def permissions_of(role: Role) -> frozenset[Permission]:
    return ROLE_PERMISSIONS[role]
