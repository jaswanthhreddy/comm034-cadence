"""Reproducible synthetic workload. Use only on your own local or hosted instance."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter
from urllib.parse import urlsplit
import requests

PLACES = ["inlet", "garden", "station", "quay", "meadow", "orchard", "ridge", "bridge", "heath"]


def passage(i, seed):
    rng = Random(715+i+seed*100)
    place = PLACES[i]
    nouns = ["finch", "gate", "mist", "willow", "lamp", "path", "stone", "cloud", place, place]
    day = ["At dawn", "Before sunrise", "Later", "In the evening", "Once", "Sometimes"]
    parts = []
    for _ in range(1900 + i*230):
        x, y = rng.sample(nouns, 2)
        parts.append(rng.choice([
            f"The {x} was quiet.",
            f"{rng.choice(day)} we turned towards the {place} to look for the {y}.",
            f"Beyond the {x} a narrow strip of light caught the {y} near the {place}.",
            f"Who noticed the {x}?",
            f"Look at the {y}!",
            f"We watched the {x} from the {place} until the last of the light faded from the valley."
        ]))
    return " ".join(parts).encode("utf-8")


def conduct(url, target, seed):
    url = url.rstrip("/")
    u = urlsplit(url)
    if not ((u.scheme == "http" and u.hostname == "127.0.0.1") or
            (u.scheme == "https" and (u.hostname or "").startswith("cadence-") and
             u.hostname.endswith(".azurewebsites.net"))) or u.username or u.query or u.path:
        raise ValueError("Expected the project's origin")
    target.mkdir(parents=True, exist_ok=False)
    rows, summary, seen = [], [], {}
    items = [(name, passage(i,seed)) for i,name in enumerate(PLACES)]

    def upload(task):
        filename, data = task
        start = perf_counter()
        res = requests.post(url+"/measure", files={"text":(filename,data)},
                            headers={"X-Cadence":"1"}, allow_redirects=False,
                            data={"metric":["length","words","openings"]}, timeout=100)
        elapsed = round(1000*(perf_counter()-start),2)
        if res.status_code != 200:
            raise RuntimeError(f"HTTP {res.status_code} at {filename}")
        r = res.json()
        assert r["id"] == hashlib.sha256(data).hexdigest()
        stable = {k:r[k] for k in ["at","id","words","openings","tokens","sentences","length","trace"]}
        assert stable == seen.setdefault(r["id"],stable)
        return dict(name=filename, digest=r["id"], size=len(data), hit=r["reused"],
                    server_ms=r["ms"], elapsed_ms=elapsed, words=r["tokens"],
                    sentences=r["sentences"])

    def batch(label, texts, workers, repeat=False):
        tasks = [(name+("-duplicate" if repeat else "")+".txt", body) for name,body in texts]
        start = perf_counter()
        with ThreadPoolExecutor(workers) as pool:
            out = list(pool.map(upload, tasks))
        duration = round(perf_counter()-start,3)
        rows.extend(dict(case=label,workers=workers,**x) for x in out)
        result = dict(case=label, count=len(out), workers=workers, seconds=duration,
                      hits=sum(x["hit"] for x in out),
                      server=round(median(x["server_ms"] for x in out),3))
        if repeat:
            assert result["hits"] == len(out)
        print(result, flush=True)
        summary.append(result)
        with (target/"timings.csv").open("w",newline="",encoding="utf8") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (target/"batches.json").write_text(json.dumps(summary,indent=2),encoding="utf8")

    batch("single",items[:1],1)
    batch("renamed",items[:1],1,True)
    batch("initial",items[1:],4)
    for i,order in enumerate([(4,1),(1,4),(4,1)],1):
        for workers in order:
            batch(f"warm-{i}-{workers}",items[1:],workers,True)
    print("Paired results verified.",len(rows),"requests",len(seen),"distinct texts")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("origin")
    parser.add_argument("output",type=Path)
    parser.add_argument("--seed",type=int,default=0)
    args=parser.parse_args()
    conduct(args.origin,args.output,args.seed)
