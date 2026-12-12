# One row per account (customer_id, account_id), built from export.csv
# Usage:  python build_account_table.py export.csv account_table.csv
import csv
import sys
from datetime import datetime, timedelta
from itertools import groupby

INPUT = sys.argv[1]
OUTPUT = sys.argv[2]

# Covariates Z: 1 if the event happened at least once BEFORE approval, else 0
Z_EVENTS = {
    "browse_products": "z_browse",
    "add_to_cart": "z_cart",
    "view_cart": "z_viewcart",
    "application_web_view": "z_appview",
    "campaign_click": "z_campclick",
    "campaignemail_clicked": "z_emailclick",
    "catalog_(mail)": "z_catalog",
    "pre-application_(3rd_party_affiliates)": "z_affiliate",
    "promotion_created": "z_promo_before",
}
z_names = list(Z_EVENTS.values())

fin = open(INPUT, newline="")
reader = csv.reader(fin)
next(reader)  # header: customer_id,account_id,ed_id,event_name,event_timestamp,journey_steps_until_end

fout = open(OUTPUT, "w", newline="")
writer = csv.writer(fout)
writer.writerow(["customer_id", "account_id", "t0", "channel", "X",
                 "first_order", "first_dpcleared", "exclude"] + z_names)

n_accounts = 0
n_no_approval = 0
n_repeated = 0
seen = set()

# the file stores each account's rows next to each other, so groupby works
for key, rows in groupby(reader, key=lambda r: (r[0], r[1])):
    rows = list(rows)
    n_accounts += 1
    customer_id = key[0]
    account_id = key[1]
    if key in seen:          # should stay 0; if not, the file is not grouped by account
        n_repeated += 1
    seen.add(key)

    # 1. t0 = time of the first approval (web or phone)
    approvals = []
    for r in rows:
        if r[3] == "application_web_approved" or r[3] == "application_phone_approved":
            approvals.append((r[4], r[3]))
    if len(approvals) == 0:
        n_no_approval += 1
        continue
    approvals.sort()
    t0_str = approvals[0][0][:19]                  # e.g. "2021-02-13T08:45:22"
    t0 = datetime.fromisoformat(t0_str)

    # 2. channel: 1 = web, 0 = phone
    if approvals[0][1] == "application_web_approved":
        channel = 1
    else:
        channel = 0

    # 3. X = 1 if any promotion was created within 24 hours after t0
    X = 0
    for r in rows:
        if r[3] == "promotion_created":
            p = datetime.fromisoformat(r[4][:19])
            if t0 <= p < t0 + timedelta(hours=24):
                X = 1

    # 4. first order = earliest of ALL orders (web or phone)
    order_times = []
    for r in rows:
        if r[3] == "place_order_web" or r[3] == "place_order_phone":
            order_times.append(r[4][:19])
    if len(order_times) > 0:
        first_order = min(order_times)
    else:
        first_order = ""

    # 5. first downpayment cleared
    dp_times = []
    for r in rows:
        if r[3] == "account_downpaymentcleared":
            dp_times.append(r[4][:19])
    if len(dp_times) > 0:
        first_dpcleared = min(dp_times)
    else:
        first_dpcleared = ""

    # 6. exclude = 1 if the first order happened before approval
    if first_order != "" and first_order < t0_str:
        exclude = 1
    else:
        exclude = 0

    # 7. Z: did each event happen at least once before t0?
    z = {}
    for name in z_names:
        z[name] = 0
    for r in rows:
        if r[3] in Z_EVENTS and r[4][:19] < t0_str:
            z[Z_EVENTS[r[3]]] = 1

    writer.writerow([customer_id, account_id, t0_str, channel, X,
                     first_order, first_dpcleared, exclude] + [z[name] for name in z_names])

fout.close()
print("accounts:", n_accounts)
print("accounts without approval (dropped):", n_no_approval)
print("accounts appearing in more than one block (should be 0):", n_repeated)
