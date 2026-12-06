"""Prepare the configured local model before admitting any participants."""
import asyncio
import json
import logging
import os
from dataclasses import replace

import httpx

URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
log = logging.getLogger("uvicorn.error")


async def prepare(cfg):
    model = cfg.ollama_model
    if not model or "ai" not in cfg.participants:
        log.info("Consensus ready. Model setup skipped by config.yml.")
        return cfg

    try:
        async with asyncio.timeout(600), httpx.AsyncClient(
            base_url=URL, timeout=90, trust_env=False
        ) as client:
            # Compose starts the service first, but its HTTP socket may still be opening.
            for attempt in range(10):
                try:
                    info = await client.post("/api/show", json={"model": model})
                    break
                except httpx.ConnectError:
                    if attempt == 9:
                        raise
                    await asyncio.sleep(1)
            if info.status_code == 404:
                await download(client, model)
            else:
                info.raise_for_status()
                log.info("Using cached model %s.", model)

            log.info("Loading %s into memory.", model)
            response = await client.post("/api/generate", json={
                "model": model, "stream": False, "keep_alive": "20m",
                "options": {"num_ctx": 2048},
            })
            response.raise_for_status()
            if response.json().get("done") is not True:
                raise ValueError("Ollama did not finish loading")
    except (httpx.HTTPError, TimeoutError, ValueError, AttributeError) as exc:
        log.warning("Consensus ready with rule-based replies. Could not load %s (%s). "
                    "Retry with docker compose restart app.", model, type(exc).__name__)
        return replace(cfg, ollama_model=None)

    log.info("Consensus ready with local AI. Model %s loaded.", model)
    return cfg


async def download(client, model):
    log.info("Downloading %s into the Docker volume.", model)
    last = -1
    async with client.stream("POST", "/api/pull", json={"model": model}) as response:
        response.raise_for_status()
        async for line in response.aiter_lines():
            if not line:
                continue
            event = json.loads(line)
            if event.get("error"):
                raise ValueError(event["error"])
            if event.get("status") == "success":
                return
            if event.get("total"):
                step = 10 * event.get("completed", 0) // event["total"]
                if step > last:
                    log.info("Model download %d%%", step * 10)
                    last = step
    raise ValueError("Incomplete model download")
