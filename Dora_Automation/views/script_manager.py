"""views/script_manager.py  v4.0 — modern script library

Major UI upgrades:
  - Clean tabbed layout (Run / Built-in / My Scripts / New)
  - Script cards with chips and copy-to-custom
  - Improved Run output with success/fail indicators
"""
import os
import streamlit as st

from views.theme import (
    page_header, section_title, kpi_row, chip, divider,
    empty_state, card_open, card_close,
)
from core.engine import wp, run_custom_script, log


BUILTINS = {
    "1 · New Dora Script": """\
import json, os
source_json = os.path.join(FOLDER_PATH, "source.json")
output_dir  = os.path.join(FOLDER_PATH, "output_json_files")
os.makedirs(output_dir, exist_ok=True)
with open(source_json, "r", encoding="utf-8") as f:
    input_data = json.load(f)
if not isinstance(input_data, list):
    input_data = [input_data]
def replace_empty(v): return None if v in ("","null") else v
def to_float(v):
    try:
        f=float(v); return None if f==0.0 else round(f,4)
    except: return None
def to_int(v):
    try:
        i=int(v); return None if i==0 else i
    except: return None
for data in input_data:
    ann = data.get("L2_U1_Annotations") or data.get("L1_U1_Annotations","{}")
    p = json.loads(ann)
    pdf_url = data.get("pdf","")
    fname = pdf_url.split("/")[-1].replace(".pdf","") if pdf_url else str(p.get("Id",{}).get("value","inv"))
    iv = p.get("Issues",{}).get("value","")
    issues = [] if iv in ("NoIssues","") else [iv]
    out = {
        "Id": to_int(p.get("Id",{}).get("value","")),
        "ReferenceId": replace_empty(p.get("ReferenceId",{}).get("value","")),
        "InvoiceNumber": replace_empty(p.get("InvoiceNumber",{}).get("value","")),
        "VendorKey": replace_empty(p.get("VendorKey",{}).get("value","")),
        "VendorName": replace_empty(p.get("VendorName",{}).get("value","")),
        "CustomerName": replace_empty(p.get("CustomerName",{}).get("value","")),
        "Date": replace_empty(p.get("Date",{}).get("value","")),
        "ServiceStartDate": replace_empty(p.get("ServiceStartDate",{}).get("value","")),
        "ServiceEndDate": replace_empty(p.get("ServiceEndDate",{}).get("value","")),
        "TotalTax": to_float(p.get("TotalTax",{}).get("value","")),
        "SubTotal": to_float(p.get("SubTotal",{}).get("value","")),
        "InvoiceTotal": to_float(p.get("InvoiceTotal",{}).get("value","")),
        "AmountDue": to_float(p.get("AmountDue",{}).get("value","")),
        "PreviousUnpaidBalance": replace_empty(p.get("PreviousUnpaidBalance",{}).get("value","")),
        "SerialNumbers":[], "Issues":issues, "LineItems":[], "ExpectedValues":[], "UpdatedBy":"Simple",
    }
    for item in p.get("tableData",[]):
        li_iv = item.get("Issues",{}).get("value","")
        li = {
            "ProductKey": replace_empty(item.get("ProductKey",{}).get("value","")),
            "Order": (to_int(item.get("Order",{}).get("value","")) if item.get("Order",{}).get("value","") not in ("",None) else None),
            "Date": replace_empty(item.get("Date",{}).get("value","")),
            "Description": replace_empty(item.get("Description",{}).get("value","")),
            "Quantity": replace_empty(item.get("Quantity",{}).get("value","")),
            "Unit": replace_empty(item.get("Unit",{}).get("value","")),
            "UnitPrice": replace_empty(item.get("UnitPrice",{}).get("value","")),
            "Amount": to_float(item.get("Amount",{}).get("value","")),
            "ProductCode": replace_empty(item.get("ProductCode",{}).get("value","")),
            "Tax": to_float(item.get("Tax",{}).get("value","")),
            "SerialNumbers": replace_empty(item.get("SerialNumbers",{}).get("value","")),
            "Issues": [li_iv] if li_iv else [],
        }
        li_id = to_int(item.get("Id",{}).get("value",""))
        if li_id: li["Id"] = li_id
        out["LineItems"].append(li)
    with open(os.path.join(output_dir, f"{fname}.json"),"w") as f:
        json.dump(out, f, indent=4, default=str)
    print(f"Saved: {fname}.json")
print("New GAF Script complete.")
""",
    "2 · Spaces Script": """\
import json, os
for fn in os.listdir(FOLDER_PATH):
    if not fn.endswith(".json"): continue
    path = os.path.join(FOLDER_PATH, fn)
    with open(path,"r",encoding="utf-8") as f: data = json.load(f)
    changed = False
    for item in data.get("LineItems",[]):
        for field in ("Quantity","UnitPrice","Amount"):
            v = item.get(field)
            if v is not None and isinstance(v,str):
                try:
                    item[field] = int(v) if field=="Quantity" and "." not in v else float(v)
                    changed = True
                except ValueError: pass
        if item.get("Unit") is not None:
            s = str(item["Unit"]).strip()
            if s != str(item["Unit"]): item["Unit"]=s; changed=True
    if changed:
        with open(path,"w",encoding="utf-8") as f: json.dump(data,f,indent=4)
        print(f"Fixed: {fn}")
print("Spaces Script complete.")
""",
    "3 · Validate Dates": """\
import json, os, re
from datetime import datetime
PAT = re.compile(r"^\\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\\d|3[01])(T\\d{2}:\\d{2}:\\d{2})?$")
def chk(data, key=""):
    errs=[]
    if isinstance(data,dict):
        for k,v in data.items():
            fk=f"{key}.{k}" if key else k
            if k=="Date" and isinstance(v,str) and not PAT.match(v):
                errs.append(f"{fk}: {v}")
            else: errs.extend(chk(v,fk))
    elif isinstance(data,list):
        for i,item in enumerate(data): errs.extend(chk(item,f"{key}[{i}]"))
    return errs
for fn in os.listdir(FOLDER_PATH):
    if not fn.endswith(".json"): continue
    with open(os.path.join(FOLDER_PATH,fn),"r",encoding="utf-8") as f: data=json.load(f)
    errs=chk(data)
    if errs:
        print(f"{fn}: {len(errs)} error(s)")
        for e in errs: print(f"  - {e}")
print("Validate Dates complete.")
""",
    "4 · Previous Balance Filter": """\
import json, os, shutil
filtered_dir = os.path.join(FOLDER_PATH,"filtered_jsons")
os.makedirs(filtered_dir, exist_ok=True)
count=0
for fn in os.listdir(FOLDER_PATH):
    if not fn.endswith(".json"): continue
    path=os.path.join(FOLDER_PATH,fn)
    with open(path,"r") as f: data=json.load(f)
    if data.get("PreviousUnpaidBalance") is not None:
        shutil.copy(path, os.path.join(filtered_dir,fn))
        count+=1; print(f"Flagged: {fn}")
print(f"Done — {count} files copied to filtered_jsons/")
""",
    "5 · Line Item Amount Check": """\
import json, os
TOL=0.05
for fn in os.listdir(FOLDER_PATH):
    if not fn.endswith(".json"): continue
    with open(os.path.join(FOLDER_PATH,fn),"r",encoding="utf-8") as f: data=json.load(f)
    if data.get("Issues"): continue
    for item in data.get("LineItems",[]):
        try:
            qty=float(item["Quantity"]); up=float(item["UnitPrice"]); amt=float(item["Amount"])
            if abs(qty*up-amt)<=TOL or abs((amt/up)-qty)<=TOL: continue
            print(f"{fn} | Order {item.get('Order')}: expected {qty*up:.4f}, got {amt}")
        except (TypeError,ValueError,KeyError,ZeroDivisionError): pass
print("Line Item Amount check complete.")
""",
    "6 · VendorKey Replace": """\
import json, os
OLD_VALUE = "1106371"
NEW_VALUE = None
def replace_key(obj, changed):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k=="VendorKey" and v==OLD_VALUE:
                obj[k]=NEW_VALUE; changed[0]=True
            else: replace_key(v,changed)
    elif isinstance(obj,list):
        for item in obj: replace_key(item,changed)
found=0; updated=0
for fn in os.listdir(FOLDER_PATH):
    if not fn.endswith(".json"): continue
    found+=1; path=os.path.join(FOLDER_PATH,fn)
    with open(path,"r",encoding="utf-8") as f: data=json.load(f)
    c=[False]; replace_key(data,c)
    if c[0]:
        with open(path,"w",encoding="utf-8") as f: json.dump(data,f,indent=4)
        updated+=1; print(f"Updated: {fn}")
print(f"VendorKey Replace: {updated}/{found} files updated.")
""",
    "7 · Files Move Script": """\
import os, shutil
DEST_FOLDER = os.path.join(FOLDER_PATH, "moved_files")
PREFIXES = ["871502","871531","871540"]
os.makedirs(DEST_FOLDER, exist_ok=True)
for root, dirs, files in os.walk(FOLDER_PATH):
    # Skip the destination folder to avoid moving files into themselves during recursion
    if os.path.abspath(root).startswith(os.path.abspath(DEST_FOLDER)):
        continue
    for fn in files:
        if not fn.endswith(".json"): continue
        if PREFIXES and not any(fn.startswith(str(prefix)) for prefix in PREFIXES):
            continue
        rel_path = os.path.relpath(os.path.join(root, fn), FOLDER_PATH)
        dst_path = os.path.join(DEST_FOLDER, rel_path)
        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        shutil.move(os.path.join(root, fn), dst_path)
        print(f"Moved: {rel_path}")
print("Files Move complete.")
""",
    "8 · Invoice Link Finding": """\
import csv, re, os
csv.field_size_limit(1_000_000)
INVOICE_NUMBERS = ["659950","659966","659975"]
FIELDS = ["TaskId","pdf","L1_U1_User","L2_U1_User","L1_U1_Issues","L2_U1_Issues",
          "L1_U1_InvoiceNumber","L2_U1_InvoiceNumber","L1_U1_VendorKey","L2_U1_VendorKey",
          "L1_U1_Date","L2_U1_Date"]
results = {inv: None for inv in INVOICE_NUMBERS}
for fn in os.listdir(FOLDER_PATH):
    if not fn.endswith(".csv"): continue
    with open(os.path.join(FOLDER_PATH,fn),"r",encoding="utf-8") as f:
        for row in csv.DictReader(f):
            m=re.search(r"/([0-9]+)-reviewinput", row.get("pdf",""))
            if m and m.group(1) in results:
                results[m.group(1)] = {field: row.get(field,"") for field in FIELDS}
out_file = os.path.join(FOLDER_PATH,"L1L2Rows_data.csv")
with open(out_file,"w",newline="encoding=utf-8" if False else "utf-8") as f:
    w=csv.DictWriter(f,fieldnames=["Invoice"]+FIELDS); w.writeheader()
    for inv,data in results.items():
        row={"Invoice":inv}; row.update(data or {}); w.writerow(row)
print(f"Saved {out_file}")
found=sum(1 for v in results.values() if v)
print(f"Invoice Link Finding: {found}/{len(INVOICE_NUMBERS)} found.")
""",
}


