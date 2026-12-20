"""Append immutable fact partitions, then publish one versioned catalogue."""
from contextlib import contextmanager
import hmac
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import re
import duckdb
from memo import now
from stores import Collision

ROOT = Path(__file__).parent


def sql(name):
    return (ROOT / (name + ".sql")).read_text(encoding="utf-8")


@contextmanager
def database():
    with duckdb.connect(config={"threads": 1, "memory_limit": "180MB"}) as db:
        db.execute(sql("schema"))
        yield db


def load(store, db, directory, parts, tables):
    for group in parts:
        if not re.fullmatch("[0-9a-f]{32}", group):
            raise ValueError("Invalid batch name")
        for table in tables:
            name = group + "-" + table + ".parquet"
            file = directory / name
            file.write_bytes(store.part(name))
            db.execute(f"INSERT INTO {table} SELECT * FROM read_parquet(?)", [str(file)])


def catalogue(store):
    record, revision = store.read("catalogue")
    return record or {"parts": [], "runs": []}, revision


def publish(store, manual=None):
    if manual is not None:
        digest, receipt = manual
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise PermissionError()
        entry, _ = store.read(digest)
        if not entry or not receipt or not hmac.compare_digest(
                entry.get("receipt", "").encode(), receipt.encode()):
            raise PermissionError()
    meta, rev = catalogue(store)
    with TemporaryDirectory() as folder, database() as db:
        load(store, db, Path(folder), meta["parts"], ("documents",))
        known = {row[0] for row in db.execute("SELECT digest FROM documents").fetchall()}
        if manual is not None and digest in known:
            raise FileExistsError("Already published")
        db.execute("DELETE FROM documents")
        fresh = [row for row in store.completed() if row["id"] not in known]
        if manual is not None and not any(r["id"] == digest for r in fresh):
            raise Collision()
        if fresh:
            db.executemany("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?)", [
                [r["id"], r["at"], r["size"], r["tokens"], r["sentences"],
                 r["length"]["mean"], r["length"]["median"], r["length"]["sd"]]
                for r in fresh])
            ranks = [(r["id"], kind, i, term, n)
                     for r in fresh for kind in ("openings", "words")
                     for i, (term, n) in enumerate(r[kind], 1)]
            if ranks:
                db.executemany("INSERT INTO terms VALUES (?,?,?,?,?)", ranks)
            part = uuid4().hex
            for table in ("documents", "terms"):
                name = part + "-" + table + ".parquet"
                file = Path(folder) / name
                db.table(table).write_parquet(str(file), compression="zstd")
                store.write_part(name, file.read_bytes())
            meta["parts"].append(part)
        run = dict(at=now(), via="Manual" if manual is not None else "Timer",
                   added=len(fresh), total=len(known) + len(fresh))
        meta["runs"] = [run, *meta["runs"][:11]]
        store.put("catalogue", meta, rev)
        return run


def report(store):
    meta, _ = catalogue(store)
    with TemporaryDirectory() as folder, database() as db:
        load(store, db, Path(folder), meta["parts"], ("documents", "terms"))
        cursor = db.execute(sql("overview"))
        results = dict(zip([col[0] for col in cursor.description], cursor.fetchone()))
        for kind in ("words", "openings"):
            results['words_list' if kind == 'words' else kind] = db.execute(sql("rankings"), [kind]).fetchall()
        results["documents"] = db.execute(sql("distribution")).fetchall()
        results["runs"] = meta["runs"]
        results["batches"] = len(meta["parts"])
        return results
