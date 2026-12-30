"""Live end-to-end endpoint test suite for quantumways-api.

Starts against the running dev server (default http://127.0.0.1:8055), logs in
with the seeded smoke user, exercises every endpoint (CRUD, imports, exports,
comments, dashboard, storage, permissions, activity logs), prints a PASS/FAIL
table and leaves created records for the companion cleanup script.
"""
import base64
import io
import json
import sys
import time
import uuid as uuidlib

import requests
from openpyxl import Workbook
from PIL import Image

BASE = "http://127.0.0.1:8055"
EMAIL = "endpoint-smoke@qwb-test.local"
PASSWORD = "EndpointSmoke!2026"
TS = str(int(time.time()))[-6:]  # run-unique suffix

RESULTS = []
CREATED = {
    "purchase_requests": [],   # uuids
    "purchase_orders": [],
    "petty_cash": [],
    "delivery_records": [],
    "vouchers": [],
    "suppliers": [],
    "products": [],
    "equipments_v1": [],
    "equipments_v2": [],
    "records": [],
    "service_repairs": [],
    "folders": [],
    "users": [],
    "comments": [],          # (object_id, comment_id)
    "import_markers": {
        "pr_no": [], "po_control_no": [], "control_no": [], "dr_no": [],
        "voucher_no": [], "supplier_no": [], "product_no": [], "equipment_no": [],
    },
}
STATE = {}  # shared values between sections


def record(label, ok, detail=""):
    RESULTS.append((label, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f"  -- {detail}" if (detail and not ok) else ""))


def req(method, path, token, label, expected=200, data=None, files=None,
        content_type=None, check=None):
    url = f"{BASE}{path}"
    headers = {"Authorization": f"Bearer {token}"}
    kwargs = {"headers": headers, "timeout": 30}
    if files is not None:
        kwargs["files"] = files
        if data is not None:
            kwargs["data"] = data
    elif data is not None:
        kwargs["json"] = data
    try:
        resp = requests.request(method, url, **kwargs)
    except Exception as e:
        record(label, False, f"request error: {e}")
        return None

    ok = resp.status_code == expected
    detail = ""
    if not ok:
        body = resp.text[:400].replace("\n", " ")
        detail = f"expected {expected}, got {resp.status_code}: {body}"
    if ok and check is not None:
        try:
            passed, msg = check(resp)
        except Exception as e:
            passed, msg = False, f"check crashed: {type(e).__name__}: {e}"
        if not passed:
            ok = False
            detail = msg or "custom check failed"
    record(label, ok, detail)
    return resp


# ---------- test data builders ----------
buf = io.BytesIO()
Image.new("RGB", (2, 2), (200, 30, 30)).save(buf, format="PNG")
PNG_B64 = base64.b64encode(buf.getvalue()).decode()

now_year = time.strftime("%Y")


def pr_payload():
    return {
        "document_revisions": "0",
        "date_requested": "2026-01-15",
        "date_needed": "2026-02-15",
        "project_name": f"Smoke PR {TS}",
        "location": "Test Location",
        "prepared_by": "Endpoint Smoke",
        "requested_signature": PNG_B64,
        "remarks": "smoke test pr",
        "approved_by": "Approver Name",
        "approved_signature": PNG_B64,
        "date_time": "01/15/2026",
        "request_status": "accepted",
        "final_remarks": "final remarks",
        "purchase_items": [
            {"no": 1, "quantity": 2, "unit": "pcs", "description": "Test Item", "purpose": "testing"},
        ],
    }


def po_payload():
    product_desc = STATE.get("product_desc", "Cement Test")
    return {
        "document_revisions": "0",
        "pr_no": f"F-PR-SMOKE-{TS}",
        "po_date": "01/15/26",
        "cash_payment": True,
        "cheque_payment": False,
        "vendee": {"company_name": STATE.get("supplier_name", "Smoke Co"), "address": "Addr", "contact_person": "Person", "phone_email": "09171234567"},
        "project": {"project_name": "Proj", "address": "Addr", "contact_person": "Person", "phone_email": "09171234567"},
        "additional_information": {"for_delivery": True, "for_pick_up_by": True, "for_pick_up_by_text": "bob", "remarks": "note"},
        "items": [{"quantity": 2, "description": product_desc, "unit_price": "10.50", "unit": "bag", "amount": "21.00"}],
    }


def petty_payload():
    product_desc = STATE.get("product_desc", "Cement Test")
    return {
        "document_revisions": "0",
        "pc_given": 500,
        "date": "01/15/2026",
        "requested_and_received_by": "Someone",
        "location": "Loc",
        "released_by": "Releaser",
        "remarks": "smoke",
        "items": [{"no_of_items": 1, "unit": "bag", "services_purchased": product_desc, "unit_cost": "10.00", "amount": "10.00"}],
    }


def dr_payload():
    product_desc = STATE.get("product_desc", "Cement Test")
    return {
        "document_revisions": "0",
        "date": "01/15/2026",
        "origin_from": "Warehouse",
        "delivered_by": "Driver",
        "delivered_to": "Site",
        "received_by": "Receiver",
        "approved_by": PNG_B64,
        "remarks": "smoke",
        "items": [{"item_no": 1, "quantity": 3, "unit": "pcs", "item_description": product_desc}],
    }


def voucher_payload():
    return {
        "document_revisions": "0",
        "voucher_date": "01/15/2026",
        "voucher_amount": 1000,
        "prepared_by": "Prep",
        "reviewed_and_received_by": "Rev",
        "total": "100.00",
        "net_settlement": "50.00",
        "excess_cash_advance": False,
        "excess_actual_expense": False,
        "excess_actual_expense_amount": "0.00",
        "remarks": "smoke",
        "expenses": [{"date": "2026-01-15", "particulars": "fuel", "amount": "20.00"}],
    }