def _parse_csv_list(text: str) -> list[str]:
    return [item.strip() for item in (text or "").split(",") if item.strip()]


def _vendor_replace_script(old_value: str, new_value: str, vendor_keys: str, invoice_refs: str) -> str:
    vendor_list = [v for v in _parse_csv_list(vendor_keys)]
    invoice_list = [v for v in _parse_csv_list(invoice_refs)]
    new_val = "None" if new_value.strip() == "" else repr(new_value)
    return f"""\
import json, os
OLD_VALUE = {repr(old_value)}
NEW_VALUE = {new_val}
VENDOR_FILTERS = {vendor_list}
INVOICE_FILTERS = {invoice_list}

def should_process(data, filename):
    if VENDOR_FILTERS and str(data.get("VendorKey","")) in VENDOR_FILTERS:
        return True
    inv = str(data.get("InvoiceNumber",""))
    if INVOICE_FILTERS and (inv in INVOICE_FILTERS or os.path.splitext(filename)[0] in INVOICE_FILTERS):
        return True
    return False

def replace_key(obj, changed):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "VendorKey" and v == OLD_VALUE:
                obj[k] = NEW_VALUE
                changed[0] = True
            else:
                replace_key(v, changed)
    elif isinstance(obj, list):
        for item in obj:
            replace_key(item, changed)

found = 0
updated = 0
for fn in os.listdir(FOLDER_PATH):
    if not fn.endswith(".json"):
        continue
    path = os.path.join(FOLDER_PATH, fn)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not should_process(data, fn):
        continue
    found += 1
    c = [False]
    replace_key(data, c)
    if c[0]:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        updated += 1
        print(f"Updated: {fn}")
print(f"VendorKey Replace: {updated}/{found} selected files updated.")
"""


