from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import tomllib
from typing import Any

from .templates import COMMON_EXCLUDE_GLOBS, TEMPLATES


DEFAULT_CONFIG_FILE = "srcdocgen.toml"


@dataclass(slots=True)
class AppConfig:
    template: str = "generic"
    software_name: str = ""
    software_version: str = ""
    include_globs: list[str] = field(default_factory=list)
    exclude_globs: list[str] = field(default_factory=list)
    business_keywords: list[str] = field(default_factory=list)
    risk_keywords: list[str] = field(default_factory=list)
    max_lines_per_file: int = 600
    redact: bool = True
    page_count: int = 60
    lines_per_page: int = 50
    tab_width: int = 4
    font_path: str | None = None
    review_include_paths: list[str] = field(default_factory=list)
    review_exclude_paths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "template": self.template,
            "software_name": self.software_name,
            "software_version": self.software_version,
            "include_globs": self.include_globs,
            "exclude_globs": self.exclude_globs,
            "business_keywords": self.business_keywords,
            "risk_keywords": self.risk_keywords,
            "max_lines_per_file": self.max_lines_per_file,
            "redact": self.redact,
            "page_count": self.page_count,
            "lines_per_page": self.lines_per_page,
            "tab_width": self.tab_width,
            "font_path": self.font_path,
            "review": {
                "include": self.review_include_paths,
                "exclude": self.review_exclude_paths,
            },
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
        loaded = tomllib.loads(config_path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError(f"{config_path} must contain a TOML table")
        data = loaded

    template_name = str(template_override or data.get("template") or "generic")
    if template_name not in TEMPLATES:
        choices = ", ".join(sorted(TEMPLATES))
        raise ValueError(f"unknown template '{template_name}', choose one of: {choices}")

    config = config_for_template(template_name)
    config.software_name = str(data.get("software_name") or "")
    config.software_version = str(data.get("software_version") or "")
    config.include_globs = _merge_lists(config.include_globs, data.get("include_globs"))
    config.exclude_globs = _merge_lists(config.exclude_globs, data.get("exclude_globs"))
    config.business_keywords = _merge_lists(
        config.business_keywords, data.get("business_keywords")
    )
    config.risk_keywords = _merge_lists(config.risk_keywords, data.get("risk_keywords"))

    for field_name in ("max_lines_per_file", "page_count", "lines_per_page", "tab_width"):
        if field_name in data:
            setattr(config, field_name, int(data[field_name]))
    if "redact" in data:
        config.redact = bool(data["redact"])
    if data.get("font_path"):
        config.font_path = str(data["font_path"])
    review = data.get("review", {})
    if review:
        if not isinstance(review, dict):
            raise ValueError("config field 'review' must be a TOML table")
        config.review_include_paths = _string_list(review.get("include"), "review.include")
        config.review_exclude_paths = _string_list(review.get("exclude"), "review.exclude")
    return config


def save_default_config(
    path: Path,
    template_name: str,
    software_name: str = "",
    software_version: str = "",
) -> Path:
    if template_name not in TEMPLATES:
        choices = ", ".join(sorted(TEMPLATES))
        raise ValueError(f"unknown template '{template_name}', choose one of: {choices}")
    config = config_for_template(template_name)
    config.software_name = software_name
    config.software_version = software_version
    path.write_text(
        dump_config_toml(config),
        encoding="utf-8",
    )
    return path


def save_config(path: Path, config: AppConfig) -> Path:
    path.write_text(dump_config_toml(config), encoding="utf-8")
    return path


def dump_config_toml(config: AppConfig) -> str:
    lines = [
        f"template = {_toml_string(config.template)}",
        f"software_name = {_toml_string(config.software_name)}",
        f"software_version = {_toml_string(config.software_version)}",
        f"include_globs = {_toml_array(config.include_globs)}",
        f"exclude_globs = {_toml_array(config.exclude_globs)}",
        f"business_keywords = {_toml_array(config.business_keywords)}",
        f"risk_keywords = {_toml_array(config.risk_keywords)}",
        f"max_lines_per_file = {config.max_lines_per_file}",
        f"redact = {_toml_bool(config.redact)}",
        f"page_count = {config.page_count}",
        f"lines_per_page = {config.lines_per_page}",
        f"tab_width = {config.tab_width}",
        f"font_path = {_toml_optional_string(config.font_path)}",
        "",
        "[review]",
        f"include = {_toml_array(config.review_include_paths)}",
        f"exclude = {_toml_array(config.review_exclude_paths)}",
        "",
    ]
    return "\n".join(lines)


def _merge_lists(defaults: list[str], user_value: Any) -> list[str]:
    values = list(defaults)
    if user_value is None:
        return values
    for item in _string_list(user_value, "config list field"):
        value = str(item)
        if value not in values:
            values.append(value)
    return values


def _string_list(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a TOML array")
    return [str(item) for item in value]


def _toml_array(values: list[str]) -> str:
    return "[" + ", ".join(_toml_string(value) for value in values) + "]"


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _toml_optional_string(value: str | None) -> str:
    return '""' if not value else _toml_string(value)


def _toml_bool(value: bool) -> str:
    return "true" if value else "false"
