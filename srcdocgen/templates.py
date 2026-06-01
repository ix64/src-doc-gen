from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import PurePosixPath


@dataclass(frozen=True, slots=True)
class Template:
    name: str
    include_globs: tuple[str, ...]
    exclude_globs: tuple[str, ...]
    business_keywords: tuple[str, ...]
    risk_keywords: tuple[str, ...]


COMMON_EXCLUDE_GLOBS: tuple[str, ...] = (
    ".git/**",
    "**/.git/**",
    "**/.idea/**",
    "**/.vscode/**",
    "**/__pycache__/**",
    "**/.pytest_cache/**",
    "**/node_modules/**",
    "**/Pods/**",
    "**/DerivedData/**",
    "**/vendor/**",
    "**/dist/**",
    "**/build/**",
    "**/target/**",
    "**/coverage/**",
    "**/.next/**",
    "**/.nuxt/**",
    "**/generated/**",
    "**/gen/**",
    "**/migrations/**",
    "**/test/**",
    "**/tests/**",
    "**/__tests__/**",
    "**/*Test.*",
    "**/*Tests.*",
    "**/*.test.*",
    "**/*.spec.*",
    "**/*.min.js",
    "**/*.map",
    "**/package-lock.json",
    "**/pnpm-lock.yaml",
    "**/yarn.lock",
    "**/poetry.lock",
    "**/uv.lock",
    "**/Cargo.lock",
    "**/go.sum",
    "**/*.json",
    "**/*.lock",
    "**/*.md",
    "**/*.markdown",
    "**/*.doc",
    "**/*.docm",
    "**/*.docx",
    "**/*.dot",
    "**/*.dotx",
    "**/*.odf",
    "**/*.odg",
    "**/*.odp",
    "**/*.ods",
    "**/*.odt",
    "**/*.otf",
    "**/*.pdf",
    "**/*.pps",
    "**/*.ppsx",
    "**/*.ppt",
    "**/*.pptm",
    "**/*.pptx",
    "**/*.toml",
    "**/*.ttf",
    "**/*.txt",
    "**/*.xls",
    "**/*.xlsb",
    "**/*.xlsm",
    "**/*.xlsx",
    "**/*.xlt",
    "**/*.xltx",
    "**/.dockerignore",
    "**/.eslintignore",
    "**/.gcloudignore",
    "**/.git-blame-ignore-revs",
    "**/.gitattributes",
    "**/.gitignore",
    "**/.helmignore",
    "**/.ignore",
    "**/.npmignore",
    "**/.node-version",
    "**/.prettierignore",
    "**/.python-version",
    "**/.stylelintignore",
    "**/.yarnrc",
    "**/.yarnrc.yml",
    "**/*.yaml",
    "**/*.yml",
    "**/CODEOWNERS",
)


LANGUAGE_BY_EXTENSION: dict[str, str] = {
    ".c": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".css": "css",
    ".cs": "csharp",
    ".doc": "binary",
    ".docm": "binary",
    ".docx": "binary",
    ".dot": "binary",
    ".dotx": "binary",
    ".go": "go",
    ".h": "c",
    ".hpp": "cpp",
    ".java": "java",
    ".json": "data-file",
    ".js": "javascript",
    ".jsx": "jsx",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".less": "less",
    ".lock": "lock-file",
    ".m": "objective-c",
    ".markdown": "markdown",
    ".md": "markdown",
    ".mm": "objective-cpp",
    ".odf": "binary",
    ".odg": "binary",
    ".odp": "binary",
    ".ods": "binary",
    ".odt": "binary",
    ".otf": "binary",
    ".pdf": "binary",
    ".php": "php",
    ".pps": "binary",
    ".ppsx": "binary",
    ".ppt": "binary",
    ".pptm": "binary",
    ".pptx": "binary",
    ".py": "python",
    ".rb": "ruby",
    ".rs": "rust",
    ".sass": "sass",
    ".scala": "scala",
    ".scss": "scss",
    ".swift": "swift",
    ".toml": "config-file",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".ttf": "binary",
    ".txt": "plain-text",
    ".vue": "vue",
    ".xls": "binary",
    ".xlsb": "binary",
    ".xlsm": "binary",
    ".xlsx": "binary",
    ".xlt": "binary",
    ".xltx": "binary",
    ".yaml": "config-file",
    ".yml": "config-file",
}

