"""Carga de prompts versionados (prompts/*.yaml) y render de templates."""

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


class PromptNotFoundError(Exception):
    """No existe un YAML de prompt con esa versión."""


@dataclass(frozen=True)
class PromptTemplate:
    id: str
    version: str
    description: str
    system: str
    user_template: str
    refusal_text: str | None = None


def _prompts_dir(prompts_dir: Path | None) -> Path:
    return prompts_dir or Path(os.environ.get("PROMPTS_DIR", DEFAULT_PROMPTS_DIR))


def _load_all(prompts_dir: Path | None) -> dict[str, PromptTemplate]:
    templates = {}
    for path in sorted(_prompts_dir(prompts_dir).glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["version"] = str(data["version"])
        templates[data["version"]] = PromptTemplate(**data)
    return templates


def load_prompt(version: str, prompts_dir: Path | None = None) -> PromptTemplate:
    templates = _load_all(prompts_dir)
    if version not in templates:
        raise PromptNotFoundError(
            f"no existe el prompt {version!r}; disponibles: {', '.join(sorted(templates))}"
        )
    return templates[version]


def render(template: str, **values) -> str:
    # replace y no format: las llaves dentro de preguntas o chunks no deben romper el template.
    for name, value in values.items():
        template = template.replace("{" + name + "}", str(value))
    return template
