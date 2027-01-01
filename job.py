import csv
import io
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

BUCKET = os.environ.get("S3_BUCKET", "mohan-kpi-lab-2026")
RUN_DATE = os.environ.get("RUN_DATE") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
INPUT_KEY = f"input/orders_{RUN_DATE}.csv"
OUTPUT_KEY = f"output/shop_kpi_{RUN_DATE}.csv"

s3 = boto3.client("s3")

print(f"Checking s3://{BUCKET}/{INPUT_KEY} ...")
try:
    resp = s3.get_object(Bucket=BUCKET, Key=INPUT_KEY)
except ClientError as e:
    code = e.response.get("Error", {}).get("Code", "Unknown")
    if code in ("NoSuchKey", "404"):
        print(f"ALERT [MISSING_FILE]: Expected upstream SFTP drop s3://{BUCKET}/{INPUT_KEY} not found.")
        print("ACTION: Notify upstream SFTP team on the alert thread and re-run once uploaded.")
        sys.exit(1)
    raise

raw = resp["Body"].read().decode("utf-8-sig")
reader = csv.DictReader(io.StringIO(raw))

# Normalize header names (strip spaces and lowercase)
if reader.fieldnames:
    print(f"Detected CSV headers: {reader.fieldnames}")
    reader.fieldnames = [h.strip().lower() for h in reader.fieldnames]
else:
    print("ALERT [EMPTY_FILE]: CSV file has no headers or is empty.")
    sys.exit(1)

required = {"shop_id", "amount"}
if not required.issubset(set(reader.fieldnames)):
    print(f"ALERT [SCHEMA_MISMATCH]: Expected columns {sorted(required)}, found {reader.fieldnames}")
    sys.exit(1)

stats = defaultdict(lambda: {"orders": 0, "total_amount": 0.0})
total_orders = 0
total_amount = 0.0

for row in reader:
    shop = row["shop_id"].strip()
    amount = float(row["amount"])
    stats[shop]["orders"] += 1
    stats[shop]["total_amount"] += amount
    total_orders += 1
    total_amount += amount

out = io.StringIO()
writer = csv.writer(out)
writer.writerow(["shop_id", "order_count", "total_amount"])
for shop in sorted(stats):
    writer.writerow([shop, stats[shop]["orders"], int(stats[shop]["total_amount"])])

s3.put_object(
    Bucket=BUCKET,
    Key=OUTPUT_KEY,
    Body=out.getvalue().encode("utf-8"),
    ContentType="text/csv",
)

print(f"SUCCESS: Wrote s3://{BUCKET}/{OUTPUT_KEY}")
print(f"Summary -> Date: {RUN_DATE}, Shops: {len(stats)}, Orders: {total_orders}, Total Amount: {int(total_amount)}")