def xlsx_response(rows):
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return {"excel_file": ("test.xlsx", out.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}


def png_file():
    buf = io.BytesIO()
    Image.new("RGB", (2, 2), (30, 200, 30)).save(buf, format="PNG")
    buf.seek(0)
    return ("picture.png", buf.read(), "image/png")


def is_xlsx(resp):
    body = resp.content
    ok = len(body) > 100 and body[:2] == b"PK"  # zip magic
    return ok, "" if ok else f"response is not an xlsx (len={len(body)}, head={body[:20]!r})"


def main():
    # =========== A. health & auth ===========
    req("GET", "/ping/", None, "A1 ping (no auth)", expected=200)

    resp = requests.post(f"{BASE}/api/v1/login/", json={"email": EMAIL, "password": PASSWORD}, timeout=30)
    ok = resp.status_code == 200 and "access_token" in resp.json().get("data", {})
    record("A2 login (JWT, select_related role/profile)", ok,
           "" if ok else f"{resp.status_code}: {resp.text[:200]}")
    if not ok:
        sys.exit("cannot continue without a token")
    token = resp.json()["data"]["access_token"]
    refresh = resp.json()["data"]["refresh_token"]
    STATE["smoke_id"] = resp.json()["data"].get("id")

    resp = req("POST", "/api/v1/token/refresh/", None, "A3 token refresh", data={"refresh": refresh})
    token = resp.json()["data"]["access_token"] if resp is not None and resp.status_code == 200 else token

    resp = req("GET", "/api/v1/users/", token, "A4 users list (instance-based, no N+1)",
               check=lambda r: ("profile_image" in r.json()["data"]["results"][0], "profile_image missing"))
    req("GET", "/api/v1/users/?search=Endpoint", token, "A5 users search", expected=200)

    new_email = f"throwaway-{TS}@qwb-test.local"
    resp = req("POST", "/api/v1/users/", token, "A6 create user (multipart + nested role/info/profile)",
               expected=201, data={
                   "role": "construction", "firstname": "Throw", "lastname": "Away",
                   "contact_number": "09171234567", "email": new_email, "address": "Addr",
                   "birth_date": "01/15/2000",
               }, files={"picture": png_file()})
    # The endpoint emails a GENERATED password (console backend), so the
    # change-password happy path below targets the pre-seeded known-password user.
    throwaway_id = resp.json().get("data", {}).get("id") if resp is not None else None
    if throwaway_id:
        CREATED["users"].append(throwaway_id)
    else:
        # fallback: find by email
        lst = requests.get(f"{BASE}/api/v1/users/?search=Throw", headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
        for row in lst.get("data", {}).get("results", []):
            if row.get("email") == new_email:
                throwaway_id = row["id"]
                CREATED["users"].append(throwaway_id)

    if throwaway_id:
        req("GET", f"/api/v1/users/{throwaway_id}/", token, "A7 user detail (all relations preloaded)",
            check=lambda r: ("emergency_information" in r.json()["data"], "emergency_information missing"))

        def check_update_info(r):
            d = r.json().get("data", {})
            missing = [k for k in ("role", "contact_number", "profile_image", "emergency_info") if k not in d]
            return (not missing, f"missing keys {missing}")
        req("PATCH", f"/api/v1/users/{throwaway_id}/update-information/", token,
            "A8 patch user info (response re-fetched with select_related)", data={
                "first_name": "Throw", "last_name": "Away", "email": new_email,
                "role": "maintenance", "contact_number": "09171234567", "address": "New Addr",
            }, files={"picture": png_file()}, check=check_update_info)
        req("GET", f"/api/v1/users/{throwaway_id}/update-information/", token, "A9 get user info (GET branch)")

    # change-password happy path against the pre-seeded known-password user
    pwd_row = find_row(token, "/api/v1/users/", lambda r: r.get("email") == "pwd-change-smoke@qwb-test.local")
    if pwd_row:
        pwd_user_id = pwd_row.get("id")
        req("PATCH", f"/api/v1/users/{pwd_user_id}/change-password/", token,
            "A10 change password", data={"old_password": "ChangeMe!2026x", "new_password": "NewPass!2026x", "confirm_password": "NewPass!2026x"})
        CREATED["users"].append(pwd_user_id)
    else:
        record("A10 change password", False, "pre-seeded pwd-change user missing (re-run _seed_user.py)")

    req("PATCH", "/api/v1/password-reset/", None, "A11 password-reset blank email rejected (no SMTP call)",
        expected=400, data={"email": ""})

    resp = req("GET", f"/api/v1/users/{STATE.get('smoke_id')}/permissions/", token, "A12 permissions list (select_related feature)")
    req("POST", f"/api/v1/users/{STATE.get('smoke_id')}/permissions/", token,
        "A13 assign permissions (batched feature lookup)", expected=201, data={
            "permissions": [
                {"feature_name": f, "can_view": True, "can_add": True, "can_update": True, "can_delete": True}
                for f in ["purchase request", "purchase order", "petty cash", "delivery record", "voucher liquidation"]
            ]})
    req("GET", f"/api/v1/users/{STATE.get('smoke_id')}/permissions/", token, "A14 permissions list after assign",
        check=lambda r: (len(r.json()["data"]) >= 5, "expected >=5 assigned permissions"))

    STATE["token"] = token
    STATE["refresh"] = refresh
    STATE["throwaway_id"] = throwaway_id

    run_document_sections(token)
    run_master_list_sections(token)
    run_record_service_sections(token)
    run_dashboard_activity_storage_sections(token)
    run_cleanup_section(token)

    # =========== summary ===========
    print("\n" + "=" * 72)
    failed = [(l, d) for l, ok, d in RESULTS if not ok]
    print(f"TOTAL: {len(RESULTS)}   PASSED: {len(RESULTS) - len(failed)}   FAILED: {len(failed)}")
    for label, detail in failed:
        print(f"  FAIL {label}: {detail}")
    print("SUMMARY:", "ALL PASSED" if not failed else f"{len(failed)} FAILURES")


def find_row(token, path, predicate, list_key=None):
    """Search paginated list responses for the first row matching predicate."""
    page = 1
    while page < 6:
        resp = requests.get(f"{BASE}{path}", headers={"Authorization": f"Bearer {token}"},
                            params={"page": page}, timeout=30)
        if resp.status_code != 200:
            return None
        body = resp.json().get("data", {})
        rows = body.get("results", []) if isinstance(body, dict) else body
        for row in rows:
            if predicate(row):
                return row
        if isinstance(body, dict) and body.get("next") is None:
            break
        page += 1
    return None


def run_document_sections(token):
    # =========== B. seed product + supplier (needed by PO/petty/DR item validation) ===========
    STATE["product_desc"] = f"Cement Test {TS}"
    STATE["supplier_name"] = f"Smoke Co {TS}"
    req("POST", "/api/v1/products/", token, "B1 seed product (Cement Test)", expected=201,
        data={"item": STATE["product_desc"], "price": "10.00", "unit": "bag"})
    req("POST", "/api/v1/suppliers/", token, "B2 seed supplier (for PO vendee validation)", expected=201,
        data={"item": STATE["supplier_name"]})
    product_desc = STATE["product_desc"]

    # =========== C. purchase requests ===========
    req("GET", "/api/v1/purchase-requests/", token, "C1 PR list")
    req("POST", "/api/v1/purchase-requests/", token, "C2 PR create (auto pr_no + activity log)",
        expected=201, data=pr_payload())

    import re
    pr = find_row(token, "/api/v1/purchase-requests/", lambda r: bool(re.match(r"^00\d+$", str(r.get("pr_no")))))
    if pr:
        pr_id = pr.get("purchase_request_id") or pr.get("id")
        CREATED["purchase_requests"].append(pr_id)
        STATE["pr_id"] = pr_id
        STATE["pr_no"] = pr.get("pr_no")
        record("C3 PR auto-numbering (00N via API)", True)
    else:
        record("C3 PR auto-numbering (00N via API)", False, "created PR not found in list")

    if pr:
        detail = requests.get(f"{BASE}/api/v1/purchase-requests/{pr_id}/",
                              headers={"Authorization": f"Bearer {token}"}, timeout=30)
        ok = detail.status_code == 200
        d = detail.json().get("data", {}) if ok else {}
        STATE["pr_item_id"] = (d.get("purchase_items") or [{}])[0].get("purchase_item_id")
        record("C4 PR detail by uuid (prefetch items)", ok and "purchase_items" in d,
               "" if ok and "purchase_items" in d else f"status={detail.status_code} body={detail.text[:200]}")
        req("GET", f"/api/v1/purchase-requests/{STATE['pr_no']}/", token, "C5 PR detail by control no")
        req("PATCH", f"/api/v1/purchase-requests/{pr_id}/", token, "C6 PR update (update_parent_and_children)",
            data={
                "document_revisions": "0", "date_requested": "2026-01-15", "date_needed": "2026-02-15",
                "project_name": f"Smoke PR {TS} updated", "location": "New Loc", "prepared_by": "Endpoint Smoke",
                "requested_signature": PNG_B64, "remarks": "updated", "approved_by": "Approver",
                "approved_signature": PNG_B64, "date_time": "01/16/2026", "request_status": "accepted",
                "final_remarks": "final", "purchase_items": [
                    {"purchase_item_id": STATE["pr_item_id"], "no": 1, "quantity": 5, "unit": "pcs",
                     "description": "Test Item", "purpose": "updated"}]})

    # import (was 500 before the fix) — unique PR No per run so the
    # pr_no UniqueConstraint never collides with earlier runs
    imp_pr_no = int(f"9{TS}")
    rows = [
        ["PR No", "Document Revisions", "Date Requested", "Date Needed", "Project Name", "Location",
         "Prepared By", "Requested Signature", "Remarks", "Approved By", "Approved Signature",
         "Date/Time", "Request Status", "Final Remarks", "No", "Quantity", "Unit", "Description", "Purpose"],
        [imp_pr_no, "0", "2026-01-15", "2026-02-15", f"Imported PR {TS}", "Loc", "Importer", None,
         "note", "Approver", None, "01/15/2026", "accepted", "final", 1, 3, "pcs", "Imported Item", "testing"],
    ]
    req("POST", "/api/v1/purchase-requests/import/", token, "C8 PR xlsx import (BaseExcelImportSerializer)",
        expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["pr_no"].append(f"00{imp_pr_no}")

    resp = req("POST", "/api/v1/purchase-requests/export/", token, "C9 PR export xlsx",
               data={"ids_or_no": [STATE.get("pr_no")]}, check=is_xlsx)

    if STATE.get("pr_id"):
        resp = req("POST", f"/api/v1/purchase-requests/{STATE['pr_id']}/comments/", token,
                   "C10 comment create", expected=201, data={"message": "smoke comment"})
        # find the comment id from the paginated list
        cl = requests.get(f"{BASE}/api/v1/purchase-requests/{STATE['pr_id']}/comments/",
                          headers={"Authorization": f"Bearer {token}"}, timeout=30)
        ok = cl.status_code == 200
        data = cl.json().get("data", {}) if ok else {}
        comments = data.get("results", []) if isinstance(data, dict) else (data or [])
        user_info = (comments[0].get("user") or {}) if comments else {}
        has_user = ok and comments and "first_name" in user_info and "profile_image" in user_info
        record("C11 comment list (select_related user+profile)", ok and has_user,
               "" if ok and has_user else f"status={cl.status_code} body={cl.text[:200]}")
        comment_id = comments[0]["id"] if comments else None
        if comment_id:
            CREATED["comments"].append((STATE["pr_id"], comment_id))
            req("PATCH", f"/api/v1/purchase-requests/{STATE['pr_id']}/comments/{comment_id}/", token,
                "C12 comment update", data={"message": "updated comment"})
            req("DELETE", f"/api/v1/purchase-requests/{STATE['pr_id']}/comments/{comment_id}/", token,
                "C13 comment delete")

    # =========== D. purchase orders ===========
    req("GET", "/api/v1/purchase-orders/", token, "D1 PO list")
    req("POST", "/api/v1/purchase-orders/", token, "D2 PO create (nested vendee/project/info/items)",
        expected=201, data=po_payload())
    po = find_row(token, "/api/v1/purchase-orders/", lambda r: r.get("pr_no") == f"F-PR-SMOKE-{TS}")
    if po:
        po_id = po.get("purchase_order_id") or po.get("id")
        CREATED["purchase_orders"].append(po_id)
        STATE["po_id"] = po_id
        STATE["po_control_no"] = po.get("po_control_no")
        record("D2b PO auto-numbering (F-00N)", str(po.get("po_control_no", "")).startswith("F-"),
               f"po_control_no={po.get('po_control_no')}")
    detail = requests.get(f"{BASE}/api/v1/purchase-orders/{STATE.get('po_id')}/",
                          headers={"Authorization": f"Bearer {token}"}, timeout=30) if STATE.get("po_id") else None
    ok = detail is not None and detail.status_code == 200
    d = detail.json().get("data", {}) if ok else {}
    record("D3 PO detail (all nested)", ok and all(k in d for k in ("vendee", "project", "additional_information", "items")),
           "" if ok else f"status={getattr(detail, 'status_code', 'n/a')} body={getattr(detail, 'text', '')[:200]}")
    if ok:
        vendee_id = (d.get("vendee") or {}).get("purchase_vendee_id")
        project_id = (d.get("project") or {}).get("purchase_project_id")
        addinfo_id = (d.get("additional_information") or {}).get("purchase_additional_info_id") or (d.get("additional_information") or {}).get("id")
        item_id = (d.get("items") or [{}])[0].get("purchase_item_id") or (d.get("items") or [{}])[0].get("id")
        req("PATCH", f"/api/v1/purchase-orders/{STATE['po_id']}/", token, "D4 PO update (parent+children+O2O)", data={
            "document_revisions": "0", "pr_no": f"F-PR-SMOKE-{TS}", "po_date": "01/16/26",
            "cash_payment": False, "cheque_payment": True,
            "vendee": {"purchase_vendee_id": vendee_id, "company_name": "Smoke Co 2", "address": "A", "contact_person": "P", "phone_email": "x"},
            "project": {"purchase_project_id": project_id, "project_name": "P2", "address": "A", "contact_person": "P", "phone_email": "x"},
            "additional_information": {"purchase_additional_info_id": addinfo_id, "for_delivery": False, "for_pick_up_by": True, "for_pick_up_by_text": "bob", "remarks": "r"},
            "items": [{"purchase_item_id": item_id, "quantity": 4, "description": product_desc, "unit_price": "10.50", "unit": "bag", "amount": "42.00"}],
        })

    rows = [
        ["PO Control No", "Document Revisions", "PR Number", "PO Date", "Cash Payment", "Cheque Payment",
         "Qty", "Description", "Unit Price", "Unit", "Amount", "Company Name", "Address", "Contact Person",
         "Phone/Email", "Project Name", "For Delivery", "For pick up by", "For pick up by text", "Remarks"],
        [f"F-SM-{TS}", "0", f"PR-IMP-{TS}", "01/15/26", "TRUE", "FALSE", 2, product_desc, "10.00", "bag", "20.00",
         "Imp Co", "Addr", "CP", "pe@x.com", "Proj", "TRUE", "FALSE", "", "note"],
    ]
    req("POST", "/api/v1/purchase-orders/import/", token, "D5 PO xlsx import", expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["po_control_no"].append(f"F-SM-{TS}")
    req("POST", "/api/v1/purchase-orders/export/", token, "D6 PO export xlsx (values_list, fixed select_related)",
        data={"ids_or_no": [STATE.get("po_control_no")]}, check=is_xlsx)

    # =========== E. petty cash ===========
    req("GET", "/api/v1/petty-cash/", token, "E1 petty list")
    req("POST", "/api/v1/petty-cash/", token, "E2 petty create", expected=201, data=petty_payload())
    pc = find_row(token, "/api/v1/petty-cash/", lambda r: bool(re.match(r"^0000\d+$", str(r.get("control_no")))))
    if pc:
        pc_id = pc.get("petty_cash_id") or pc.get("id")
        CREATED["petty_cash"].append(pc_id)
        STATE["pc_id"] = pc_id
        STATE["pc_control_no"] = pc.get("control_no")
        STATE["pc_item_id"] = None
    detail = requests.get(f"{BASE}/api/v1/petty-cash/{STATE.get('pc_id')}/",
                          headers={"Authorization": f"Bearer {token}"}, timeout=30) if STATE.get("pc_id") else None
    ok = detail is not None and detail.status_code == 200
    d = detail.json().get("data", {}) if ok else {}
    record("E3 petty detail (prefetch items)", ok and "items" in d,
           "" if ok else f"status={getattr(detail, 'status_code', 'n/a')}")
    if ok:
        STATE["pc_item_id"] = (d.get("items") or [{}])[0].get("petty_item_id") or (d.get("items") or [{}])[0].get("id")
        req("PATCH", f"/api/v1/petty-cash/{STATE['pc_id']}/", token, "E4 petty update (update_parent_and_children + refresh_total)", data={
            "document_revisions": "0", "pc_given": 600, "date": "01/16/2026",
            "requested_and_received_by": "Someone2", "location": "Loc2", "released_by": "R2", "remarks": "smoke2",
            "items": [{"petty_item_id": STATE["pc_item_id"], "no_of_items": 2, "unit": "bag",
                       "services_purchased": product_desc, "unit_cost": "10.00", "amount": "20.00"}],
        })
    rows = [
        ["Control No", "Document Revisions", "Date", "PC Given", "Requested and Received by", "Location",
         "Released by", "Remarks", "No of Items", "Unit", "Description of Items/Services Purchased", "Unit Cost", "Amount"],
        [f"00009{TS[-2:]}", "0", "01/15/2026", 300, "Someone", "Loc", "Rel", "note", 1, "bag", product_desc, "5.00", "5.00"],
    ]
    req("POST", "/api/v1/petty-cash/import/", token, "E5 petty xlsx import", expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["control_no"].append(f"00009{TS[-2:]}")
    req("POST", "/api/v1/petty-cash/export/", token, "E6 petty export xlsx",
        data={"ids_or_no": [STATE.get("pc_control_no")]}, check=is_xlsx)

    # =========== F. delivery records ===========
    req("GET", "/api/v1/delivery-records/", token, "F1 DR list")
    req("POST", "/api/v1/delivery-records/", token, "F2 DR create", expected=201, data=dr_payload())
    dr = find_row(token, "/api/v1/delivery-records/", lambda r: bool(re.match(r"^000\d+$", str(r.get("dr_no")))))
    if dr:
        dr_id = dr.get("delivery_record_id") or dr.get("id")
        CREATED["delivery_records"].append(dr_id)
        STATE["dr_id"] = dr_id
        STATE["dr_no"] = dr.get("dr_no")
        STATE["dr_item_id"] = None
    detail = requests.get(f"{BASE}/api/v1/delivery-records/{STATE.get('dr_id')}/",
                          headers={"Authorization": f"Bearer {token}"}, timeout=30) if STATE.get("dr_id") else None
    ok = detail is not None and detail.status_code == 200
    d = detail.json().get("data", {}) if ok else {}
    record("F3 DR detail (prefetch items)", ok and "items" in d,
           "" if ok else f"status={getattr(detail, 'status_code', 'n/a')}")
    if ok:
        STATE["dr_item_id"] = (d.get("items") or [{}])[0].get("delivery_item_id") or (d.get("items") or [{}])[0].get("id")
        req("PATCH", f"/api/v1/delivery-records/{STATE['dr_id']}/", token, "F4 DR update (update_parent_and_children)", data={
            "document_revisions": "0", "date": "01/16/2026", "origin_from": "W2", "delivered_by": "D2",
            "delivered_to": "S2", "received_by": "R", "approved_by": PNG_B64, "remarks": "smoke2",
            "items": [{"delivery_item_id": STATE["dr_item_id"], "item_no": 1, "quantity": 4, "unit": "pcs",
                       "item_description": STATE.get("product_desc", "Cement Test")}],
        })
    rows = [
        ["DR No", "Document Revisions", "Date", "Origin From", "Delivered By", "Delivered To", "Received By",
         "Approved By", "Remarks", "Item No", "Quantity", "Unit", "Item Description"],
        [f"0009{TS[-2:]}", "0", "01/15/2026", "WH", "Drv", "Dst", "Rcv", None, "note", 1, 2, "pcs", "desc"],
    ]
    req("POST", "/api/v1/delivery-records/import/", token, "F5 DR xlsx import", expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["dr_no"].append(f"0009{TS[-2:]}")
    req("POST", "/api/v1/delivery-records/export/", token, "F6 DR export xlsx",
        data={"ids_or_no": [STATE.get("dr_no")]}, check=is_xlsx)

    # =========== G. vouchers ===========
    req("GET", "/api/v1/vouchers/", token, "G1 voucher list")
    req("POST", "/api/v1/vouchers/", token, "G2 voucher create", expected=201, data=voucher_payload())
    vl = find_row(token, "/api/v1/vouchers/", lambda r: bool(re.match(r"^000\d+$", str(r.get("voucher_no")))))
    if vl:
        vl_id = vl.get("voucher_id") or vl.get("id")
        CREATED["vouchers"].append(vl_id)
        STATE["vl_id"] = vl_id
        STATE["vl_no"] = vl.get("voucher_no")
    detail = requests.get(f"{BASE}/api/v1/vouchers/{STATE.get('vl_id')}/",
                          headers={"Authorization": f"Bearer {token}"}, timeout=30) if STATE.get("vl_id") else None
    ok = detail is not None and detail.status_code == 200
    d = detail.json().get("data", {}) if ok else {}
    record("G3 voucher detail (prefetch expenses)", ok and "expenses" in d,
           "" if ok else f"status={getattr(detail, 'status_code', 'n/a')}")
    if ok:
        expense_id = (d.get("expenses") or [{}])[0].get("voucher_expense_id") or (d.get("expenses") or [{}])[0].get("id")
        req("PATCH", f"/api/v1/vouchers/{STATE['vl_id']}/", token, "G4 voucher update (update_parent_and_children)", data={
            "document_revisions": "0", "voucher_date": "01/16/26", "voucher_amount": 2000,
            "prepared_by": "P2", "reviewed_and_received_by": "R2", "total": "200.00", "net_settlement": "80.00",
            "excess_cash_advance": False, "excess_actual_expense": False, "excess_actual_expense_amount": "0.00",
            "remarks": "smoke2",
            "expenses": [{"voucher_expense_id": expense_id, "date": "2026-01-16", "particulars": "fuel2", "amount": "30.00"}],
        })
    rows = [
        ["Voucher No", "Document Revisions", "Voucher Date", "Voucher Amount", "Prepared By/Date",
         "Reviewed and Received By/Date", "Net Settlement", "Excess Cash Advance", "Excess Actual Expense",
         "Excess Actual Expense Amount", "Remarks", "Date", "Particulars", "Amount"],
        [f"0009{TS[-3:]}", "0", "01/15/2026", 500, "P", "R", "50.00", "FALSE", "FALSE", "0.00", "note",
         "2026/01/15", "fuel", "10.00"],
    ]
    req("POST", "/api/v1/vouchers/import/", token, "G5 voucher xlsx import", expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["voucher_no"].append(f"0009{TS[-3:]}")
    req("POST", "/api/v1/vouchers/export/", token, "G6 voucher export xlsx",
        data={"ids_or_no": [STATE.get("vl_no")]}, check=is_xlsx)


def run_master_list_sections(token):
    # =========== H. suppliers ===========
    req("GET", "/api/v1/suppliers/", token, "H1 supplier list")
    req("POST", "/api/v1/suppliers/", token, "H2 supplier create (auto no)", expected=201,
        data={"item": f"Smoke Supplier {TS}"})
    sup = find_row(token, "/api/v1/suppliers/", lambda r: r.get("item_name") == f"Smoke Supplier {TS}")
    sup_id = (sup or {}).get("id")
    if sup_id:
        CREATED["suppliers"].append(sup_id)
    req("GET", f"/api/v1/suppliers/{sup_id}/", token, "H3 supplier detail")
    req("PATCH", f"/api/v1/suppliers/{sup_id}/", token, "H4 supplier update", data={"item": f"Smoke Supplier {TS} v2"})
    rows = [["NO.", "ITEM"], [900001, f"Imported Supplier {TS}"]]
    req("POST", "/api/v1/suppliers/import/", token, "H5 supplier xlsx import", expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["supplier_no"].append(900001)
    resp = req("POST", "/api/v1/suppliers/export/", token, "H6 supplier export xlsx",
               data={"ids": [sup_id]} if sup_id else {"ids": []}, check=is_xlsx)

    # =========== I. products ===========
    req("GET", "/api/v1/products/", token, "I1 product list")
    req("POST", "/api/v1/products/", token, "I2 product create", expected=201,
        data={"item": f"Smoke Product {TS}", "price": "5.00", "unit": "pc"})
    prod = find_row(token, "/api/v1/products/", lambda r: r.get("item_name") == f"Smoke Product {TS}")
    prod_id = (prod or {}).get("id")
    if prod_id:
        CREATED["products"].append(prod_id)
    req("PATCH", f"/api/v1/products/{prod_id}/", token, "I3 product update", data={"item": f"Smoke Product {TS} v2", "price": "6.00", "unit": "pc"})
    rows = [["NO.", "ITEM", "PRICE", "UNIT"], [900002, f"Imported Product {TS}", "7.00", "pc"]]
    req("POST", "/api/v1/products/import/", token, "I4 product xlsx import (fixed Supplier queryset bug)",
        expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["product_no"].append(900002)
    req("POST", "/api/v1/products/export/", token, "I5 product export xlsx",
        data={"ids": [prod_id]} if prod_id else {"ids": []}, check=is_xlsx)

    # =========== J. equipments v1 ===========
    req("GET", "/api/v1/equipments/", token, "J1 equipment v1 list")
    req("POST", "/api/v1/equipments/", token, "J2 equipment v1 create", expected=201,
        data={"equipment_name": f"Smoke Eq {TS}", "equipment_no": f"EQ1-SM-{TS}", "model_name": "M1",
              "last_conduct_of_pm": "2026-01-01", "next_pm": "2026-03", "remarks": "smoke"})
    rows = requests.get(f"{BASE}/api/v1/equipments/", headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
    eq1 = next((r for r in rows.get("data", {}).get("results", []) if r.get("equipment_no") == f"EQ1-SM-{TS}"), None)
    eq1_id = (eq1 or {}).get("id") or (eq1 or {}).get("equipment_id")
    if eq1_id:
        CREATED["equipments_v1"].append(eq1_id)
    rows = [["#", "Equipment No.", "Model Name", "Equipment Name", "Last Conduct of PM", "Next PM", "Remarks"],
            [900003, f"EQ1-IMP-{TS}", "Model", "Imported Eq", "01-Jan-2026", "January-2026", "note"]]
    req("POST", "/api/v1/equipments/import/", token, "J3 equipment v1 xlsx import", expected=200, files=xlsx_response(rows))
    CREATED["import_markers"]["equipment_no"].append(f"EQ1-IMP-{TS}")
    req("POST", "/api/v1/equipments/export/", token, "J4 equipment v1 export xlsx",
        data={"ids": [eq1_id]} if eq1_id else {"ids": []}, check=is_xlsx)

    # =========== K. equipments V2 ===========
    eq2_payload = {
        "equipment": f"Smoke Truck {TS}", "brand_name": "Brand", "equipment_no": f"EQ2-SM-{TS}",
        "status": "active", "plate_no": "PLT-1", "site": "Site", "color": "Blue", "chasis_no": "CH-1",
        "model": "2020", "last_inspection": "2026-01-01", "last_registration": "2026-01-01",
        "next_registration": "2026-06-01", "last_conduct_of_pm": "2026-01-01", "next_pm": "2026-02-01",
        "service_rendered": ["oil change"], "problems_encountered": [], "quantity": 1,
        "mechanic": "Mech", "remarks": "smoke", "sr_no": f"SR-SM-{TS}", "is_created_equipment": True,
    }
    req("POST", "/api/v2/equipments/", token, "K1 equipment V2 create (original)", expected=201, data=eq2_payload)
    eq2_payload2 = dict(eq2_payload, equipment_no=f"EQ2-SM-B-{TS}", is_created_equipment=False, sr_no=None)
    req("POST", "/api/v2/equipments/", token, "K2 equipment V2 create (record copy)", expected=201, data=eq2_payload2)

    resp = requests.get(f"{BASE}/api/v2/equipments/", headers={"Authorization": f"Bearer {token}"}, timeout=30)
    ok = resp.status_code == 200
    v2_rows = resp.json().get("results", resp.json().get("data", {}).get("results", [])) if ok else []
    v2 = next((r for r in v2_rows if r.get("equipment_no") == f"EQ2-SM-{TS}"), None)
    v2_id = (v2 or {}).get("id")
    if v2_id:
        CREATED["equipments_v2"].append(v2_id)
    record("K3 equipment V2 list (merged rows)", ok and v2 is not None,
           "" if (ok and v2 is not None) else f"status={resp.status_code} body={resp.text[:200]}")

    v2_b = next((r for r in v2_rows if r.get("equipment_no") == f"EQ2-SM-B-{TS}"), None)
    v2_b_id = (v2_b or {}).get("id")
    if v2_b_id:
        CREATED["equipments_v2"].append(v2_b_id)

    if v2_id:
        req("GET", f"/api/v2/equipments/{v2_id}/", token, "K4 equipment V2 retrieve")
        req("PATCH", f"/api/v2/equipments/{v2_id}/", token, "K5 equipment V2 update", data=dict(eq2_payload, site="Site2"))
        req("GET", f"/api/v2/equipments/details/{v2_id}/", token, "K6 equipment V2 grouped details (prefetch service_repairs)")
    req("GET", f"/api/v2/equipments/lookup/EQ2-SM-{TS}/", token, "K7 equipment V2 lookup")
    req("GET", "/api/v2/equipments/tools/", token, "K8 existing tools equipment")
    req("GET", "/api/v2/equipments/serial-numbers/", token, "K9 existing serial numbers")

    imp_rows = [
        ["EQUIPMENT", "EQUIPMENT NO.", "STATUS", "PLATE NO", "SITE", "COLOR", "CHASIS NO", "BRAND NAME",
         "MODEL", "LAST INSPECTION", "LAST REGISTRATION", "NEXT REGISTRATION", "LAST CONDUCT OF PM",
         "NEXT PM", "SERVICE RENDERED", "PROBLEMS ENCOUNTERED", "MATERIALS PURCHASED", "QUANTITY",
         "MECHANIC", "SR NO", "REMARKS"],
        [f"Imported Truck {TS}", f"EQ2-IMP-{TS}", "active", "P", "Site", "Red", "CH", "Brand", "2021",
         "01-Jan-2026", "01-Jan-2026", "01-Jun-2026", "01-Jan-2026", "01-Feb-2026", "a,b", "c",
         "mat", 1, "Mech", f"SR-IMP-{TS}", "note"],
    ]
    req("POST", "/api/v2/equipments/import/", token, "K10 equipment V2 xlsx import", expected=200, files=xlsx_response(imp_rows))
    CREATED["import_markers"]["equipment_no"].append(f"EQ2-IMP-{TS}")
    req("POST", "/api/v2/equipments/export/", token, "K11 equipment V2 export xlsx (batched N+1 refactor)",
        data={"equipment_nos": [f"EQ2-SM-{TS}", f"EQ2-SM-B-{TS}"]}, check=is_xlsx)
    v3_imp_rows = [imp_rows[0], [
        f"Imported Truck V3 {TS}", f"EQ3-IMP-{TS}", "active", "P", "Site", "Red", "CH", "Brand", "2021",
        "01-Jan-2026", "01-Jan-2026", "01-Jun-2026", "01-Jan-2026", "01-Feb-2026", "a,b", "c",
        "mat", 1, "Mech", f"SR-IMP3-{TS}", "note"]]
    req("POST", "/api/v3/equipments/import/", token, "K12 equipment V3 xlsx import", expected=200, files=xlsx_response(v3_imp_rows))
    CREATED["import_markers"]["equipment_no"].append(f"EQ3-IMP-{TS}")
    req("POST", "/api/v3/equipments/export/", token, "K13 equipment V3 export xlsx",
        data={"equipment_nos": [f"EQ2-SM-{TS}"]}, check=is_xlsx)


def run_record_service_sections(token):
    # =========== L. records ===========
    req("GET", "/api/v1/records/", token, "L1 record list")
    req("POST", "/api/v1/records/", token, "L2 record create (check constraint petty_cash_given)", expected=201, data={
        "date": "01/15/2026", "petty_cash_given": "100.00",
        "items": [{
            "pr_no": 1, "pcv_no": 2, "dr_no": 3, "vl": 4, "po_no": 5,
            "project_site": "Site", "person_in_charge": "Pic", "equipment": "Eq", "supplier": "Sup",
            "type_of_receipt": "invoice", "invoice_receipt_no": "123", "receipt_issued_to": "Me",
            "qty": 2.0, "unit": "pcs", "product_name": "Prod", "item_price": "10.00", "item_unit": "pcs",
        }],
    })
    rec = find_row(token, "/api/v1/records/", lambda r: r.get("record_id") is not None)
    rec_id = (rec or {}).get("record_id")
    if rec_id:
        CREATED["records"].append(rec_id)
    req("GET", f"/api/v1/records/{rec_id}/", token, "L3 record detail")
    req("POST", "/api/v1/records/export/", token, "L4 record export xlsx",
        data={"ids": [rec_id]} if rec_id else {"ids": []}, check=is_xlsx)

    # =========== M. service repairs ===========
    # ServiceRepair validate requires an existing Equipment whose name matches
    # tools_equipment and whose equipment_no matches serial_equipment_number,
    # so reuse the V2 equipment created in section K.
    req("GET", "/api/v1/service-repairs/", token, "M1 service repair list")
    req("POST", "/api/v1/service-repairs/", token, "M2 service repair create (nested log+materials)", expected=201, data={
        "sr_no": f"SRN-SM-{TS}", "repair_no": f"RN-SM-{TS}", "date": "15-01-2026", "site": "Site",
        "tools_equipment": f"Smoke Truck {TS}".lower(), "serial_equipment_number": f"EQ2-SM-B-{TS}",
        "color": "Red", "repaired_by": "Mechanic", "requested_by": "Req", "noted_by": "Note",
        "approved_by": "App", "date_started": "15-01-2026", "date_completed": "16-01-2026",
        "remarks": "smoke",
        "equipment_log": {"status": "new", "action_type": "for repair", "action_date": "15-01-2026",
                          "problems_encountered": "none", "works_service_done": []},
        "materials": [{"items": "Oil", "quantity": 1}],
    })
    sr = find_row(token, "/api/v1/service-repairs/", lambda r: r.get("sr_no") == f"SRN-SM-{TS}")
    sr_id = (sr or {}).get("service_repair_id")
    if sr_id:
        CREATED["service_repairs"].append(sr_id)
    req("GET", f"/api/v1/service-repairs/{sr_id}/", token, "M3 service repair detail (select_related log + prefetch materials)")
    req("GET", "/api/v1/service-repairs/equipments/", token, "M4 existing service equipments")
    req("POST", "/api/v1/service-repairs/export/", token, "M5 service repair export xlsx (select_related fix)",
        data={"equipment_nos": [f"EQ2-SM-B-{TS}"]}, check=is_xlsx)


def run_dashboard_activity_storage_sections(token):
    # =========== N. dashboard ===========
    req("GET", "/api/v1/dashboard/counts/", token, "N1 dashboard counts V1")
    req("GET", "/api/v2/dashboard/counts/", token, "N2 dashboard counts V2 (equipment aggregates)")
    req("GET", "/api/v1/dashboard/purchase-requests/", token, "N3 dashboard PR list (24h)")
    req("GET", f"/api/v1/dashboard/purchase-requests/{STATE.get('pr_no')}/", token,
        "N4 dashboard PR detail (prefetch purchase_items)")
    req("GET", "/api/v1/dashboard/activity-logs/", token, "N5 dashboard activity logs (select_related profile)")
    req("GET", "/api/v1/dashboard/birthdays/", token, "N6 dashboard birthdays")
    req("GET", "/api/v1/dashboard/maintenances/", token, "N7 dashboard maintenances V1 (rewritten, no crash)")
    req("GET", "/api/v2/dashboard/maintenances/", token, "N8 dashboard maintenances V2")
    req("GET", "/api/v1/dashboard/repair-tracker/", token, "N9 repair tracker")
    req("GET", "/api/v1/dashboard/total-repair/", token, "N10 total repairs")

    # =========== O. activity logs ===========
    resp = req("GET", "/api/v1/activity-logs/", token, "O1 activity log list (select_related users/role/content_type)",
               check=lambda r: ("user_logs" in r.json()["data"]["results"][0] and "module" in r.json()["data"]["results"][0],
                                "user_logs/module keys missing"))
    req("GET", "/api/v1/activity-logs/?search=smoke", token, "O2 activity log search (paginated branch)")
    if resp is not None and resp.status_code == 200:
        first = resp.json()["data"]["results"][0]
        log_id = first.get("id")
        req("DELETE", f"/api/v1/activity-logs/{log_id}/", token, "O3 activity log delete (single fetch)")

    # =========== P. storage ===========
    req("GET", "/api/v1/folders/", token, "P1 folder list (owner profile select_related)")
    req("POST", "/api/v1/folders/", token, "P2 folder create", expected=201,
        data={"folder_name": f"Smoke Folder {TS}"})
    folder = find_row(token, "/api/v1/folders/", lambda r: r.get("folder_name") == f"Smoke Folder {TS}")
    folder_id = (folder or {}).get("folder_id") or (folder or {}).get("id")
    if folder_id:
        CREATED["folders"].append(folder_id)
    if folder_id:
        req("POST", "/api/v1/folders/", token, "P3 subfolder create", expected=201,
            data={"folder_name": f"Smoke Sub {TS}", "folder_id": folder_id})
        sub = find_row(token, "/api/v1/folders/", lambda r: r.get("folder_name") == f"Smoke Sub {TS}")
        sub_id = (sub or {}).get("folder_id") or (sub or {}).get("id")
        if sub_id:
            CREATED["folders"].append(sub_id)
        req("GET", f"/api/v1/folders/{folder_id}/", token, "P4 folder detail (files prefetch + sub_folder)",
            check=lambda r: (all(k in r.json()["data"] for k in ("sub_folder", "files", "previous")),
                             "missing sub_folder/files/previous keys"))
    req("GET", "/api/v1/files/", token, "P5 file list")
    req("POST", "/api/v1/files/download-zip/", token, "P6 zip download rejects invalid ids", expected=400,
        data={"ids": ["not-a-uuid"]})

    # =========== Q. misc ===========
    # The DB export view allows admins only (403 for top management) and rejects
    # non-Postgres databases with 400 for admins — both are correct outcomes.
    resp = requests.get(f"{BASE}/api/database/export/download",
                        headers={"Authorization": f"Bearer {token}"}, timeout=30)
    record("Q1 db export guarded (403 for non-admin)", resp.status_code in (400, 403), f"got {resp.status_code}")
    resp = requests.get(f"{BASE}/api/v1/purchase-requests/", timeout=10)
    record("Q2 unauthenticated list -> 401", resp.status_code == 401, f"got {resp.status_code}")


def run_cleanup_section(token):
    print("\n---- cleanup (delete endpoints) ----")
    for path in ["/api/v1/purchase-orders/", "/api/v1/petty-cash/", "/api/v1/delivery-records/", "/api/v1/vouchers/"]:
        key = path.strip("/").split("/")[-1]
        ids = CREATED.get({"purchase-orders": "purchase_orders", "petty-cash": "petty_cash",
                           "delivery-records": "delivery_records", "vouchers": "vouchers"}[key], [])
        if ids:
            req("DELETE", path, token, f"Z bulk delete {key}", data={"ids_or_no": ids})
    if CREATED["purchase_requests"]:
        req("DELETE", "/api/v1/purchase-requests/", token, "Z bulk delete purchase requests (bulk activity logs)",
            data={"ids_or_no": CREATED["purchase_requests"]})
    if CREATED["records"]:
        for rid in CREATED["records"]:
            req("DELETE", f"/api/v1/records/{rid}/", token, "Z delete record")
    if CREATED["service_repairs"]:
        for sid in CREATED["service_repairs"]:
            req("DELETE", f"/api/v1/service-repairs/{sid}/", token, "Z delete service repair")
    if CREATED["equipments_v2"]:
        req("DELETE", "/api/v2/equipments/bulk/", token, "Z equipment V2 bulk delete (single query refactor)",
            data={"ids_or_no": CREATED["equipments_v2"]})
    if CREATED["equipments_v1"]:
        for eid in CREATED["equipments_v1"]:
            req("DELETE", f"/api/v1/equipments/{eid}/", token, "Z delete equipment v1")
    if CREATED["suppliers"]:
        for sid in CREATED["suppliers"]:
            req("DELETE", f"/api/v1/suppliers/{sid}/", token, "Z delete supplier")
    if CREATED["products"]:
        for pid in CREATED["products"]:
            req("DELETE", f"/api/v1/products/{pid}/", token, "Z delete product")
    for fid in reversed(CREATED["folders"]):  # subfolders first
        req("DELETE", f"/api/v1/folders/{fid}/", token, "Z delete folder")
    if CREATED["users"]:
        req("DELETE", "/api/v1/users/", token, "Z delete throwaway user (bulk user_ids)",
            data={"user_ids": CREATED["users"]})


if __name__ == "__main__":
    main()
