"""
core/engine.py
All 8 script implementations + shared utilities.
Never import from pages/ or views/ here.
"""

import csv
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st


# ──────────────────────────────────────────────────────
#  WORKSPACE
# ──────────────────────────────────────────────────────
def get_workspace() -> str:
    if st.session_state.get("workspace_dir") and os.path.isdir(st.session_state["workspace_dir"]):
        return st.session_state["workspace_dir"]
    d = tempfile.mkdtemp(prefix="dora_")
    st.session_state["workspace_dir"] = d
    return d


def wp(*parts) -> str:
    return os.path.join(get_workspace(), *parts)


# ──────────────────────────────────────────────────────
#  LOGGING
# ──────────────────────────────────────────────────────
def log(level: str, msg: str):
    now = datetime.now()
    st.session_state.setdefault("pipeline_log", []).append(
        {"level": level, "msg": msg, "ts": now.strftime("%H:%M:%S")}
    )


def log_run(script_name: str, files_processed: int, files_changed: int, duration_sec: float):
    now = datetime.now()
    st.session_state.setdefault("run_history", []).append({
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
        "script": script_name,
        "files_processed": files_processed,
        "files_changed": files_changed,
        "duration_sec": round(duration_sec, 2),
    })


def clear_log():
    st.session_state["pipeline_log"] = []


# ──────────────────────────────────────────────────────
#  TYPE HELPERS
# ──────────────────────────────────────────────────────
def replace_empty(v):
    return None if v in ("", "null", None) else v


def to_float(v):
    try:
        f = float(v)
        return None if f == 0.0 else round(f, 4)
    except (ValueError, TypeError):
        return None


def to_int(v):
    try:
        i = int(v)
        return None if i == 0 else i
    except (ValueError, TypeError):
        return None


DATE_RE = re.compile(
    r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])"
    r"(T(0[0-9]|1[0-9]|2[0-3]):[0-5]\d:[0-5]\d)?$"
)


def valid_date(s: str) -> bool:
    if not DATE_RE.match(s):
        return False
    try:
        fmt = "%Y-%m-%dT%H:%M:%S" if "T" in s else "%Y-%m-%d"
        datetime.strptime(s, fmt)
        return True
    except ValueError:
        return False


