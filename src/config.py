"""Configuration Management for EMR Gossip Network.

Loads configuration from .env file and environment variables.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False


def find_env_file() -> Optional[Path]:
    """Find the .env file by searching up from current directory."""
    # Start from the directory containing this config module
    current = Path(__file__).parent.parent
    for _ in range(5):  # Search up to 5 levels
        env_path = current / ".env"
        if env_path.exists():
            return env_path
        current = current.parent
    return None


def load_environment() -> None:
    """Load environment variables from .env file if available."""
    if not DOTENV_AVAILABLE:
        return

    env_path = find_env_file()
    if env_path:
        load_dotenv(env_path)
    else:
        # Try current directory
        load_dotenv()


# Load environment on module import
load_environment()


@dataclass
class LLMConfig:
    """LLM provider configuration."""
    provider: str = "openai"
    model: str = "gpt-4"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    max_tokens: int = 2000
    temperature: float = 0.3
    timeout: int = 60


@dataclass
class GraphConfig:
    """Graph construction configuration."""
    max_nodes: int = 100000
    max_edges_per_node: int = 1000
    enable_temporal_edges: bool = True


@dataclass
class ReportConfig:
    """Report generation configuration."""
    default_format: str = "console"
    default_tone: str = "mild"
    include_raw_data: bool = False
    max_contradictions_per_patient: int = 50


@dataclass
class LoggingConfig:
    """Logging configuration."""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_path: Optional[str] = None


@dataclass
class AppConfig:
    """Main application configuration."""
    llm: LLMConfig = field(default_factory=LLMConfig)
    graph: GraphConfig = field(default_factory=GraphConfig)
    report: ReportConfig = field(default_factory=ReportConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    # Data settings
    data_encoding: str = "utf-8"
    timestamp_format: str = "%Y-%m-%d %H:%M:%S"

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Create configuration from environment variables."""
        config = cls()

        # LLM settings
        config.llm.provider = os.getenv("LLM_PROVIDER", "openai")
        config.llm.model = os.getenv("OPENAI_MODEL", "gpt-4")
        config.llm.api_key = os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        config.llm.base_url = os.getenv("LOCAL_LLM_URL")
        config.llm.max_tokens = int(os.getenv("LLM_MAX_TOKENS", "2000"))
        config.llm.temperature = float(os.getenv("LLM_TEMPERATURE", "0.3"))

        # Override model based on provider
        if config.llm.provider == "anthropic":
            config.llm.model = os.getenv("ANTHROPIC_MODEL", "claude-3-opus-20240229")
        elif config.llm.provider == "local":
            config.llm.model = os.getenv("LOCAL_LLM_MODEL", "llama2")

        # Graph settings
        config.graph.max_nodes = int(os.getenv("MAX_GRAPH_SIZE", "100000"))

        # Report settings
        config.report.default_format = os.getenv("DEFAULT_OUTPUT_FORMAT", "console")
        config.report.default_tone = os.getenv("DEFAULT_GOSSIP_TONE", "mild")

        # Logging settings
        config.logging.level = os.getenv("LOG_LEVEL", "INFO")
        config.logging.file_path = os.getenv("LOG_FILE")

        # Data settings
        config.data_encoding = os.getenv("DATA_ENCODING", "utf-8")
        config.timestamp_format = os.getenv("TIMESTAMP_FORMAT", "%Y-%m-%d %H:%M:%S")

        return config


def validate_api_key(provider: str, api_key: Optional[str]) -> bool:
    """Validate that API key is present for the given provider.

    Args:
        provider: LLM provider name
        api_key: API key to validate

    Returns:
        True if valid (key present or provider is mock/local)
    """
    if provider in ("mock", "local"):
        return True
    if not api_key:
        return False
    # Basic validation - key should not be placeholder
    placeholder_patterns = ("your_", "sk-placeholder", "sk-mock")
    return not any(p in api_key.lower() for p in placeholder_patterns)


def get_config() -> AppConfig:
    """Get the application configuration.

    Returns:
        AppConfig instance loaded from environment
    """
    return AppConfig.from_env()
