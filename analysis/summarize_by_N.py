# For several N: 2x2 table of X vs Y, where
# Y = first order AND downpayment cleared both within N days after t0
import sys
import pandas as pd

df = pd.read_csv(sys.argv[1], parse_dates=["t0", "first_promo_24h", "first_order", "first_dpcleared"])
END_OF_DATA = pd.Timestamp("2023-09-20 12:29:58")

print("all rows:", len(df))
print(df["exclude"].value_counts(dropna=False))
df = df[df["exclude"].isna()]

for N in [7, 14, 30, 60, 90]:
    deadline = df["t0"] + pd.Timedelta(days=N)
    d = df[deadline <= END_OF_DATA].copy()           # drop journeys we cannot follow for N days
    dl = d["t0"] + pd.Timedelta(days=N)
    d["Y"] = ((d["first_order"] <= dl) & (d["first_dpcleared"] <= dl)).astype(int)

    print(f"\n===== N = {N} days   (n = {len(d)}) =====")
    print(pd.crosstab(d["X"], d["Y"], margins=True))
    rate = d.groupby("X")["Y"].mean()
    print(f"P(Y=1|X=1) = {rate[1]:.4f}   P(Y=1|X=0) = {rate[0]:.4f}   diff = {rate[1]-rate[0]:+.4f}")
