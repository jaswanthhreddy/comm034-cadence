"""Conditional creation for claims, compare-and-swap for recovery and publication."""
import json
import os
from pathlib import Path
import sqlite3
from contextlib import closing
from uuid import uuid4


class Collision(Exception):
    pass


class Disk:
    def __init__(self, directory):
        self.home = Path(directory)
        self.home.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.execute("CREATE TABLE IF NOT EXISTS items(k TEXT PRIMARY KEY, v BLOB, rev TEXT)")

    def connect(self):
        return sqlite3.connect(self.home / "local.db", isolation_level=None, timeout=15)

    def read(self, key):
        with closing(self.connect()) as db:
            row = db.execute("SELECT v,rev FROM items WHERE k=?", (key,)).fetchone()
        return (json.loads(row[0]), row[1]) if row else (None, None)

    def put(self, key, data, version=None):
        new = uuid4().hex
        with closing(self.connect()) as db:
            encoded = json.dumps(data)
            if version is None:
                hit = db.execute("INSERT OR IGNORE INTO items VALUES (?,?,?)", (key, encoded, new))
            else:
                hit = db.execute("UPDATE items SET v=?,rev=? WHERE k=? AND rev=?",
                                 (encoded, new, key, version))
            if hit.rowcount != 1:
                raise Collision()
        return new

    def completed(self):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT v FROM items WHERE length(k)=64").fetchall()
        return [x for (v,) in rows if "tokens" in (x := json.loads(v))]

    def write_part(self, name, content):
        with (self.home / name).open("xb") as h:
            h.write(content)

    def part(self, name):
        return (self.home / name).read_bytes()


class Azure:
    def __init__(self, name):
        from azure.identity import ManagedIdentityCredential
        from azure.data.tables import TableClient
        from azure.storage.blob import ContainerClient
        auth = ManagedIdentityCredential(client_id=os.environ["CADENCE_CLIENT"])
        self.table = TableClient(f"https://{name}.table.core.windows.net",
                                 "Cadence", credential=auth)
        self.bucket = ContainerClient(f"https://{name}.blob.core.windows.net",
                                      "analytics", credential=auth)

    def read(self, key):
        from azure.core.exceptions import ResourceNotFoundError
        try:
            entry = self.table.get_entity(key[:2], key)
        except ResourceNotFoundError:
            return None, None
        return json.loads(entry["Body"]), entry.metadata["etag"]

    def put(self, key, data, version=None):
        from azure.core import MatchConditions
        from azure.core.exceptions import HttpResponseError
        ent = dict(PartitionKey=key[:2], RowKey=key, Complete="tokens" in data,
                   Body=json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        try:
            if version is None:
                result = self.table.create_entity(ent)
            else:
                result = self.table.update_entity(ent, etag=version,
                                    match_condition=MatchConditions.IfNotModified)
        except HttpResponseError as err:
            if err.status_code in (409, 412):
                raise Collision() from err
            raise
        return result["etag"]

    def completed(self):
        return (json.loads(row["Body"]) for row in
                self.table.query_entities("Complete eq true", select=["Body"]))

    def write_part(self, name, content):
        self.bucket.upload_blob(name, content, overwrite=False)

    def part(self, name):
        return self.bucket.download_blob(name).readall()
