#!/usr/bin/env python3
import argparse, csv, hashlib, json, os, sys, urllib.request

CHAIN = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"  # drand quicknet
ROUND = 34922212  # 2026-12-18 (금) 14:00:00 KST
RELAYS = ["https://api.drand.sh", "https://api2.drand.sh", "https://drand.cloudflare.com"]

ap = argparse.ArgumentParser()
ap.add_argument("--winners", type=int, required=True)
ap.add_argument("--tickets", default="tickets.csv")
ap.add_argument("--round", type=int, default=ROUND)
ap.add_argument("--randomness")
ap.add_argument("--replacements")
args = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")

# 1) 명단: 파일 해시를 공지값(tickets.csv.sha256)과 대조한다
raw = open(args.tickets, "rb").read()
list_hash = hashlib.sha256(raw).hexdigest()
side = args.tickets + ".sha256"
if os.path.exists(side) and open(side).read().split()[0].lower() != list_hash:
    sys.exit("명단 해시가 공지값과 다릅니다. 원본 파일을 그대로 받으세요(엑셀 저장·CRLF 변환 금지).")
rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
assert [int(r["ticket_no"]) for r in rows] == list(range(1, len(rows) + 1)), "응모권 번호는 1부터 오름차순"

# 2) drand 값: 응답한 중계 서버들의 값이 모두 같아야 한다
if args.randomness:
    randomness = args.randomness.strip().lower()
else:
    vals = set()
    for base in RELAYS:
        try:
            d = json.load(urllib.request.urlopen(f"{base}/{CHAIN}/public/{args.round}", timeout=15))
        except Exception:
            continue
        assert int(d["round"]) == args.round
        assert hashlib.sha256(bytes.fromhex(d["signature"])).hexdigest() == d["randomness"]
        vals.add(d["randomness"])
    if len(vals) != 1:
        sys.exit("drand 값을 받지 못했거나 중계 서버끼리 다릅니다(발표 전이면 12/18 14:00 이후 실행).")
    randomness = vals.pop()
assert len(randomness) == 64 and int(randomness, 16) >= 0, "randomness 는 64자리 16진수"

print("명단 해시 :", list_hash)
print("randomness:", randomness)

def pick(label, excluded):
    pool = [r for r in rows if r["owner"] not in excluded]
    h = hashlib.sha256(f"{randomness}:{list_hash}:{label}".encode()).hexdigest()
    return pool[int(h, 16) % len(pool)]

# 3) 정규 추첨
excluded, holder = set(), {}
for k in range(1, args.winners + 1):
    w = pick(k, excluded)
    excluded.add(w["owner"]); holder[k] = w["owner"]
    print(f"{k}등: 응모권 {w['ticket_no']} / {w['owner']}")

# 4) 대체 추첨: slot,disqualified 를 결격 확정 순서대로 덧붙인 기록을 그 순서대로 계산
if args.replacements:
    count = {}
    for r in csv.DictReader(open(args.replacements, encoding="utf-8")):
        k = int(r["slot"])
        assert r["disqualified"] == holder[k], f"{k}등 현재 당첨자는 {holder[k]} 입니다"
        count[k] = count.get(k, 0) + 1
        w = pick(f"R{k}-{count[k]}", excluded)
        excluded.add(w["owner"]); holder[k] = w["owner"]
        print(f"R{k}-{count[k]}: 응모권 {w['ticket_no']} / {w['owner']}")
