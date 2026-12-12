# Build one row per customer from export.csv (event log -> customer table)
# t0 = first approval time; X = promotion within 24h after t0
import csv
import sys
from datetime import datetime, timedelta
from itertools import groupby

INPUT = sys.argv[1]
OUTPUT = sys.argv[2]

APPROVED = {"application_web_approved", "application_phone_approved"}
ORDERS = {"place_order_web", "place_order_phone"}
# events counted before t0 as covariates Z
Z_EVENTS = {
    "browse_products": "n_browse",
    "add_to_cart": "n_cart",
    "view_cart": "n_viewcart",
    "application_web_view": "n_appview",
    "campaign_click": "n_campclick",
    "campaignemail_clicked": "n_emailclick",
    "catalog_(mail)": "n_catalog",
    "pre-application_(3rd_party_affiliates)": "n_affiliate",
    "promotion_created": "n_promo_before",
}
z_names = list(Z_EVENTS.values())

fin = open(INPUT, newline="")
reader = csv.reader(fin)
next(reader)  # skip header

fout = open(OUTPUT, "w", newline="")
writer = csv.writer(fout)
writer.writerow(["customer_id", "n_accounts", "t0", "channel", "X",
                 "first_promo_24h", "first_order", "first_dpcleared",
                 "exclude"] + z_names)

n_customers = 0
n_no_approval = 0

for cid, rows in groupby(reader, key=lambda r: r[0]):
    rows = list(rows)
    n_customers += 1

    # 1. t0 = first approval (web or phone)
    approvals = [(r[4], r[3]) for r in rows if r[3] in APPROVED]
    if not approvals:
        n_no_approval += 1
        continue
    approvals.sort()
    t0_str = approvals[0][0]
    channel = "web" if approvals[0][1] == "application_web_approved" else "phone"
    t0 = datetime.fromisoformat(t0_str[:19])
    t0_24h = t0 + timedelta(hours=24)

    # 2. collect the event times we need
    promos = sorted(datetime.fromisoformat(r[4][:19]) for r in rows if r[3] == "promotion_created")
    orders = sorted(datetime.fromisoformat(r[4][:19]) for r in rows if r[3] in ORDERS)
    dpcleared = sorted(datetime.fromisoformat(r[4][:19]) for r in rows if r[3] == "account_downpaymentcleared")

    # 3. X = any promotion in [t0, t0 + 24h)
    promos_24h = [p for p in promos if t0 <= p < t0_24h]
    X = 1 if promos_24h else 0
    first_promo_24h = promos_24h[0] if promos_24h else ""

    # 4. first order and first downpayment cleared at or after t0
    orders_after = [o for o in orders if o >= t0]
    first_order = orders_after[0] if orders_after else ""
    dp_after = [d for d in dpcleared if d.date() >= t0.date()]
    first_dp = dp_after[0] if dp_after else ""

    # 5. exclusion rules
    exclude = ""
    if any(o < t0 for o in orders):
        exclude = "order_before_approval"

    # 6. covariates Z: counts of events strictly before t0
    z = {name: 0 for name in z_names}
    for r in rows:
        if r[3] in Z_EVENTS and r[4] < t0_str:
            z[Z_EVENTS[r[3]]] += 1

    n_accounts = len(set(r[1] for r in rows))

    writer.writerow([cid, n_accounts, t0, channel, X, first_promo_24h,
                     first_order, first_dp, exclude] + [z[name] for name in z_names])

fout.close()
print("customers:", n_customers, " without approval:", n_no_approval)
