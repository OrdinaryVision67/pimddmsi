"""Search the Roblox Creator Store for public (distributed) audio.

Usage: python3 tools/find_sounds.py "keyword" ["keyword" ...]
Store-listed audio is usable in any experience. Roblox-owned (creator id 1)
results are marked with *, since those never get taken down by their uploader.
"""
import json, sys, urllib.parse, urllib.request

BASE = "https://apis.roblox.com/toolbox-service/v1"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
        return json.load(r)


for kw in sys.argv[1:]:
    q = urllib.parse.urlencode({"keyword": kw, "limit": 30})
    ids = [str(d["id"]) for d in get(f"{BASE}/marketplace/3?{q}").get("data", [])]  # 3 = Audio
    print(f"== {kw}: {len(ids)} hits")
    if not ids:
        continue
    for d in get(f"{BASE}/items/details?assetIds={','.join(ids)}").get("data", []):
        a, c = d["asset"], d["creator"]
        mark = "*" if c.get("id") == 1 else " "
        votes = d.get("voting", {})
        print(f" {mark}{a['id']:>16}  {a.get('duration', 0):5.1f}s  up={votes.get('upVotes', '?'):<5} "
              f"{a['name'][:50]}  [{c.get('name')}]")
