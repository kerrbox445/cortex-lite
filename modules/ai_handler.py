"""
LLM layer. The rest of the app only knows about `LLMProvider.complete()`,
so swapping Claude CLI for an API or a local model means adding one class.

Default provider: the local Claude Code CLI (`claude -p`), which uses your
existing Claude subscription instead of a paid API key.
"""

import shutil
import subprocess

from modules.constants import LLM_PROVIDER, logger

CLI_TIMEOUT_SECONDS = 180


class LLMError(Exception):
    """Raised when a provider can't produce an answer."""


class LLMProvider:
    name = "base"

    def complete(self, prompt: str) -> str:
        raise NotImplementedError


class ClaudeCLIProvider(LLMProvider):
    name = "claude_cli"

    def __init__(self, executable: str = "claude"):
        self.executable = executable

    def complete(self, prompt: str) -> str:
        path = shutil.which(self.executable)
        if not path:
            raise LLMError(
                "Claude CLI not found. Install Claude Code and make sure `claude` is on your PATH."
            )

        # the prompt goes through stdin so long contexts don't hit command line limits
        try:
            result = subprocess.run(
                [path, "-p", "--output-format", "text"],
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=CLI_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as e:
            raise LLMError(f"Claude CLI timed out after {CLI_TIMEOUT_SECONDS}s") from e

        if result.returncode != 0:
            details = (result.stderr or result.stdout).strip()[:300] or f"exit code {result.returncode}"
            raise LLMError(f"Claude CLI failed: {details}")

        answer = result.stdout.strip()
        if not answer:
            raise LLMError("Claude CLI returned an empty answer")
        return answer


PROVIDERS: dict[str, type[LLMProvider]] = {
    ClaudeCLIProvider.name: ClaudeCLIProvider,
}


def get_provider(name: str = LLM_PROVIDER) -> LLMProvider:
    if name not in PROVIDERS:
        raise LLMError(f"Unknown LLM provider '{name}'. Available: {', '.join(PROVIDERS)}")
    logger.info(f"Using LLM provider: {name}")
    return PROVIDERS[name]()
