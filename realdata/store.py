"""Read single signals of single discharges from the public TokaMark store (MAST data).

Only plain numbers are read. Nothing that is downloaded is ever run.
"""

from __future__ import annotations

import itertools
import json
import threading

import numpy as np
import requests
from numcodecs import get_codec

BASE = "https://s3.echo.stfc.ac.uk/mast/tokamark/v1"
_thread = threading.local()


def _get(path: str, tries: int = 5) -> bytes | None:
    if not hasattr(_thread, "session"):
        _thread.session = requests.Session()
    for attempt in range(tries):
        try:
            answer = _thread.session.get(f"{BASE}/{path}", timeout=60)
            if answer.status_code in (403, 404):
                return None  # the store answers this for parts that do not exist
            answer.raise_for_status()
            return answer.content
        except requests.RequestException:
            if attempt == tries - 1:
                raise


class Store:
    """The signals of one discharge. Each is downloaded once, when first asked for."""

    def __init__(self, discharge: int) -> None:
        self.discharge = discharge
        raw = _get(f"{discharge}.zarr/.zmetadata")
        if raw is None:
            raise FileNotFoundError(f"discharge {discharge} is not in the store")
        self.meta = json.loads(raw)["metadata"]
        self._kept: dict[str, np.ndarray | None] = {}

    def __contains__(self, name: str) -> bool:
        return f"{name}/.zarray" in self.meta

    def read(self, name: str) -> np.ndarray | None:
        if name not in self._kept:
            self._kept[name] = self._download(name)
        return self._kept[name]

    def _download(self, name: str) -> np.ndarray | None:
        info = self.meta.get(f"{name}/.zarray")
        if info is None:
            return None
        shape, chunks = info["shape"], info["chunks"]
        codec = get_codec(info["compressor"]) if info["compressor"] else None
        fill = np.nan if info["fill_value"] in ("NaN", None) else info["fill_value"]
        out = np.full(shape, fill, dtype=info["dtype"])
        for index in itertools.product(*(range(-(-s // c)) for s, c in zip(shape, chunks))):
            place = info.get("dimension_separator", ".").join(map(str, index))
            raw = _get(f"{self.discharge}.zarr/{name}/{place}")
            if raw is None:
                continue
            block = np.frombuffer(codec.decode(raw) if codec else raw, info["dtype"])
            block = block.reshape(chunks, order=info["order"])
            here = tuple(slice(i * c, min((i + 1) * c, s))
                         for i, c, s in zip(index, chunks, shape))
            out[here] = block[tuple(slice(0, h.stop - h.start) for h in here)]
        return out