# ──────────────────────────────────────────────────────
#  SCRIPT 1 — New Dora Script
# ──────────────────────────────────────────────────────
def run_new_gaf_script(source_json_path: str) -> dict:
    out_dir = wp("output_json_files")
    os.makedirs(out_dir, exist_ok=True)
    count, errors = 0, []

    try:
        with open(source_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        log("err", f"New Dora Script – cannot read source: {e}")
        return {"output_dir": out_dir, "count": 0, "errors": [str(e)]}

    if not isinstance(data, list):
        data = [data]

    for record in data:
        try:
            raw = (
                record.get("L2_U1_Annotations")
                or record.get("L1_U1_Annotations")
                or record.get("Annotations")
                or "{}"
            )
            p = json.loads(raw)
            pdf_url = record.get("pdf", "")
            fname = (
                pdf_url.split("/")[-1].replace(".pdf", "")
                if pdf_url
                else str(p.get("Id", {}).get("value", f"inv_{count}"))
            )

            iv = p.get("Issues", {}).get("value", "")
            issues = [] if iv in ("NoIssues", "") else [iv]

            out = {
                "Id":                    to_int(p.get("Id", {}).get("value", "")),
                "ReferenceId":           replace_empty(p.get("ReferenceId", {}).get("value", "")),
                "InvoiceNumber":         replace_empty(p.get("InvoiceNumber", {}).get("value", "")),
                "VendorKey":             replace_empty(p.get("VendorKey", {}).get("value", "")),
                "VendorName":            replace_empty(p.get("VendorName", {}).get("value", "")),
                "CustomerName":          replace_empty(p.get("CustomerName", {}).get("value", "")),
                "Date":                  replace_empty(p.get("Date", {}).get("value", "")),
                "ServiceStartDate":      replace_empty(p.get("ServiceStartDate", {}).get("value", "")),
                "ServiceEndDate":        replace_empty(p.get("ServiceEndDate", {}).get("value", "")),
                "TotalTax":              to_float(p.get("TotalTax", {}).get("value", "")),
                "SubTotal":              to_float(p.get("SubTotal", {}).get("value", "")),
                "InvoiceTotal":          to_float(p.get("InvoiceTotal", {}).get("value", "")),
                "AmountDue":             to_float(p.get("AmountDue", {}).get("value", "")),
                "PreviousUnpaidBalance": replace_empty(p.get("PreviousUnpaidBalance", {}).get("value", "")),
                "SerialNumbers":         [],
                "Issues":                issues,
                "LineItems":             [],
                "ExpectedValues":        [],
                "UpdatedBy":             "Simple",
            }

            for item in p.get("tableData", []):
                li_iv = item.get("Issues", {}).get("value", "")
                li = {
                    "ProductKey":    replace_empty(item.get("ProductKey", {}).get("value", "")),
                    "Order":         (to_int(item.get("Order", {}).get("value", ""))
                                      if item.get("Order", {}).get("value", "") not in ("", None) else None),
                    "Date":          replace_empty(item.get("Date", {}).get("value", "")),
                    "Description":   replace_empty(item.get("Description", {}).get("value", "")),
                    "Quantity":      replace_empty(item.get("Quantity", {}).get("value", "")),
                    "Unit":          replace_empty(item.get("Unit", {}).get("value", "")),
                    "UnitPrice":     replace_empty(item.get("UnitPrice", {}).get("value", "")),
                    "Amount":        to_float(item.get("Amount", {}).get("value", "")),
                    "ProductCode":   replace_empty(item.get("ProductCode", {}).get("value", "")),
                    "Tax":           to_float(item.get("Tax", {}).get("value", "")),
                    "SerialNumbers": replace_empty(item.get("SerialNumbers", {}).get("value", "")),
                    "Issues":        [li_iv] if li_iv else [],
                }
                li_id = to_int(item.get("Id", {}).get("value", ""))
                if li_id:
                    li["Id"] = li_id
                out["LineItems"].append(li)

            path = os.path.join(out_dir, f"{fname}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(out, f, indent=4, default=str)
            count += 1
            log("ok", f"Extracted → {fname}.json")

        except Exception as e:
            errors.append(str(e))
            log("err", f"New Dora Script – record error: {e}")

    st.session_state["output_dir"] = out_dir
    log("info", f"New Dora Script complete: {count} files → output_json_files/")
    return {"output_dir": out_dir, "count": count, "errors": errors}


# ──────────────────────────────────────────────────────
#  SCRIPT 2 — Spaces Script
# ──────────────────────────────────────────────────────
def run_spaces_script(directory: str) -> dict:
    fixed, errors = 0, []
    for fn in os.listdir(directory):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(directory, fn)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            changed = False
            for item in data.get("LineItems", []):
                for field in ("Quantity", "UnitPrice", "Amount"):
                    v = item.get(field)
                    if v is not None and isinstance(v, str):
                        try:
                            item[field] = (int(v) if field == "Quantity" and "." not in v else float(v))
                            changed = True
                        except ValueError:
                            pass
                if item.get("Unit") is not None:
                    s = str(item["Unit"]).strip()
                    if s != str(item["Unit"]):
                        item["Unit"] = s
                        changed = True
            if changed:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
                fixed += 1
                log("ok", f"Spaces: fixed {fn}")
        except Exception as e:
            errors.append(f"{fn}: {e}")
            log("err", f"Spaces Script – {fn}: {e}")
    log("info", f"Spaces Script complete: {fixed} files fixed")
    return {"fixed": fixed, "errors": errors}


# ──────────────────────────────────────────────────────
#  SCRIPT 3 — Validate Dates
# ──────────────────────────────────────────────────────
def run_validate_dates(directory: str) -> dict:
    def _check(data, key=""):
        errs = []
        if isinstance(data, dict):
            for k, v in data.items():
                full = f"{key}.{k}" if key else k
                if k == "Date" and isinstance(v, str) and not valid_date(v):
                    errs.append({"field": full, "value": v, "fix": v.replace("/", "-") if "/" in v else None})
                else:
                    errs.extend(_check(v, full))
        elif isinstance(data, list):
            for i, item in enumerate(data):
                errs.extend(_check(item, f"{key}[{i}]"))
        return errs

    file_errors: dict = {}
    flat: list = []
    for fn in os.listdir(directory):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(directory, fn), "r", encoding="utf-8") as f:
                data = json.load(f)
            errs = _check(data)
            if errs:
                file_errors[fn] = errs
                for e in errs:
                    flat.append({"File": fn, "Field": e["field"], "Bad Value": e["value"]})
                log("warn", f"Date errors in {fn}: {len(errs)}")
        except Exception as e:
            log("err", f"Validate Dates – {fn}: {e}")

    log("info", f"Validate Dates complete: {len(flat)} issues in {len(file_errors)} files")
    return {"file_errors": file_errors, "flat": flat, "total": len(flat)}


# ──────────────────────────────────────────────────────
#  SCRIPT 4 — Previous Balance Filter
# ──────────────────────────────────────────────────────
def run_previous_script(directory: str) -> dict:
    filtered_dir = os.path.join(directory, "filtered_jsons")
    os.makedirs(filtered_dir, exist_ok=True)
    flagged, errors = [], []

    for fn in os.listdir(directory):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(directory, fn)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("PreviousUnpaidBalance") is not None:
                shutil.copy(path, os.path.join(filtered_dir, fn))
                flagged.append({
                    "File": fn,
                    "Invoice ID": str(data.get("Id", "")),
                    "Vendor": str(data.get("VendorName", "")),
                    "Balance": str(data.get("PreviousUnpaidBalance", "")),
                })
                log("warn", f"Prev Balance: {fn}")
        except Exception as e:
            errors.append(f"{fn}: {e}")
            log("err", f"Previous Script – {fn}: {e}")

    st.session_state["filtered_dir"] = filtered_dir if flagged else None
    log("info", f"Previous Script complete: {len(flagged)} flagged")
    return {"flagged": flagged, "filtered_dir": filtered_dir if flagged else None, "errors": errors}


# ──────────────────────────────────────────────────────
#  SCRIPT 5 — Line Item Amount Check
# ──────────────────────────────────────────────────────
def run_lineitem_amount(directory: str) -> dict:
    TOL = 0.05
    mismatches, errors = [], []

    for fn in os.listdir(directory):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(directory, fn), "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("Issues"):
                continue
            for item in data.get("LineItems", []):
                try:
                    qty = float(item["Quantity"])
                    up  = float(item["UnitPrice"])
                    amt = float(item["Amount"])
                    if abs(qty * up - amt) <= TOL:
                        continue
                    if abs((amt / up) - qty) <= TOL:
                        continue
                    mismatches.append({
                        "File": fn,
                        "Invoice ID": str(data.get("Id", "")),
                        "Vendor": str(data.get("VendorName", "")),
                        "Order": str(item.get("Order", "")),
                        "Description": str(item.get("Description", ""))[:55],
                        "Qty": str(round(qty, 4)),
                        "UnitPrice": str(round(up, 4)),
                        "Expected": str(round(qty * up, 4)),
                        "Actual": str(round(amt, 4)),
                        "Diff": str(round(abs(qty * up - amt), 4)),
                    })
                except (TypeError, ValueError, ZeroDivisionError):
                    continue
        except Exception as e:
            errors.append(f"{fn}: {e}")
            log("err", f"LineItem Amount – {fn}: {e}")

    if mismatches:
        log("warn", f"LineItem Amount: {len(mismatches)} mismatch(es)")
    else:
        log("ok", "LineItem Amount: all amounts verified ✓")
    return {"mismatches": mismatches, "errors": errors}


# ──────────────────────────────────────────────────────
#  SCRIPT 6 — VendorKey Replace
# ──────────────────────────────────────────────────────
def run_vendor_key_replace(directory: str, old_value: str, new_value) -> dict:
    found, updated, errors = 0, 0, []

    for fn in os.listdir(directory):
        if not fn.endswith(".json"):
            continue
        found += 1
        path = os.path.join(directory, fn)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            changed = [False]

            def _replace(obj):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        if k == "VendorKey" and v == old_value:
                            obj[k] = new_value if new_value != "" else None
                            changed[0] = True
                        else:
                            _replace(v)
                elif isinstance(obj, list):
                    for item in obj:
                        _replace(item)

            _replace(data)
            if changed[0]:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
                updated += 1
                log("ok", f"VendorKey replaced in {fn}")
        except Exception as e:
            errors.append(f"{fn}: {e}")
            log("err", f"VendorKey Replace – {fn}: {e}")

    log("info", f"VendorKey Replace: {updated}/{found} files updated")
    return {"found": found, "updated": updated, "errors": errors}


# ──────────────────────────────────────────────────────
#  SCRIPT 7 — Files Remove / Move Script
# ──────────────────────────────────────────────────────
def run_files_move_script(source_dir: str, dest_dir: str, prefixes: list) -> dict:
    os.makedirs(dest_dir, exist_ok=True)
    moved, not_found, errors = [], [], []
    all_files = os.listdir(source_dir)

    for prefix in prefixes:
        matches = [f for f in all_files if f.startswith(str(prefix)) and f.endswith(".json")]
        if matches:
            for fn in matches:
                try:
                    shutil.move(os.path.join(source_dir, fn), os.path.join(dest_dir, fn))
                    moved.append(fn)
                    log("ok", f"Moved: {fn}")
                except Exception as e:
                    errors.append(f"{fn}: {e}")
                    log("err", f"Files Move – {fn}: {e}")
        else:
            not_found.append(str(prefix))
            log("warn", f"No file found with prefix: {prefix}")

    log("info", f"Files Move complete: {len(moved)} moved, {len(not_found)} prefix(es) not found")
    return {"moved": moved, "not_found": not_found, "errors": errors}


# ──────────────────────────────────────────────────────
#  SCRIPT 8 — Invoice Link Finding
# ──────────────────────────────────────────────────────
def run_invoice_link_finding(csv_dir: str, invoice_numbers: list) -> dict:
    csv.field_size_limit(1_000_000)
    results: dict = {inv: None for inv in invoice_numbers}
    errors = []

    FIELDS = [
        "TaskId", "pdf",
        "L1_U1_User", "L2_U1_User",
        "L1_U1_Issues", "L2_U1_Issues",
        "L1_U1_InvoiceNumber", "L2_U1_InvoiceNumber",
        "L1_U1_VendorKey", "L2_U1_VendorKey",
        "L1_U1_Date", "L2_U1_Date",
    ]

    for fn in os.listdir(csv_dir):
        if not fn.endswith(".csv"):
            continue
        try:
            with open(os.path.join(csv_dir, fn), "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    pdf = row.get("pdf", "")
                    m = re.search(r"/([0-9]+)-reviewinput", pdf)
                    if m and m.group(1) in results:
                        inv = m.group(1)
                        results[inv] = {field: row.get(field, "") for field in FIELDS}
        except Exception as e:
            errors.append(f"{fn}: {e}")
            log("err", f"Invoice Link Finding – {fn}: {e}")

    rows = [
        {"Invoice": inv, **({} if data is None else data), "Status": "Found" if data else "Not Found"}
        for inv, data in results.items()
    ]
    found = sum(1 for v in results.values() if v)
    log("info", f"Invoice Link Finding: {found}/{len(invoice_numbers)} found")
    return {"rows": rows, "found": found, "errors": errors}


# ──────────────────────────────────────────────────────
#  COMBINE JSON
# ──────────────────────────────────────────────────────
def combine_json(directory: str) -> dict:
    combined, errors = [], []
    out = wp("combined_output.json")
    for fn in sorted(os.listdir(directory)):
        if not fn.endswith(".json") or fn == "combined_output.json":
            continue
        try:
            with open(os.path.join(directory, fn), "r", encoding="utf-8") as f:
                combined.append(json.load(f))
        except Exception as e:
            errors.append(f"{fn}: {e}")
            log("err", f"Combine – {fn}: {e}")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(combined, f, indent=4, default=str)
    st.session_state["combined_json_path"] = out
    log("ok", f"Combined {len(combined)} files → combined_output.json")
    return {"path": out, "count": len(combined), "errors": errors}


# ──────────────────────────────────────────────────────
#  CHECKLIST VALIDATION
# ──────────────────────────────────────────────────────
def run_checklist(combined_path: str, keywords: list) -> dict:
    if not os.path.isfile(combined_path):
        log("err", "Checklist: combined JSON not found")
        return {}
    with open(combined_path, "r", encoding="utf-8") as f:
        raw = f.read()
    try:
        data = json.loads(raw)
    except Exception:
        data = []

    results = {}
    for kw in keywords:
        kw = kw.strip()
        if not kw:
            continue
        pat = re.compile(re.escape(kw), re.IGNORECASE)
        occ = len(pat.findall(raw))
        invoices = []
        for item in (data if isinstance(data, list) else [data]):
            if pat.search(json.dumps(item, default=str)):
                invoices.append(str(item.get("Id") or item.get("InvoiceNumber") or "?"))
        results[kw] = {"found": occ > 0, "occurrences": occ, "invoices": invoices}

    found = sum(1 for v in results.values() if v["found"])
    log("info", f"Checklist: {found}/{len(keywords)} keywords found")
    return results


# ──────────────────────────────────────────────────────
#  42-POINT CHECKLIST VALIDATION
# ──────────────────────────────────────────────────────
CHECKLIST_42 = [
    ("Id empty/null", lambda d: d.get("Id") in ("", None, 0, "null"), "Missing Id field or has null value"),
    ("ReferenceId empty", lambda d: d.get("ReferenceId") in ("", None, "null"), "Missing ReferenceId"),
    ("InvoiceNumber empty", lambda d: d.get("InvoiceNumber") in ("", None, "null"), "Missing InvoiceNumber"),
    ("VendorKey is 0", lambda d: d.get("VendorKey") == 0, "VendorKey has value 0"),
    ("VendorKey empty", lambda d: d.get("VendorKey") in ("", None, "null"), "Missing VendorKey"),
    ("VendorKey is null", lambda d: d.get("VendorKey") is None or str(d.get("VendorKey")).lower() == "null", "VendorKey is null"),
    ("CustomerName empty", lambda d: d.get("CustomerName") in ("", None, "null"), "Missing CustomerName"),
    ("Date empty", lambda d: d.get("Date") in ("", None, "null"), "Missing Date"),
    ("SubTotal is 0", lambda d: d.get("SubTotal") == 0, "SubTotal has value 0"),
    ("SubTotal is null", lambda d: d.get("SubTotal") is None or str(d.get("SubTotal")).lower() == "null", "SubTotal is null"),
    ("InvoiceTotal is 0", lambda d: d.get("InvoiceTotal") == 0, "InvoiceTotal has value 0"),
    ("AmountDue is 0", lambda d: d.get("AmountDue") == 0, "AmountDue has value 0"),
    ("Quantity empty", lambda d: all(not item.get("Quantity") for item in d.get("LineItems", []) if d.get("LineItems")), "Quantity fields are empty in all LineItems"),
    ("Amount empty", lambda d: all(not item.get("Amount") for item in d.get("LineItems", []) if d.get("LineItems")), "Amount fields are empty in all LineItems"),
    ("Description empty", lambda d: all(not item.get("Description") for item in d.get("LineItems", []) if d.get("LineItems")), "Description fields are empty in all LineItems"),
    ("ProductKey uncertain", lambda d: any("uncertain" in str(item.get("ProductKey","")).lower() for item in d.get("LineItems",[])), "ProductKey contains 'uncertain'"),
    ("Date starts with 2023-", lambda d: d.get("Date","").startswith("2023-"), "Date starts with 2023-"),
    ("Date starts with 2024-", lambda d: d.get("Date","").startswith("2024-"), "Date starts with 2024-"),
    ("CustomerNameMismatch issue", lambda d: "CustomerNameMismatch" in str(d.get("Issues",[])), "CustomerNameMismatch in Issues"),
    ("Issues has empty quotes", lambda d: str(d.get("Issues","")) in ('""', '""""""', '""""'), "Issues has empty quote values"),
    ("ServiceEndDate has newline", lambda d: "\n" in str(d.get("ServiceEndDate","")), "ServiceEndDate contains newline"),
    ("ServiceStartDate has newline", lambda d: "\n" in str(d.get("ServiceStartDate","")), "ServiceStartDate contains newline"),
    ("Date has newline", lambda d: "\n" in str(d.get("Date","")), "Date contains newline"),
    ("Date has T00:00:0", lambda d: "T00:00:0" in str(d.get("Date","")), "Date contains truncated timestamp"),
    ("Notaninvoice issue", lambda d: "Notaninvoice" in str(d.get("Issues",[])), "Notaninvoice in Issues"),
    ("Missingpage issue", lambda d: "Missingpage" in str(d.get("Issues",[])), "Missingpage in Issues"),
    ("Illegible issue", lambda d: "Illegible" in str(d.get("Issues",[])), "Illegible in Issues"),
    ("MultipleInvoice issue", lambda d: "MultipleInvoice" in str(d.get("Issues",[])), "MultipleInvoice in Issues"),
    ("Order is null", lambda d: d.get("Order") is None, "Order field is null"),
    ("Blank0 value", lambda d: "Blank" in str(d.get("Issues",[])) and "0" in str(d.get("Issues",[])), "Blank0 combination in Issues"),
    ("Unit is TBE", lambda d: any(item.get("Unit") == "TBE" for item in d.get("LineItems",[])), "Unit equals TBE"),
    ("Period in Issues", lambda d: "." in str(d.get("Issues",[])), "Period character in Issues"),
    ("Altered issue", lambda d: "Altered" in str(d.get("Issues",[])), "Altered in Issues"),
    ("Questionable issue", lambda d: "Questionable" in str(d.get("Issues",[])), "Questionable in Issues"),
    ("Order empty", lambda d: d.get("Order") in ("", None, "null") or all(not item.get("Order") for item in d.get("LineItems", []) if d.get("LineItems")), "Order field is empty"),
    ("ServiceEndDate empty", lambda d: d.get("ServiceEndDate") in ("", None, "null"), "Missing ServiceEndDate"),
    ("ServiceStartDate empty", lambda d: d.get("ServiceStartDate") in ("", None, "null"), "Missing ServiceStartDate"),
    ("TotalTax is 0", lambda d: d.get("TotalTax") == 0, "TotalTax has value 0"),
    ("PreviousUnpaidBalance exists", lambda d: d.get("PreviousUnpaidBalance") is not None and d.get("PreviousUnpaidBalance") not in ("", None), "PreviousUnpaidBalance has value"),
    ("SerialNumbers empty", lambda d: not d.get("SerialNumbers"), "SerialNumbers is empty or missing"),
    ("NoIssues value", lambda d: "NoIssues" in str(d.get("Issues",[])), "NoIssues in Issues field"),
    ("LineItems empty", lambda d: not d.get("LineItems"), "LineItems is missing"),
]


def run_42_checklist(combined_path: str) -> dict:
    if not os.path.isfile(combined_path):
        log("err", "42 Checklist: combined JSON not found")
        return {}
    with open(combined_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = [data]

    results = {}
    for name, check_fn, desc in CHECKLIST_42:
        affected = []
        for rec in data:
            try:
                if check_fn(rec):
                    inv_id = rec.get("Id") or rec.get("InvoiceNumber") or "?"
                    affected.append(str(inv_id))
            except Exception:
                pass
        results[name] = {"found": len(affected) > 0, "invoices": affected, "description": desc}
        if affected:
            log("warn", f"42 Checklist: {name} in {len(affected)} invoice(s)")

    found = sum(1 for v in results.values() if v["found"])
    log("info", f"42 Checklist complete: {found} issues found")
    return results


# ──────────────────────────────────────────────────────
#  SNAPSHOT / ROLLBACK
# ──────────────────────────────────────────────────────
SNAPSHOT_DIR = "snapshots"

def create_snapshot(source_dir: str) -> str:
    if not os.path.isdir(source_dir):
        return ""
    ws = get_workspace()
    snap_base = os.path.join(ws, SNAPSHOT_DIR)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    snap_path = os.path.join(snap_base, f"snapshot_{timestamp}")
    os.makedirs(snap_path, exist_ok=True)
    for fn in os.listdir(source_dir):
        if fn.endswith(".json"):
            shutil.copy(os.path.join(source_dir, fn), os.path.join(snap_path, fn))
    st.session_state.setdefault("snapshots", []).append({
        "timestamp": timestamp,
        "path": snap_path,
        "source": source_dir,
        "files": len(os.listdir(snap_path))
    })
    log("ok", f"Snapshot created: {len(os.listdir(snap_path))} files")
    return snap_path

def restore_snapshot(snapshot_path: str) -> bool:
    if not os.path.isdir(snapshot_path):
        return False
    source_dir = None
    for snap in st.session_state.get("snapshots", []):
        if snap["path"] == snapshot_path and snap["source"]:
            source_dir = snap["source"]
            break
    if not source_dir:
        return False
    os.makedirs(source_dir, exist_ok=True)
    for fn in os.listdir(snapshot_path):
        shutil.copy(os.path.join(snapshot_path, fn), os.path.join(source_dir, fn))
    log("ok", f"Restored snapshot to {source_dir}")
    return True

def get_snapshots() -> list:
    return st.session_state.get("snapshots", [])


# ──────────────────────────────────────────────────────
#  DUPLICATE DETECTION
# ──────────────────────────────────────────────────────
def detect_duplicates(directory: str) -> dict:
    duplicates = {"invoice_number": [], "id": [], "vendor_key_date": []}
    invoice_nums, ids, vk_dates = {}, {}, {}
    for fn in sorted(os.listdir(directory)):
        if not fn.endswith(".json"):
            continue
        fp = os.path.join(directory, fn)
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
            inv = data.get("InvoiceNumber")
            iid = data.get("Id")
            vk = data.get("VendorKey")
            dt = data.get("Date")
            key = (vk, dt)
            if inv is not None:
                if inv in invoice_nums:
                    duplicates["invoice_number"].append({"value": inv, "files": [invoice_nums[inv], fn]})
                else:
                    invoice_nums[inv] = fn
            if iid is not None:
                if iid in ids:
                    duplicates["id"].append({"value": iid, "files": [ids[iid], fn]})
                else:
                    ids[iid] = fn
            if vk is not None and dt is not None:
                if key in vk_dates:
                    duplicates["vendor_key_date"].append({"VendorKey": vk, "Date": dt, "files": [vk_dates[key], fn]})
                else:
                    vk_dates[key] = fn
        except Exception:
            pass
    log("info", f"Duplicate check: {sum(len(v) for v in duplicates.values())} duplicates found")
    return duplicates


# ──────────────────────────────────────────────────────
#  BATCH VALIDATION REPORT
# ──────────────────────────────────────────────────────
def generate_batch_report(script_results: dict, checklist_results: dict, checklist_42_results: dict) -> bytes:
    report = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "scripts_run": [],
        "checklist_summary": {},
        "overall_status": "pass"
    }
    for key, r in script_results.items():
        report["scripts_run"].append({
            "name": key,
            "status": r.get("status", "unknown"),
        })
        if r.get("status") != "ok":
            report["overall_status"] = "warn"
    if checklist_results:
        found = sum(1 for v in checklist_results.values() if v["found"])
        report["checklist_summary"]["custom"] = {
            "total_keywords": len(checklist_results),
            "found": found,
            "missing": len(checklist_results) - found,
        }
        if found < len(checklist_results):
            report["overall_status"] = "warn"
    if checklist_42_results:
        issues = sum(1 for v in checklist_42_results.values() if v["found"])
        report["checklist_summary"]["42_point"] = {
            "total_rules": len(checklist_42_results),
            "issues_found": issues,
            "passed": len(checklist_42_results) - issues,
        }
        if issues > 0:
            report["overall_status"] = "warn" if report["overall_status"] != "fail" else "fail"
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame([report]).to_excel(w, index=False, sheet_name="Summary")
        if script_results:
            pd.DataFrame(report["scripts_run"]).to_excel(w, index=False, sheet_name="Scripts")
        if checklist_results:
            pd.DataFrame([{
                "Keyword": kw,
                "Found": v["found"],
                "Occurrences": v["occurrences"],
            } for kw, v in checklist_results.items()]).to_excel(w, index=False, sheet_name="Checklist")
        if checklist_42_results:
            pd.DataFrame([{
                "Rule": name,
                "Found": v["found"],
                "Affected Count": len(v.get("invoices", [])),
            } for name, v in checklist_42_results.items()]).to_excel(w, index=False, sheet_name="42-Point")
    return buf.getvalue()


# ──────────────────────────────────────────────────────
#  ZIP BUILDER
# ──────────────────────────────────────────────────────
def build_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for folder_key, arc_name in [("output_dir", "output_json_files"), ("filtered_dir", "filtered_jsons")]:
            d = st.session_state.get(folder_key)
            if d and os.path.isdir(d):
                for root, _, files in os.walk(d):
                    for fn in files:
                        fp = os.path.join(root, fn)
                        if os.path.isfile(fp):
                            rel = os.path.relpath(fp, d)
                            zf.write(fp, os.path.join(arc_name, rel))
        c = st.session_state.get("combined_json_path")
        if c and os.path.isfile(c):
            zf.write(c, "combined_output.json")
    return buf.getvalue()


# ──────────────────────────────────────────────────────
#  VENDOR ANALYTICS
# ──────────────────────────────────────────────────────
REQUIRED_FIELDS = [
    "Id", "InvoiceNumber", "VendorKey", "VendorName", "CustomerName",
    "Date", "ServiceStartDate", "ServiceEndDate", "TotalTax", "SubTotal",
    "InvoiceTotal", "AmountDue", "PreviousUnpaidBalance", "SerialNumbers",
    "Issues", "LineItems",
]

def calculate_completeness(data: dict) -> float:
    total = len(REQUIRED_FIELDS)
    filled = sum(1 for f in REQUIRED_FIELDS if data.get(f) not in (None, "", "null"))
    return round(filled / total * 100, 1)

def get_vendor_analytics(combined_path: str) -> dict:
    if not os.path.isfile(combined_path):
        return {}
    with open(combined_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = [data]

    vendor_stats = {}
    for rec in data:
        if not isinstance(rec, dict):
            continue
        vk = rec.get("VendorKey", "Unknown")
        inv_total = rec.get("InvoiceTotal")
        try:
            inv_total = float(inv_total) if inv_total else None
        except (TypeError, ValueError):
            inv_total = None
        issues = rec.get("Issues", [])
        if not isinstance(issues, list):
            issues = [issues] if issues else []
        date = rec.get("Date", "")
        completeness = calculate_completeness(rec)

        key = str(vk) if vk else "Unknown"
        if key not in vendor_stats:
            vendor_stats[key] = {
                "invoices": 0, "total": 0, "totals": [], "issues": [],
                "dates": set(), "completeness": []
            }
        vendor_stats[key]["invoices"] += 1
        if inv_total:
            vendor_stats[key]["totals"].append(inv_total)
            vendor_stats[key]["total"] += inv_total
        vendor_stats[key]["issues"].extend(issues)
        if date:
            vendor_stats[key]["dates"].add(date[:10] if len(date) >= 10 else date)
        vendor_stats[key]["completeness"].append(completeness)

    for vk, stats in vendor_stats.items():
        stats["avg_total"] = round(sum(stats["totals"]) / len(stats["totals"]), 2) if stats["totals"] else 0
        stats["avg_completeness"] = round(sum(stats["completeness"]) / len(stats["completeness"]), 1) if stats["completeness"] else 0
        stats["date_range"] = f"{min(stats['dates'])} — {max(stats['dates'])}" if stats["dates"] else "N/A"
        stats["dates_count"] = len(stats["dates"])
    return vendor_stats


# ──────────────────────────────────────────────────────
#  MULTI-BATCH COMPARISON
# ──────────────────────────────────────────────────────
def compare_batches(path_a: str, path_b: str) -> dict:
    with open(path_a, "r", encoding="utf-8") as f:
        data_a = {rec.get("Id"): rec for rec in json.load(f) if isinstance(rec, dict)}
    with open(path_b, "r", encoding="utf-8") as f:
        data_b = {rec.get("Id"): rec for rec in json.load(f) if isinstance(rec, dict)}

    ids_a, ids_b = set(data_a.keys()), set(data_b.keys())
    new_ids = ids_b - ids_a
    removed_ids = ids_a - ids_b
    changed_ids = set()
    for i in ids_a & ids_b:
        if data_a.get(i) != data_b.get(i):
            changed_ids.add(i)

    return {
        "new": [{"Id": i, "File": f"invoice_{i}.json"} for i in sorted(new_ids)],
        "removed": [{"Id": i, "File": f"invoice_{i}.json"} for i in sorted(removed_ids)],
        "changed": [{"Id": i, "File": f"invoice_{i}.json"} for i in sorted(changed_ids)],
    }


# ──────────────────────────────────────────────────────
#  SMART ERROR GROUPING
# ──────────────────────────────────────────────────────
def group_date_errors(directory: str) -> dict:
    patterns = {}
    for fn in os.listdir(directory):
        if not fn.endswith(".json"):
            continue
        fp = os.path.join(directory, fn)
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                val = data.get("Date")
                if val and isinstance(val, str) and not valid_date(val):
                    pattern = "unknown format"
                    if "/" in val:
                        parts = val.split("/")
                        if len(parts) == 3:
                            pattern = f"{len(parts[0])}/{len(parts[1])}/{len(parts[2])}"
                    elif "-" in val and val.count("-") != 3:
                        pattern = "malformed ISO"
                    patterns[val] = {"count": patterns.get(val, {}).get("count", 0) + 1, "pattern": pattern, "files": patterns.get(val, {}).get("files", []) + [fn]}
        except Exception:
            pass
    grouped = {}
    for val, info in patterns.items():
        pat = info["pattern"]
        if pat not in grouped:
            grouped[pat] = {"files": [], "example": val}
        grouped[pat]["files"].extend(info["files"])
    return grouped


# ──────────────────────────────────────────────────────
#  CUSTOM SCRIPT RUNNER
# ──────────────────────────────────────────────────────
def run_custom_script(code: str, folder_path: str) -> tuple[bool, str]:
    old_out = sys.stdout
    sys.stdout = buf = io.StringIO()
    try:
        exec(compile(code, "<custom>", "exec"), {"FOLDER_PATH": folder_path, "__builtins__": __builtins__})
        return True, buf.getvalue()
    except Exception:
        return False, buf.getvalue() + "\n" + traceback.format_exc()
    finally:
        sys.stdout = old_out
