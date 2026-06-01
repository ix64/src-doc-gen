from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .templates import COMMON_EXCLUDE_GLOBS, TEMPLATES


DEFAULT_CONFIG_FILE = "srcdocgen.yml"


@dataclass(slots=True)
class AppConfig:
    template: str = "generic"
    include_globs: list[str] = field(default_factory=list)
    exclude_globs: list[str] = field(default_factory=list)
    business_keywords: list[str] = field(default_factory=list)
    risk_keywords: list[str] = field(default_factory=list)
    max_lines_per_file: int = 600
    redact: bool = True
    page_count: int = 60
    lines_per_page: int = 50

    def to_dict(self) -> dict[str, Any]:
        return {
            "template": self.template,
            "include_globs": self.include_globs,
            "exclude_globs": self.exclude_globs,
            "business_keywords": self.business_keywords,
            "risk_keywords": self.risk_keywords,
            "max_lines_per_file": self.max_lines_per_file,
            "redact": self.redact,
            "page_count": self.page_count,
            "lines_per_page": self.lines_per_page,
        }


def config_for_template(name: str) -> AppConfig:
    template = TEMPLATES[name]
    return AppConfig(
        template=template.name,
        include_globs=list(template.include_globs),
        exclude_globs=[*COMMON_EXCLUDE_GLOBS, *template.exclude_globs],
        business_keywords=list(template.business_keywords),
        risk_keywords=list(template.risk_keywords),
    )


def load_config(
    repo: Path,
    explicit_path: Path | None = None,
    template_override: str | None = None,
) -> AppConfig:
    config_path = explicit_path or repo / DEFAULT_CONFIG_FILE
    data: dict[str, Any] = {}
    if config_path.exists():
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError(f"{config_path} must contain a YAML mapping")
        data = loaded

    template_name = str(template_override or data.get("template") or "generic")
    if template_name not in TEMPLATES:
        choices = ", ".join(sorted(TEMPLATES))
        raise ValueError(f"unknown template '{template_name}', choose one of: {choices}")

    config = config_for_template(template_name)
    config.include_globs = _merge_lists(config.include_globs, data.get("include_globs"))
    config.exclude_globs = _merge_lists(config.exclude_globs, data.get("exclude_globs"))
    config.business_keywords = _merge_lists(
        config.business_keywords, data.get("business_keywords")
    )
    config.risk_keywords = _merge_lists(config.risk_keywords, data.get("risk_keywords"))

    for field_name in ("max_lines_per_file", "page_count", "lines_per_page"):
        if field_name in data:
            setattr(config, field_name, int(data[field_name]))
    if "redact" in data:
        config.redact = bool(data["redact"])
    return config


def save_default_config(path: Path, template_name: str) -> Path:
    if template_name not in TEMPLATES:
        choices = ", ".join(sorted(TEMPLATES))
        raise ValueError(f"unknown template '{template_name}', choose one of: {choices}")
    config = config_for_template(template_name)
    path.write_text(
        yaml.safe_dump(config.to_dict(), sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return path


def _merge_lists(defaults: list[str], user_value: Any) -> list[str]:
    values = list(defaults)
    if user_value is None:
        return values
    if not isinstance(user_value, list):
        raise ValueError("config list fields must be YAML lists")
    for item in user_value:
        value = str(item)
        if value not in values:
            values.append(value)
    return values
