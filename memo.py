from datetime import datetime, timezone
from hashlib import sha256
from secrets import token_hex
from time import perf_counter, sleep, time
import json
from linguistics import measure
from stores import Collision


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def inspect(store, name, raw, selected):
    begin = perf_counter()
    key = sha256(raw).hexdigest()
    fresh = False
    while True:
        row, version = store.read(key)
        if row and "tokens" in row:
            break
        if perf_counter() - begin > 32:
            raise TimeoutError()
        if row and row.get("until", 0) > time():
            sleep(0.18)
            continue
        try:
            lease = store.put(key, {"until": time()+120}, version)
        except Collision:
            continue
        try:
            metrics = measure(raw)
            row = dict(id=key, name=name, at=now(), size=len(raw),
                       receipt=token_hex(24), **metrics)
            if len(json.dumps(row, ensure_ascii=False).encode("utf-16-le")) > 62000:
                raise ValueError("The longest ranked terms exceed the cache limit.")
        except Exception:
            store.put(key, {"until": 0}, lease)
            raise
        store.put(key, row, lease)
        fresh = True
        break
    output = {k: row[k] for k in ("id", "at", "size", "tokens", "sentences", *selected)}
    if "length" in selected:
        output["trace"] = row["trace"]
    if fresh:
        output["receipt"] = row["receipt"]
    return dict(output, filename=name, reused=not fresh,
                ms=round((perf_counter()-begin)*1000, 2))
