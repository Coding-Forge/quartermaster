"""Bounded no-retry Government transports. No discovery, CLI or default identity.

Cloud/native modules are imported only inside explicit construction/connection.
HTTP uses fixed REST APIs instead of SDK default policies (retry/redirect/cache).
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import math
import re
import struct
from threading import Lock
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from urllib.parse import quote, urlencode
from uuid import UUID, uuid4

from .contracts import (
    Checkpoint, Failure, Head, Snapshot, b64, canonical, decode, document, parse,
    checkpoint_domain, require, signing_bytes, unb64,
)


class Http:
    def __init__(self, budget, client=None):
        import httpx

        self.budget = budget
        self.client = client or httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=0),
            follow_redirects=False, trust_env=False, timeout=15,
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
        )
        self.closed = False

    async def request(self, method, url, *, headers=None, content=None, limit=65536, accepted=(200,)):
        timeout = self.budget.remaining()
        headers = {"Accept-Encoding": "identity", **(headers or {})}
        try:
            async with asyncio.timeout(timeout):
                async with self.client.stream(method, url, headers=headers, content=content,
                                              timeout=timeout, follow_redirects=False) as response:
                    require(response.headers.get("content-encoding", "identity") == "identity",
                            502, "downstream-format")
                    raw = bytearray()
                    async for chunk in response.aiter_raw(chunk_size=min(16384, limit + 1)):
                        require(len(raw) + len(chunk) <= limit, 502, "downstream-capacity")
                        raw.extend(chunk)
                    require(response.status_code in accepted, 409 if response.status_code == 412 else 503,
                            "conditional-conflict" if response.status_code == 412 else "downstream-unavailable")
                    self.budget.check()
                    return response.status_code, dict(response.headers), bytes(raw)
        except Failure:
            raise
        except TimeoutError:
            raise Failure(504, "deadline") from None
        except Exception:
            raise Failure(503, "downstream-unavailable") from None

    async def close(self):
        if not self.closed:
            async with asyncio.timeout(self.budget.remaining()):
                await self.client.aclose()
            self.closed = True


class Tokens:
    """Request-local certificate credentials, deliberately no refresh/retry cache."""

    def __init__(self, root, budget, http):
        self.root, self.budget, self.http = root, budget, http

    async def token(self, client, scope, *, assertion=None, approved_ontology_scope=None):
        import jwt
        from cryptography.hazmat.primitives import hashes

        now = self.budget.check()
        cert, _ = client.check()
        require(cert.not_valid_before_utc <= now < cert.not_valid_after_utc,
                503, "credential-unavailable")
        endpoint = f"https://login.microsoftonline.us/{client.tenant_id}/oauth2/v2.0/token"
        timestamp = int(time.time())
        proof = jwt.encode(
            {"aud": endpoint, "iss": str(client.client_id), "sub": str(client.client_id),
             "jti": str(uuid4()), "nbf": timestamp - 1, "iat": timestamp, "exp": timestamp + 60},
            client.private_key_pem, algorithm="RS256",
            headers={"x5t": b64(cert.fingerprint(hashes.SHA1()))},
        )
        fields = {
            "client_id": str(client.client_id), "scope": scope,
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": proof,
        }
        if assertion is None:
            require(client is self.root.witness_client
                    and scope in (self.root.storage_scope, self.root.vault_scope),
                    403, "delegation-denied")
            fields["grant_type"] = "client_credentials"
        else:
            require(client is self.root.obo_client and (
                scope == self.root.sql_scope or (
                    approved_ontology_scope == scope
                    and re.fullmatch(r"api://[0-9a-f-]{36}/\.default", scope) is not None)),
                    403, "delegation-denied")
            fields.update(grant_type="urn:ietf:params:oauth:grant-type:jwt-bearer",
                          requested_token_use="on_behalf_of", assertion=assertion)
        _, _, raw = await self.http.request(
            "POST", endpoint, headers={"Content-Type": "application/x-www-form-urlencoded"},
            content=urlencode(fields).encode(), limit=32768,
        )
        # Access tokens exceed ordinary document string limits. Never persist them.
        import json

        try:
            result = json.loads(raw)
            token = result["access_token"]
            require(isinstance(token, str) and 1 <= len(token) <= 24576
                    and result.get("token_type", "").lower() == "bearer"
                    and type(result.get("expires_in")) is int and result["expires_in"] > 60,
                    403, "delegation-denied")
            return token
        except (ValueError, KeyError, TypeError):
            raise Failure(403, "delegation-denied") from None


class Human:
    def __init__(self, tenant_id, oid, assertion, expires, not_before=0, issued=0):
        self.tenant_id, self.oid, self.assertion, self.expires = tenant_id, oid, assertion, expires
        self.not_before, self.issued = not_before, issued

    def recheck(self, budget):
        now = budget.check()
        require(now.timestamp() + 1 < self.expires
                and now.timestamp() - 1 >= max(self.not_before, self.issued),
                401, "human-assertion-invalid")


def authenticate(root, budget, assertion, *, approved_oids=None):
    """Pinned Government issuer/JWT keys; never performs OIDC discovery."""
    import jwt

    try:
        require(isinstance(assertion, str) and 1 <= len(assertion) <= 24576,
                401, "human-assertion-invalid")
        header = jwt.get_unverified_header(assertion)
        require(header.get("alg") == "RS256" and header.get("kid") in root.human_signing_keys
                and not any(k in header for k in ("jku", "x5u", "jwk", "crit")),
                401, "human-assertion-invalid")
        claims = jwt.decode(
            assertion, root.human_signing_keys[header["kid"]], algorithms=["RS256"],
            audience=root.api_audience,
            issuer=f"https://login.microsoftonline.us/{root.tenant_id}/v2.0",
            options={"require": ["iss", "aud", "exp", "nbf", "iat", "tid", "oid", "azp", "scp"]},
            leeway=0,
        )
        require(claims["tid"] == str(root.tenant_id)
                and claims["azp"] in root.approved_clients
                and isinstance(claims["scp"], str) and root.delegated_scope in claims["scp"].split()
                and claims.get("idtyp") != "app" and "roles" not in claims,
                401, "human-assertion-invalid")
        oid = UUID(claims["oid"])
        require(str(oid) == claims["oid"], 401, "human-assertion-invalid")
        # Protected role bindings permit verification only, never head reservation.
        require(oid in (root.preliminary_operator_oids if approved_oids is None else approved_oids),
                403, "preliminary-admission-denied")
        require(all(type(claims[k]) is int for k in ("exp", "nbf", "iat")),
                401, "human-assertion-invalid")
        human = Human(root.tenant_id, oid, assertion, claims["exp"], claims["nbf"], claims["iat"])
        human.recheck(budget)
        return human
    except Failure:
        raise
    except Exception:
        raise Failure(401, "human-assertion-invalid") from None


class Blobs:
    def __init__(self, root, budget, http, token, *, ontology=None):
        self.root, self.budget, self.http, self.token = root, budget, http, token
        self.ontology = ontology
        self.ontology_objects = {}

    def headers(self):
        return {
            "Authorization": "Bearer " + self.token,
            "x-ms-version": "2023-11-03",
            "x-ms-date": format_datetime(datetime.now(timezone.utc), usegmt=True),
        }

    def slot(self, sequence):
        require(type(sequence) is int and 1 <= sequence <= 128)
        return self.root.namespace + f"{sequence:03d}.json"

    def ledger_url(self, name):
        return f"{self.root.ledger_account}/{self.root.ledger_container}/{quote(name, safe='/')}"

    @property
    def head_url(self):
        return f"{self.root.head_account}/{self.root.head_container}/{quote(self.root.head_name, safe='/')}"

    async def head(self):
        status, headers, raw = await self.http.request(
            "GET", self.head_url, headers=self.headers(), accepted=(200, 404),
        )
        if status == 404:
            return None, None
        require(bool(headers.get("etag")))
        try:
            value = parse(Head, decode(raw))
            require(canonical(value) == raw)
        except (ValueError, Failure):
            raise Failure(502, "integrity-mismatch") from None
        return value, headers["etag"]

    async def cas(self, head, etag):
        self.budget.check()
        headers = self.headers()
        headers.update({"x-ms-blob-type": "BlockBlob", "Content-Type": "application/json",
                        **({"If-Match": etag} if etag else {"If-None-Match": "*"})})
        _, response, _ = await self.http.request(
            "PUT", self.head_url, headers=headers, content=canonical(head), accepted=(201,),
        )
        require(bool(response.get("etag")))
        return response["etag"]

    async def inventory(self):
        """Include versions, snapshots, deleted and uncommitted objects; reject extras.

        Container-level locked inheritance is checked on every scan, before any
        create. Individual slot protection is checked on each GET as well.
        """
        base = f"{self.root.ledger_account}/{self.root.ledger_container}"
        _, headers, _ = await self.http.request(
            "HEAD", base + "?restype=container", headers=self.headers(),
        )
        require(headers.get("x-ms-has-immutability-policy") == "true"
                and headers.get("x-ms-immutable-storage-with-versioning-enabled") == "true",
                502, "immutable-protection-mismatch")
        names, marker = [], ""
        for _ in range(16):
            self.budget.page()
            query = urlencode({
                "restype": "container", "comp": "list", "prefix": self.root.namespace,
                "include": "snapshots,versions,deleted,uncommittedblobs,immutabilitypolicy,legalhold",
                "maxresults": str(129 - len(names)), "marker": marker,
            })
            _, _, raw = await self.http.request(
                "GET", base + "?" + query, headers=self.headers(), limit=262144,
            )
            require(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw)
            try:
                listing = ET.fromstring(raw)
                require(listing.tag == "EnumerationResults")
                require(all(child.tag == "Blob" for child in listing.findall("./Blobs/*")))
                for blob in listing.findall("./Blobs/Blob"):
                    name = blob.findtext("Name")
                    require(isinstance(name, str) and len(name) <= 128
                            and name not in names and blob.find("Snapshot") is None
                            and blob.findtext("Deleted") not in ("true", "True")
                            and blob.findtext("IsCurrentVersion") in (None, "true")
                            and (blob.find("VersionId") is None
                                 or blob.findtext("IsCurrentVersion") == "true")
                            and blob.findtext("./Properties/BlobType") == "BlockBlob")
                    names.append(name)
                    require(len(names) <= 128)
                # Prefix placeholders or any unrecognized object are not ignored.
                require(not listing.findall("./Blobs/BlobPrefix"))
                marker = listing.findtext("NextMarker") or ""
                require(len(marker) <= 1024)
            except ET.ParseError:
                raise Failure(502, "integrity-mismatch") from None
            if not marker:
                break
        else:
            raise Failure(502, "inventory-incomplete")
        slots = [name for name in names if re.fullmatch(
            re.escape(self.root.namespace) + r"[0-9]{3}\.json", name)]
        extras = set(names) - set(slots)
        require(not extras or self.ontology is not None, 502, "unexpected-immutable-object")
        require(sorted(slots) == [self.slot(i) for i in range(1, len(slots) + 1)])
        checkpoints, total = [], 0
        for name in sorted(slots):
            checkpoint, size = await self.read_slot(name)
            total += size
            require(total <= 8 * 1024 * 1024, 502, "inventory-capacity")
            checkpoints.append(checkpoint)
        self.ontology_objects = {}
        for name in sorted(extras):
            require(self.ontology.accepts_name(self.root, name), 502, "unexpected-immutable-object")
            version = self.ontology.expected_version(self.root, name, checkpoints)
            raw, version = await self.read_ontology_object(name, version=version)
            self.ontology_objects[name] = (raw, version)
        return checkpoints

    async def read_ontology_object(self, name, *, version=None):
        require(self.ontology is not None and self.ontology.accepts_name(self.root, name),
                503, "ontology-extension-unqualified")
        suffix = "?" + urlencode({"versionid": version}) if version is not None else ""
        _, headers, raw = await self.http.request(
            "GET", self.ledger_url(name) + suffix, headers=self.headers(),
            limit=self.ontology.maximum_object_bytes,
        )
        try:
            until = parsedate_to_datetime(headers["x-ms-immutability-policy-until-date"])
        except (KeyError, ValueError):
            raise Failure(502, "immutable-protection-mismatch") from None
        actual_version = headers.get("x-ms-version-id")
        require(headers.get("x-ms-immutability-policy-mode", "").lower() == "locked"
                and until.tzinfo is not None and until >= self.ontology.retained_until
                and type(actual_version) is str and 0 < len(actual_version) <= 1024
                and (version is None or actual_version == version),
                502, "immutable-protection-mismatch")
        self.budget.inventory(len(raw))
        return raw, actual_version

    async def create_ontology_object(self, name, raw):
        require(self.ontology is not None and self.ontology.accepts_name(self.root, name)
                and type(raw) is bytes and 0 < len(raw) <= self.ontology.maximum_object_bytes,
                503, "ontology-extension-unqualified")
        headers = self.headers()
        headers.update({"If-None-Match": "*", "x-ms-blob-type": "BlockBlob",
                        "Content-Type": "application/octet-stream"})
        _, response, _ = await self.http.request(
            "PUT", self.ledger_url(name), headers=headers, content=raw, accepted=(201,),
        )
        version = response.get("x-ms-version-id")
        require(type(version) is str and bool(version), 502, "immutable-protection-mismatch")
        actual, retained_version = await self.read_ontology_object(name, version=version)
        require(actual == raw and retained_version == version)
        return version

    async def read_slot(self, name):
        _, headers, raw = await self.http.request(
            "GET", self.ledger_url(name), headers=self.headers(), limit=65536,
        )
        try:
            until = parsedate_to_datetime(headers["x-ms-immutability-policy-until-date"])
        except (KeyError, ValueError):
            raise Failure(502, "immutable-protection-mismatch") from None
        required_until = self.ontology.retained_until if self.ontology is not None else self.root.end
        require(headers.get("x-ms-immutability-policy-mode", "").lower() == "locked"
                and until.tzinfo is not None and until >= required_until,
                502, "immutable-protection-mismatch")
        try:
            checkpoint = parse(Checkpoint, decode(raw))
            require(canonical(checkpoint) == raw)
        except (ValueError, Failure):
            raise Failure(502, "integrity-mismatch") from None
        self.budget.inventory(len(raw))
        return checkpoint, len(raw)

    async def create(self, checkpoint):
        self.budget.check()
        headers = self.headers()
        # No per-object immutability setting: the independently locked container
        # MUST protect the object from the instant of creation.
        headers.update({"If-None-Match": "*", "x-ms-blob-type": "BlockBlob",
                        "Content-Type": "application/json"})
        await self.http.request(
            "PUT", self.ledger_url(self.slot(checkpoint.event.sequence)),
            headers=headers, content=canonical(checkpoint, 65536), accepted=(201,),
        )
        readback, _ = await self.read_slot(self.slot(checkpoint.event.sequence))
        require(readback == checkpoint)


class VaultSigner:
    def __init__(self, root, budget, http, token):
        self.root, self.budget, self.http, self.token = root, budget, http, token

    async def sign(self, value):
        self.budget.check()
        data = hashlib.sha256(signing_bytes(checkpoint_domain(value), value)).digest()
        _, _, raw = await self.http.request(
            "POST", self.root.signing_key_uri + "/sign?api-version=7.4",
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
            content=canonical({"alg": "PS256", "value": b64(data)}),
        )
        result = decode(raw)
        require(result.get("kid") == self.root.signing_key_uri
                and isinstance(result.get("value"), str))
        signature = result["value"]
        require(len(unb64(signature)) == 384)
        self.root.signing_key.verify(signature, signing_bytes(checkpoint_domain(value), value))
        return signature


class _NativeConnectOwner:
    """Own a dispatched native connect until handoff or confirmed disposal.

    Cancellation cannot stop ODBC. Retain owners process-wide while their
    single native worker completes and disposes any late connection. Failed or
    hung closure stays owned and uncertain; it never reopens the provider.
    The persistent startup latch separately prevents authority-serving restart.
    """

    _pending = set()
    _pending_lock = Lock()

    def __init__(self):
        self._lock = Lock()
        self._connection = None
        self._closing_connection = None
        self._executor = None
        self.worker = None
        self.disposal = None
        self.uncertain = False

    def start(self, native):
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="af2-sql-connect")
        with self._pending_lock:
            self._pending.add(self)
        try:
            self.worker = self._executor.submit(native)
        except BaseException:
            self._executor.shutdown(wait=False)
            self._forget()
            raise
        return self.worker

    def own(self, connection):
        # Called immediately after connect returns, before any fallible setup.
        with self._lock:
            self._connection = connection

    def connection(self):
        with self._lock:
            require(not self.uncertain and self._connection is not None,
                    503, "native-closure-uncertain")
            return self._connection

    def handoff(self):
        self._executor.shutdown(wait=False)
        with self._lock:
            require(not self.uncertain, 503, "native-closure-uncertain")
            self._connection = None
        self.worker = None
        self._forget()

    def abandon(self):
        with self._lock:
            if self.uncertain:
                return
            self.uncertain = True
        # One executor serializes creation/setup and disposal. This job remains
        # owned and runnable even if the request task or its event loop exits.
        # Never cancel the native worker or retry an uncertain close.
        try:
            self.disposal = self._executor.submit(self._dispose)
        except BaseException:
            # Retain ownership and sticky uncertainty if disposal could not
            # even be scheduled. Do not mask the request's original failure.
            return

    def _dispose(self):
        # The single worker has finished creation/setup before this job runs.
        # Drop completed exception tracebacks (which could retain token locals).
        self.worker = None
        with self._lock:
            self._closing_connection = self._connection
            self._connection = None
        try:
            if self._closing_connection is not None:
                self._closing_connection.close()
        except BaseException:
            # Keep the object and owner for restricted recovery investigation.
            # Do not log native exception text or clear uncertainty.
            return
        else:
            self._closing_connection = None
            self._forget()
        finally:
            self._executor.shutdown(wait=False)

    def _forget(self):
        with self._pending_lock:
            self._pending.discard(self)


class SqlJournal:
    """Only fixed routines; delegated connection, never caller SQL or session identity."""

    def __init__(self, root, budget, human, connection):
        self.root, self.budget, self.human, self.connection = root, budget, human, connection
        self.closed = False

    @classmethod
    async def connect(cls, root, budget, human, token, *, owner=None):
        timeout = budget.remaining()
        owner = owner or _NativeConnectOwner()

        def native():
            import pyodbc

            pyodbc.pooling = False
            raw = token.encode("utf-16-le")
            connection = pyodbc.connect(
                f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER=tcp:{root.journal_host},1433;"
                f"DATABASE={root.journal_database};Encrypt=yes;TrustServerCertificate=no;"
                "ConnectRetryCount=0;Connection Timeout=15;",
                attrs_before={1256: struct.pack("<I", len(raw)) + raw},
                autocommit=True, timeout=max(1, math.floor(timeout)),
            )
            owner.own(connection)
            connection.timeout = max(1, math.floor(budget.remaining()))

        native_worker = owner.start(native)
        try:
            worker = asyncio.wrap_future(native_worker)
            # Retrieve late failures without leaking exception text or producing
            # an unhandled-future diagnostic after the request has gone away.
            worker.add_done_callback(lambda future: None if future.cancelled() else future.exception())
            async with asyncio.timeout(timeout):
                await asyncio.shield(worker)
                budget.check()
                journal = cls(root, budget, human, owner.connection())
                owner.handoff()
                return journal
        except BaseException:
            owner.abandon()
            # Request-level state survives custom injected session wrappers as
            # well as the production Session, including cancellation before
            # the caller receives a SqlJournal instance.
            budget.native_closure_uncertain = True
            raise

    async def _call(self, routine, event=None):
        self.human.recheck(self.budget)
        queries = {
            "read": "EXEC authority_foundation.VerifyHistory ?, ?, ?, ?",
            "genesis": "EXEC authority_foundation.Genesis ?, ?, ?, ?, ?",
            "prepare": "EXEC authority_foundation.PreparePolicy ?, ?, ?, ?, ?",
            "commit": "EXEC authority_foundation.CommitPolicy ?, ?, ?, ?, ?",
            "abort": "EXEC authority_foundation.AbortPolicy ?, ?, ?, ?, ?",
        }
        require(routine in queries)
        parameters = [str(self.root.tenant_id), str(self.human.oid),
                      str(self.root.epoch), self.root.manifest_hash]
        if event is not None:
            parameters.append(canonical(event, 49152).decode("ascii"))

        def native():
            self.connection.timeout = max(1, math.floor(self.budget.remaining()))
            cursor = self.connection.cursor()
            try:
                cursor.execute(queries[routine], *parameters)
                if routine == "commit":
                    require(cursor.description is not None and len(cursor.description) == 1)
                    rows = cursor.fetchmany(2)
                    require(len(rows) == 1 and isinstance(rows[0][0], str)
                            and len(rows[0][0]) <= 1024 and not cursor.nextset())
                    closure = decode(rows[0][0].encode("ascii"), 1024)
                    if closure == {"closure": "committed"}:
                        return None
                    require(set(closure) == {"closure", "reference", "sha256"}
                            and closure["closure"] == "confirmed-abort")
                    from pydantic import TypeAdapter
                    from .contracts import Hash, Id
                    from .provider import ConfirmedAbort

                    TypeAdapter(Id).validate_python(closure["reference"])
                    TypeAdapter(Hash).validate_python(closure["sha256"])
                    return ConfirmedAbort(closure["reference"], closure["sha256"])
                if routine != "read":
                    return None
                sets = []
                for maximum in (1, 128, 16, 32):
                    require(cursor.description is not None and len(cursor.description) == 1)
                    rows = cursor.fetchmany(maximum + 1)
                    require(len(rows) <= maximum)
                    values = []
                    for row in rows:
                        require(isinstance(row[0], str) and len(row[0]) <= 49152)
                        raw = row[0].encode("ascii")
                        value = decode(raw, 49152)
                        require(canonical(value) == raw)
                        values.append(value)
                    sets.append(values)
                    more = cursor.nextset()
                    if maximum != 32:
                        require(more)
                    else:
                        require(not more)
                return {"state": sets[0][0] if sets[0] else None,
                        "events": sets[1], "policies": sets[2], "receipts": sets[3]}
            finally:
                cursor.close()

        async with asyncio.timeout(self.budget.remaining()):
            value = await asyncio.to_thread(native)
        self.budget.check()
        if routine != "read":
            return value
        try:
            return parse(Snapshot, value)
        except (ValueError, Failure):
            raise Failure(502, "integrity-mismatch") from None

    async def snapshot(self):
        return await self._call("read")

    async def append(self, event):
        return await self._call(event.phase, event)

    async def ontology_intents(self, extension_schema_fingerprint):
        """Bounded additional projection from the SAME delegated journal."""
        self.human.recheck(self.budget)

        def native():
            self.connection.timeout = max(1, math.floor(self.budget.remaining()))
            cursor = self.connection.cursor()
            try:
                cursor.execute(
                    "EXEC authority_foundation.ReadOntologyIntents ?,?,?,?,?",
                    str(self.root.tenant_id), str(self.human.oid),
                    str(self.root.epoch), self.root.manifest_hash, extension_schema_fingerprint,
                )
                expected = ["operation_id", "prepare_sequence", "tenant_id", "oid", "operation",
                            "binding_hash", "request_hash", "intent_hash", "sha256", "length",
                            "intent_bytes"]
                require(cursor.description is not None
                        and [column[0] for column in cursor.description] == expected)
                result, total = [], 0
                while True:
                    row = cursor.fetchone()
                    if row is None:
                        break
                    require(len(result) < 32)
                    value = dict(zip(expected, row))
                    raw = value["intent_bytes"]
                    require(type(raw) is bytes and 0 < len(raw) <= 1048576
                            and type(value["length"]) is int and value["length"] == len(raw))
                    total += len(raw)
                    require(total <= 8 * 1024 * 1024, 502, "inventory-capacity")
                    result.append(value)
                require(not cursor.nextset())
                return result
            finally:
                cursor.close()

        async with asyncio.timeout(self.budget.remaining()):
            result = await asyncio.to_thread(native)
        self.budget.check()
        return result

    async def append_ontology(self, event, *, intent_bytes=None, closure_bytes=None):
        """Closed extension routines, not arbitrary SQL or admin-op aliases."""
        from .contracts import OntologyEvent

        self.human.recheck(self.budget)
        require(isinstance(event, OntologyEvent))
        statements = {
            "prepare": "EXEC authority_foundation.PrepareOntology ?,?,?,?,?,?",
            "commit": "EXEC authority_foundation.CommitOntology ?,?,?,?,?",
            "abort": "EXEC authority_foundation.AbortOntology ?,?,?,?,?,?",
        }
        parameters = [str(self.root.tenant_id), str(self.human.oid), str(self.root.epoch),
                      self.root.manifest_hash, canonical(event, 49152).decode("ascii")]
        if event.phase == "prepare":
            require(type(intent_bytes) is bytes and 0 < len(intent_bytes) <= 1048576
                    and closure_bytes is None)
            parameters.append(intent_bytes)
        elif event.phase == "abort":
            require(type(closure_bytes) is bytes and 0 < len(closure_bytes) <= 1048576
                    and intent_bytes is None)
            parameters.append(closure_bytes)
        else:
            require(intent_bytes is None and closure_bytes is None)

        def native():
            self.connection.timeout = max(1, math.floor(self.budget.remaining()))
            cursor = self.connection.cursor()
            try:
                cursor.execute(statements[event.phase], *parameters)
                while True:
                    require(cursor.description is None)
                    if not cursor.nextset():
                        break
            finally:
                cursor.close()

        async with asyncio.timeout(self.budget.remaining()):
            await asyncio.to_thread(native)
        self.budget.check()

    async def close(self):
        if not self.closed:
            async with asyncio.timeout(self.budget.remaining()):
                await asyncio.to_thread(self.connection.close)
            self.closed = True


class Session:
    """Request-owned clients. Head channel survives pre-release cleanup only."""

    def __init__(self, root, budget, human, *, ontology=None):
        self.root, self.budget, self.human = root, budget, human
        self.work_http = Http(budget)
        self.head_http = Http(budget)
        self.sql = None
        self._connect_owner = None
        self.blobs = self.head_blobs = self.signer = None
        self.ontology = ontology

    @property
    def native_closure_uncertain(self):
        return self._connect_owner is not None and self._connect_owner.uncertain

    async def open(self):
        tokens = Tokens(self.root, self.budget, self.work_http)
        sql_token = await tokens.token(self.root.obo_client, self.root.sql_scope,
                                       assertion=self.human.assertion)
        self._connect_owner = _NativeConnectOwner()
        self.sql = await SqlJournal.connect(self.root, self.budget, self.human, sql_token,
                                            owner=self._connect_owner)
        storage = await tokens.token(self.root.witness_client, self.root.storage_scope)
        vault = await tokens.token(self.root.witness_client, self.root.vault_scope)
        self.blobs = Blobs(self.root, self.budget, self.work_http, storage, ontology=self.ontology)
        self.head_blobs = Blobs(self.root, self.budget, self.head_http, storage, ontology=self.ontology)
        self.signer = VaultSigner(self.root, self.budget, self.work_http, vault)
        return self

    async def cleanup(self):
        if self.sql is not None:
            await self.sql.close()
        await self.work_http.close()

    async def close_head(self):
        await self.head_http.close()
