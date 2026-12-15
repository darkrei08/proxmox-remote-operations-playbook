"""Versioned Document Pack contract (Stage 5, #248).

A pack is a small declarative dict provisioning Paperless objects
(document types, tags, custom fields) plus validated declarative
metadata (classification rules, extraction schemas, storage roles,
metadata-field ownership, workflows, compatibility). Extraction
itself stays in the core modules; packs only declare and provision.

plan/apply/check are idempotent and attribute-aware: an existing
object with wrong attributes is drift/conflict, never a silent
skip. Partial failures stop and report completed work; concurrent
applies converge through paginated re-read after a failed POST.
Deployment identity is explicit: apply/check refuse a tenant
mismatch before any API call (QA-04 fail-closed spirit).

Documented limit: document_types[].custom_fields linkage and
classification-rule tag lists are validated pack metadata, NOT
sent to Paperless (no in-repo evidence for the 3.5.1 serializer
shape); only name/match/data_type are materialized.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(
        name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


paperless_api = _load("paperless_api", "paperless_api.py")
_api = paperless_api._api

SCHEMA_VERSION = 1
SUPPORTED_PAPERLESS = "3.5.1"
_ALLOWED_KEYS = {
    "schema_version", "pack_id", "tenant_boundary_class", "compatibility",
    "document_types", "tags", "custom_fields", "classification_rules",
    "extraction_schemas", "storage_roles", "metadata_fields", "workflows",
}
_DATA_TYPES = {"string", "int", "float", "boolean", "date",
               "money", "url", "file", "document_link"}
_STORAGE_ROLE_KEYS = {"originals", "source_drop", "archive_destination",
                      "export_destination"}
_ENDPOINTS = (("custom_fields", "/api/custom_fields/"),
              ("document_types", "/api/document_types/"),
              ("tags", "/api/tags/"))


def _rows(pack, key, allowed, required):
    rows = pack.get(key, [])
    if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
        raise ValueError(f"{key} must be a list of objects")
    names = []
    for r in rows:
        extra = set(r) - allowed
        if extra:
            raise ValueError(f"{key} entry has unsupported keys: {sorted(extra)}")
        for field in required:
            if not isinstance(r.get(field), str) or not r.get(field):
                raise ValueError(f"{key} entry missing {field}: {r!r}")
        names.append(r["name"])
    if len(names) != len(set(names)):
        raise ValueError(f"duplicate names in {key}")
    return rows, set(names)


def validate_pack(pack):
    """Raise ValueError on any unsupported, dangling, or unsafe shape."""
    if not isinstance(pack, dict):
        raise ValueError("pack must be an object")
    unknown = set(pack) - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"unsupported pack keys: {sorted(unknown)}")
    if type(pack.get("schema_version")) is not int or pack.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(
            f"unsupported schema_version: {pack.get('schema_version')!r}")
    tenant = pack.get("tenant_boundary_class")
    if not isinstance(tenant, str) or not tenant.strip() or "|" in tenant:
        raise ValueError("tenant_boundary_class_required")
    if not isinstance(pack.get("pack_id"), str) or not pack.get("pack_id"):
        raise ValueError("pack_id_required")
    compat = pack.get("compatibility")
    if not isinstance(compat, dict) or compat.get("paperless") != SUPPORTED_PAPERLESS:
        raise ValueError(
            f"compatibility.paperless must equal {SUPPORTED_PAPERLESS!r} "
            f"(got {(compat or {}).get('paperless')!r})")

    _dts, type_names = _rows(pack, "document_types",
                             {"name", "match", "custom_fields"}, ("name",))
    _cfs, cf_names = _rows(pack, "custom_fields",
                           {"name", "data_type"}, ("name", "data_type"))
    for cf in _cfs:
        if cf["data_type"] not in _DATA_TYPES:
            raise ValueError(
                f"unsupported custom_field data_type: {cf['data_type']!r}")
    for dt in _dts:
        if dt.get("custom_fields") is not None and (
                not isinstance(dt["custom_fields"], list)
                or any(not isinstance(x, str) or not x
                       for x in dt["custom_fields"])):
            raise ValueError("document_types.custom_fields must be list of strings")
        for cf_name in dt.get("custom_fields") or []:
            if cf_name not in cf_names:
                raise ValueError(
                    f"document_type {dt['name']!r} references undeclared "
                    f"custom field: {cf_name!r}")
    tags = pack.get("tags") or []
    if not isinstance(tags, list) or any(
            not isinstance(t, str) or not t for t in tags):
        raise ValueError("tags must be a list of non-empty strings")
    if len(tags) != len(set(tags)):
        raise ValueError("duplicate names in tags")
    if not (_dts or _cfs or tags):
        raise ValueError("empty pack: nothing to provision")

    rules, _ = _rows(pack, "classification_rules",
                     {"name", "document_type", "tags", "match"}, ("name",))
    for rule in rules:
        if rule.get("document_type") not in type_names:
            raise ValueError(
                f"classification rule references unknown document_type: "
                f"{rule.get('document_type')!r}")
        if rule.get("tags") is not None and (
                not isinstance(rule["tags"], list)
                or any(not isinstance(x, str) or not x for x in rule["tags"])):
            raise ValueError("classification_rules.tags must be list of strings")
        for tag in rule.get("tags") or []:
            if tag not in tags:
                raise ValueError(
                    f"classification rule references undeclared tag: {tag!r}")
    schemas, _ = _rows(pack, "extraction_schemas",
                       {"name", "document_type", "fields"}, ("name",))
    for schema in schemas:
        if schema.get("document_type") not in type_names:
            raise ValueError(
                f"extraction schema references unknown document_type: "
                f"{schema.get('document_type')!r}")
        if (not isinstance(schema.get("fields"), list)
                or not schema["fields"]
                or any(not isinstance(x, str) or not x for x in schema["fields"])):
            raise ValueError(f"extraction schema {schema['name']!r} has no fields")
    storage = pack.get("storage_roles") or {}
    if not isinstance(storage, dict):
        raise ValueError("storage_roles must be an object")
    for role, value in storage.items():
        if role not in _STORAGE_ROLE_KEYS:
            raise ValueError(f"unsupported storage role: {role!r}")
        if not isinstance(value, str) or not value:
            raise ValueError(f"storage role {role!r} needs a non-empty value")
    fields_meta = pack.get("metadata_fields") or {}
    if not isinstance(fields_meta, dict):
        raise ValueError("metadata_fields must be an object")
    for field, meta in fields_meta.items():
        if field not in cf_names:
            raise ValueError(
                f"metadata field {field!r} is not a declared custom field")
        if not isinstance(meta, dict) or not meta.get("owner"):
            raise ValueError(f"metadata field {field!r} missing owner")
    workflows, _ = _rows(pack, "workflows", {"name", "steps"}, ("name",))
    for wf in workflows:
        if (not isinstance(wf.get("steps"), list) or not wf["steps"]
                or any(not isinstance(x, str) or not x for x in wf["steps"])):
            raise ValueError(f"workflow {wf['name']!r} has no steps")
    return pack


def _state_of(source):
    """Accept a stub/client object with .state or a plain state dict."""
    return source.state if hasattr(source, "state") else source


def _desired(pack):
    """(endpoint_key, endpoint, name, body) rows in provisioning order."""
    rows = []
    for cf in pack.get("custom_fields", []):
        rows.append(("custom_fields", "/api/custom_fields/", cf["name"],
                     {"name": cf["name"], "data_type": cf["data_type"]}))
    for dt in pack.get("document_types", []):
        body = {"name": dt["name"]}
        if dt.get("match"):
            body["match"] = dt["match"]
        rows.append(("document_types", "/api/document_types/",
                     dt["name"], body))
    for tag in pack.get("tags", []):
        rows.append(("tags", "/api/tags/", tag, {"name": tag}))
    return rows


def _conforms(key, desired_body, existing):
    if existing is None or existing.get("name") != desired_body.get("name"):
        return False
    if key == "custom_fields":
        return existing.get("data_type") == desired_body.get("data_type")
    if key == "document_types" and desired_body.get("match"):
        return existing.get("match") == desired_body["match"]
    return True


def plan_pack(pack, state_source, *, expected_tenant=None):
    """Pure plan: create/skip/conflict per desired object; no API calls.

    Tenant note: state_source carries no deployment identity; pass
    expected_tenant to refuse a pack for a different tenant.
    """
    validate_pack(pack)
    if expected_tenant is not None:
        _guard_tenant(pack, expected_tenant)
    state = _state_of(state_source)
    actions = []
    for key, _endpoint, name, body in _desired(pack):
        existing = (state.get(key) or {}).get(name)
        if existing is None:
            action = "create"
        elif _conforms(key, body, existing):
            action = "skip"
        else:
            action = "conflict"
        actions.append({"kind": key, "name": name, "action": action})
    return actions


def _fetch_endpoint(base, token, endpoint):
    items = {}
    page = 1
    while page <= 1000:
        listing = _api(base, token, "GET", f"{endpoint}?page={page}")
        if not isinstance(listing, dict):
            raise ValueError(f"malformed listing for {endpoint}")
        for item in listing.get("results", []):
            items[item.get("name")] = item
        if not listing.get("next"):
            break
        page += 1
    else:
        raise ValueError(f"pagination unbounded for {endpoint}")
    return items


def _fetch_state(base, token):
    return {key: _fetch_endpoint(base, token, endpoint)
            for key, endpoint in _ENDPOINTS}


def _guard_tenant(pack, expected_tenant):
    validate_pack(pack)
    if pack["tenant_boundary_class"] != expected_tenant:
        raise ValueError(
            "cross_deployment_refused: pack tenant "
            f"{pack['tenant_boundary_class']!r} != expected "
            f"{expected_tenant!r}")


class _DriftError(ValueError):
    pass


def _ensure(base, token, endpoint, name, body, state, key):
    """Create unless a conforming object exists; re-read after failure."""
    existing = (state.get(key) or {}).get(name)
    if existing is not None:
        if _conforms(key, body, existing):
            return "skip"
        raise _DriftError(f"existing {key} {name!r} does not conform")
    try:
        _api(base, token, "POST", endpoint, body)
        return "create"
    except Exception as post_exc:
        try:
            fresh = _fetch_endpoint(base, token, endpoint)
        except Exception:
            raise post_exc
        if _conforms(key, body, fresh.get(name)):
            return "skip"
        raise post_exc


def apply_pack(base, token, pack, *, expected_tenant):
    """Provision idempotently; partial failure reports and stops."""
    _guard_tenant(pack, expected_tenant)
    state = _fetch_state(base, token)
    applied, skipped = [], []
    for key, endpoint, name, body in _desired(pack):
        try:
            outcome = _ensure(base, token, endpoint, name, body, state, key)
        except Exception as exc:
            return {"state": "partial", "applied": applied,
                    "skipped": skipped,
                    "failed": {"kind": key, "name": name,
                               "error": f"{type(exc).__name__}: {exc}"}}
        (applied if outcome == "create" else skipped).append(
            {"kind": key, "name": name})
    return {"state": "applied", "applied": applied, "skipped": skipped}


def check_pack(base, token, pack, *, expected_tenant):
    """Read-only drift check: ok only when every object exists conforming."""
    _guard_tenant(pack, expected_tenant)
    state = _fetch_state(base, token)
    missing, drift = [], []
    for key, _e, name, body in _desired(pack):
        existing = (state.get(key) or {}).get(name)
        if existing is None:
            missing.append(f"{key}:{name}")
        elif not _conforms(key, body, existing):
            drift.append(f"{key}:{name}")
    return {"ok": not missing and not drift, "missing": missing,
            "drift": drift}
