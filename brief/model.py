"""Runs a small open AI model on this machine's own processor. There is no API,
no key and no usage limit, so it can't cost anything.

The model is Google's Gemma 4 E4B (Apache 2.0 licence, 4.2 GB), downloaded once
from Docker's public model library and checked against its fingerprint."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from pathlib import Path

import requests

from . import config

log = logging.getLogger(__name__)

NAME = "Gemma 4 E4B"
REPOSITORY = "ai/gemma4"
SHA256 = "df0fd4ee07072c607c29a0a1cb4f98918426cca12f45a2776bdd6ee6d09a4de3"  # tag e4b-qat
CONTEXT = 8192  # tokens for the prompt and the answer together
MAX_ANSWER = 1200


class Unavailable(Exception):
    """The model can't be used for the rest of this run."""


def path() -> Path:
    return Path(os.environ.get("MODEL_DIR", config.ROOT / "models")) / f"{SHA256[:12]}.gguf"


def download() -> Path:
    """The model file, fetched on first use."""
    target = path()
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    log.info("Downloading %s (4.2 GB, first run only)", NAME)
    for attempt in range(3):
        try:
            token = requests.get(
                "https://auth.docker.io/token", timeout=30,
                params={"service": "registry.docker.io", "scope": f"repository:{REPOSITORY}:pull"},
            ).json()["token"]
            digest = hashlib.sha256()
            url = f"https://registry-1.docker.io/v2/{REPOSITORY}/blobs/sha256:{SHA256}"
            with requests.get(url, headers={"Authorization": f"Bearer {token}"}, stream=True, timeout=60) as response:
                response.raise_for_status()
                with partial.open("wb") as file:
                    for chunk in response.iter_content(1 << 22):
                        file.write(chunk)
                        digest.update(chunk)
            if digest.hexdigest() == SHA256:
                return partial.rename(target)
            log.warning("The model download was damaged, trying again")
        except (requests.RequestException, KeyError, ValueError) as error:
            log.warning("Model download attempt %d failed: %s", attempt + 1, type(error).__name__)
    partial.unlink(missing_ok=True)
    raise Unavailable("the AI model could not be downloaded")


class Model:
    def __init__(self) -> None:
        try:
            from llama_cpp import Llama
        except ImportError as error:
            raise Unavailable("llama-cpp-python is not installed") from error
        file = download()
        try:
            # swa_full keeps the whole prompt in memory, so a second question about
            # the same articles doesn't make the model read them again.
            self.llama = Llama(str(file), n_ctx=CONTEXT, n_threads=os.cpu_count(), swa_full=True, verbose=False)
        except (ValueError, OSError) as error:
            raise Unavailable("the AI model could not be loaded") from error
        # A slow machine should publish a shorter AI brief, not miss the morning.
        self.deadline = time.monotonic() + 60 * float(os.environ.get("AI_MINUTES", "45"))

    def ask(self, material: str, task: str, schema: dict) -> dict | None:
        """An answer in the given shape, or None if this one request failed. The
        material goes first: the model keeps it for the next task that uses it. The
        shape is enforced while the model writes, so it can only name companies
        and sectors that the schema lists."""
        if time.monotonic() > self.deadline:
            raise Unavailable("time limit reached")
        started = time.monotonic()
        try:
            answer = self.llama.create_chat_completion(
                messages=[{"role": "user", "content": f"{material}\n\n{task}"}],
                response_format={"type": "json_object", "schema": schema},
                temperature=0.2, max_tokens=MAX_ANSWER, seed=1,
            )
        except ValueError as error:  # usually a prompt that is too long
            log.warning("AI request failed: %s", str(error)[:200])
            return None
        choice = answer["choices"][0]
        log.debug("AI: %s in %.0fs", answer["usage"], time.monotonic() - started)
        if choice["finish_reason"] != "stop":
            log.warning("AI answer was cut off")
            return None
        try:
            return json.loads(choice["message"]["content"])
        except json.JSONDecodeError:
            return None