def _files_move_script(dest_subfolder: str, prefixes: str, recursive: bool) -> str:
    prefix_list = [p for p in _parse_csv_list(prefixes)]
    dest = dest_subfolder.strip() or "moved_files"
    return f"""\
import os, shutil
DEST_FOLDER = os.path.join(FOLDER_PATH, {repr(dest)})
PREFIXES = {prefix_list}
RECURSIVE = {recursive}
os.makedirs(DEST_FOLDER, exist_ok=True)
moved = 0
for root, dirs, files in os.walk(FOLDER_PATH):
    if os.path.abspath(root).startswith(os.path.abspath(DEST_FOLDER)):
        continue
    if not RECURSIVE and root != FOLDER_PATH:
        continue
    for fn in files:
        if not fn.endswith('.json'):
            continue
        if PREFIXES and not any(fn.startswith(prefix) for prefix in PREFIXES):
            continue
        src = os.path.join(root, fn)
        rel_path = os.path.relpath(src, FOLDER_PATH)
        dst = os.path.join(DEST_FOLDER, rel_path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        print(f"Moved: {{rel_path}}")
        moved += 1
    print(f"Files Move complete. Moved {{moved}} file(s).")
"""


def render():
    page_header("⚙️", "Script Manager",
                "8 built-in scripts + add and run your own custom scripts")

    if "custom_scripts" not in st.session_state:
        st.session_state["custom_scripts"] = {}

    kpi_row([
        {"label": "Built-in Scripts", "value": str(len(BUILTINS))},
        {"label": "My Scripts",       "value": str(len(st.session_state["custom_scripts"]))},
        {"label": "Total Available",  "value": str(len(BUILTINS) + len(st.session_state["custom_scripts"]))},
    ])

    run_tab, builtin_tab, custom_tab, new_tab = st.tabs([
        "▶ Run Scripts", "📚 Built-in (8)", "🛠️ My Scripts", "➕ New Script"
    ])

    # ── Run tab ────────────────────────────────────────────────────────────
    with run_tab:
        card_open()
        st.markdown("**▶ Select scripts to run**")
        odir = st.session_state.get("output_dir", wp("output_json_files"))
        folder = st.text_input("Target folder (FOLDER_PATH)", value=odir, key="sm_folder")

        all_scripts = {**BUILTINS, **st.session_state["custom_scripts"]}
        selected = []
        for name in all_scripts:
            if st.checkbox(name, key=f"sel_{name}"):
                selected.append(name)

        vendor_old_value = "1106371"
        vendor_new_value = ""
        vendor_filter_keys = ""
        vendor_filter_files = ""
        move_dest = "moved_files"
        move_prefixes = "871502,871531,871540"
        move_recursive = True

        if "6 · VendorKey Replace" in selected:
            with st.expander("VendorKey Replace options", expanded=True):
                vendor_old_value = st.text_input(
                    "VendorKey value to replace", value=vendor_old_value, key="vk_old")
                vendor_new_value = st.text_input(
                    "New VendorKey value (leave blank for null)", value=vendor_new_value, key="vk_new")
                vendor_filter_keys = st.text_input(
                    "Target VendorKey(s) (comma-separated)", value=vendor_filter_keys, key="vk_filter_keys")
                vendor_filter_files = st.text_input(
                    "Invoice numbers or filenames to target (comma-separated)",
                    value=vendor_filter_files, key="vk_filter_files")

        if "7 · Files Move Script" in selected:
            with st.expander("Files Move Script options", expanded=True):
                move_dest = st.text_input(
                    "Destination subfolder inside FOLDER_PATH", value=move_dest, key="fm_dest")
                move_prefixes = st.text_input(
                    "File prefixes to move (comma-separated)", value=move_prefixes, key="fm_prefixes")
                move_recursive = st.checkbox(
                    "Search recursively and preserve folder structure", value=move_recursive, key="fm_recursive")

        valid_run = True
        if "6 · VendorKey Replace" in selected:
            if not vendor_old_value.strip():
                st.error("VendorKey Replace requires a non-empty old VendorKey value.")
                valid_run = False
            if not (_parse_csv_list(vendor_filter_keys) or _parse_csv_list(vendor_filter_files)):
                st.error("Specify at least one VendorKey or invoice/file number filter for VendorKey Replace.")
                valid_run = False

        if selected and valid_run and st.button("▶ Run Selected", type="primary"):
            os.makedirs(folder, exist_ok=True)
            for name in selected:
                code = all_scripts[name]
                if name == "6 · VendorKey Replace":
                    code = _vendor_replace_script(
                        vendor_old_value, vendor_new_value,
                        vendor_filter_keys, vendor_filter_files)
                elif name == "7 · Files Move Script":
                    code = _files_move_script(move_dest, move_prefixes, move_recursive)
                with st.spinner(f"Running {name}…"):
                    ok, output = run_custom_script(code, folder)
                log("ok" if ok else "err",
                    f"Script '{name}': {'done' if ok else 'FAILED'}")
                if ok:
                    st.success(f"✅ {name}", icon="✅")
                else:
                    st.error(f"❌ {name} failed", icon="❌")
                with st.expander(f"Output: {name}", expanded=not ok):
                    st.code(output, language="text")
        card_close()

    # ── Built-in tab ───────────────────────────────────────────────────────
    with builtin_tab:
        for name, code in BUILTINS.items():
            with st.expander(f"📜 {name}"):
                st.code(code, language="python")
                if st.button(f"📋 Copy to My Scripts", key=f"copy_{name}"):
                    st.session_state["custom_scripts"][f"{name} (copy)"] = code
                    st.success(f"Copied to My Scripts.", icon="✅")

    # ── Custom scripts tab ─────────────────────────────────────────────────
    with custom_tab:
        custom = st.session_state["custom_scripts"]
        if not custom:
            empty_state("🛠️", "No custom scripts yet. Create one in ➕ New Script.")
        else:
            for name in list(custom.keys()):
                with st.expander(f"🛠️ {name}"):
                    updated = st.text_area("Code", value=custom[name], height=260,
                                           key=f"cs_{name}", label_visibility="collapsed")
                    cc1, cc2, cc3 = st.columns(3)
                    if cc1.button("💾 Save", key=f"sv_{name}"):
                        st.session_state["custom_scripts"][name] = updated
                        st.success("Saved.", icon="✅")
                    if cc2.button("▶ Run", key=f"run_{name}"):
                        odir = st.session_state.get("output_dir", wp("output_json_files"))
                        ok, out = run_custom_script(updated, odir)
                        st.code(out, language="text")
                        log("ok" if ok else "err",
                            f"Custom '{name}': {'done' if ok else 'failed'}")
                    if cc3.button("🗑️ Delete", key=f"del_{name}"):
                        del st.session_state["custom_scripts"][name]
                        st.rerun()

    # ── New script tab ─────────────────────────────────────────────────────
    with new_tab:
        card_open()
        st.markdown("**➕ Create a new script**")
        st.caption("`FOLDER_PATH` is auto-injected pointing to the output folder. Use `print()` for output.")

        new_name = st.text_input("Script name", key="ns_name")
        new_code = st.text_area(
            "Code", height=340, key="ns_code", label_visibility="collapsed",
            value='import json, os\n\nfor fn in os.listdir(FOLDER_PATH):\n    if fn.endswith(".json"):\n        print(f"Found: {fn}")\n',
        )
        nc1, nc2 = st.columns(2)
        if nc1.button("💾 Save Script", type="primary") and new_name.strip():
            st.session_state["custom_scripts"][new_name.strip()] = new_code
            st.success(f"'{new_name}' saved.", icon="✅")
        if nc2.button("▶ Test Run"):
            odir = st.session_state.get("output_dir", wp("output_json_files"))
            os.makedirs(odir, exist_ok=True)
            ok, out = run_custom_script(new_code, odir)
            if ok:
                st.success("Test passed ✅", icon="✅")
            else:
                st.error("Test failed ❌", icon="❌")
            st.code(out, language="text")
        card_close()
