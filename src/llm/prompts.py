"""提示词模板加载和管理"""

from pathlib import Path
import yaml

PROMPTS_DIR = Path(__file__).parent.parent.parent / "config" / "prompts"


def load_prompt(name: str) -> dict:
    """Load a prompt template from config/prompts/<name>.yaml"""
    path = PROMPTS_DIR / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def format_prompt(prompt_config: dict, **kwargs) -> tuple[str, str]:
    """Format system and user prompts from config.

    Returns (system_prompt, user_message) tuple.
    """
    system = prompt_config.get("system", "")
    template = prompt_config.get("user_template", "")

    user_message = template.format(**kwargs)
    return system, user_message
