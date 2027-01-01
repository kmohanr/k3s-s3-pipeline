import csv
import io
import os
from collections import defaultdict
import boto3

bucket = os.environ["S3_BUCKET"]
input_key = os.environ.get("INPUT_KEY", "input/orders.csv")
output_key = os.environ.get("OUTPUT_KEY", "output/shop_kpi.csv")

s3 = boto3.client("s3")

print(f"Reading s3://{bucket}/{input_key} ...")
obj = s3.get_object(Bucket=bucket, Key=input_key)
body = obj["Body"].read().decode("utf-8-sig").splitlines()

totals = defaultdict(lambda: {"orders": 0, "total_amount": 0})
reader = csv.reader(body)

for row in reader:
    if not row or len(row) < 3:
        continue
    if row[0].strip().lower() == "shop":
        continue
    shop = row[0].strip()
    amount = int(row[2].strip())
    totals[shop]["orders"] += 1
    totals[shop]["total_amount"] += amount

out_buf = io.StringIO()
writer = csv.writer(out_buf)
writer.writerow(["shop", "orders", "total_amount"])

grand_orders = 0
grand_amount = 0
for shop in sorted(totals.keys()):
    orders = totals[shop]["orders"]
    amt = totals[shop]["total_amount"]
    writer.writerow([shop, orders, amt])
    grand_orders += orders
    grand_amount += amt

s3.put_object(
    Bucket=bucket,
    Key=output_key,
    Body=out_buf.getvalue().encode("utf-8-sig"),
    ContentType="text/csv",
)

print(f"SUCCESS: Wrote s3://{bucket}/{output_key}")
print(f"Summary -> Shops: {len(totals)}, Orders: {grand_orders}, Total Amount: {grand_amount}")