LANGUAGE_BY_FILENAME: dict[str, str] = {
    ".dockerignore": "ignore-rules",
    ".eslintignore": "ignore-rules",
    ".gcloudignore": "ignore-rules",
    ".git-blame-ignore-revs": "ignore-rules",
    ".gitattributes": "git-attributes",
    ".gitignore": "ignore-rules",
    ".helmignore": "ignore-rules",
    ".ignore": "ignore-rules",
    ".npmignore": "ignore-rules",
    ".node-version": "lock-file",
    "Cargo.lock": "lock-file",
    ".prettierignore": "ignore-rules",
    ".python-version": "lock-file",
    ".stylelintignore": "ignore-rules",
    ".yarnrc": "package-manager-rules",
    ".yarnrc.yml": "package-manager-rules",
    "CODEOWNERS": "repository-rules",
    "go.sum": "lock-file",
    "package-lock.json": "lock-file",
    "pnpm-lock.yaml": "lock-file",
    "poetry.lock": "lock-file",
    "uv.lock": "lock-file",
    "yarn.lock": "lock-file",
}


DEFAULT_BUSINESS_KEYWORDS: tuple[str, ...] = (
    "api",
    "app",
    "auth",
    "controller",
    "domain",
    "handler",
    "model",
    "repository",
    "route",
    "service",
    "store",
    "usecase",
    "viewmodel",
)

DEFAULT_RISK_KEYWORDS: tuple[str, ...] = (
    "access_token",
    "api_key",
    "credential",
    "password",
    "private_key",
    "secret",
    "token",
)


TEMPLATES: dict[str, Template] = {
    "android": Template(
        name="android",
        include_globs=(
            "src/main/java/**",
            "src/main/kotlin/**",
            "app/src/main/java/**",
            "app/src/main/kotlin/**",
        ),
        exclude_globs=(
            "**/R.java",
            "**/BuildConfig.*",
            "**/res/**",
            "**/assets/**",
        ),
        business_keywords=("activity", "fragment", "repository", "service", "viewmodel"),
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
    "ios": Template(
        name="ios",
        include_globs=("Sources/**", "App/**", "ViewModels/**", "Models/**"),
        exclude_globs=("**/Pods/**", "**/DerivedData/**"),
        business_keywords=("app", "model", "service", "viewmodel", "viewcontroller"),
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
    "web": Template(
        name="web",
        include_globs=("src/**", "components/**", "pages/**", "stores/**", "services/**"),
        exclude_globs=("**/node_modules/**", "**/dist/**", "**/.next/**", "**/.nuxt/**"),
        business_keywords=("component", "hook", "page", "service", "store", "view"),
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
    "node": Template(
        name="node",
        include_globs=("src/**", "app/**", "server/**", "lib/**"),
        exclude_globs=("**/node_modules/**", "**/dist/**", "**/coverage/**"),
        business_keywords=("controller", "domain", "handler", "model", "repository", "service"),
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
    "python": Template(
        name="python",
        include_globs=("src/**", "app/**", "services/**", "models/**"),
        exclude_globs=("**/.venv/**", "**/venv/**", "**/__pycache__/**"),
        business_keywords=("api", "domain", "model", "repository", "router", "service"),
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
    "java": Template(
        name="java",
        include_globs=("src/main/java/**", "src/main/kotlin/**"),
        exclude_globs=("**/target/**", "**/build/**"),
        business_keywords=("controller", "domain", "model", "repository", "service"),
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
    "go": Template(
        name="go",
        include_globs=("cmd/**", "internal/**", "pkg/**"),
        exclude_globs=("**/vendor/**", "**/testdata/**"),
        business_keywords=("api", "handler", "model", "repository", "service", "usecase"),
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
    "generic": Template(
        name="generic",
        include_globs=(),
        exclude_globs=(),
        business_keywords=DEFAULT_BUSINESS_KEYWORDS,
        risk_keywords=DEFAULT_RISK_KEYWORDS,
    ),
}


def normalize_path(path: str) -> str:
    normalized = path.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/")


def matches_any(path: str, patterns: list[str] | tuple[str, ...]) -> str | None:
    normalized = normalize_path(path)
    pure_path = PurePosixPath(normalized)
    for pattern in patterns:
        normalized_pattern = normalize_path(pattern)
        candidates = [normalized_pattern]
        if normalized_pattern.startswith("**/"):
            candidates.append(normalized_pattern[3:])
        if any(
            fnmatch(normalized, candidate) or pure_path.match(candidate)
            for candidate in candidates
        ):
            return pattern
    return None


def language_for_path(path: str) -> str:
    name = PurePosixPath(path).name
    if name in LANGUAGE_BY_FILENAME:
        return LANGUAGE_BY_FILENAME[name]
    suffix = PurePosixPath(path).suffix.lower()
    return LANGUAGE_BY_EXTENSION.get(suffix, "unknown")
