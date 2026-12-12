#!/usr/bin/env python3
"""
ロケ地ピンずれチェック（段階1）
- data.json の全 location を読む
- googleMapsUrl があるものは curl --write-out でリダイレクト先URLを取得
- !3d<lat>!4d<lng> からピン座標を抽出
- 登録座標との距離を計算してフラグを立てる
"""

import json
import math
import re
import subprocess
import time

DATA_PATH = "/Users/sakura/Desktop/thai-series-map/data.json"
SLEEP_SEC = 0.5

def haversine_m(lat1, lng1, lat2, lng2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def fetch_final_url(url):
    try:
        result = subprocess.run(
            ["curl", "-sL", "--max-time", "10",
             "--write-out", "%{url_effective}", "-o", "/dev/null", url],
            capture_output=True, text=True, timeout=15
        )
        final = result.stdout.strip()
        return final if final else None
    except Exception:
        return None

def extract_pin_coords(url):
    # !8m2!3d<lat>!4d<lng> の形を優先（より正確なピン座標）
    m = re.search(r'!8m2!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)', url)
    if m:
        return float(m.group(1)), float(m.group(2))
    # フォールバック: !3d<lat>!4d<lng>
    m = re.search(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)', url)
    if m:
        return float(m.group(1)), float(m.group(2))
    return None

def main():
    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)

    locations = data.get("locations", [])
    print(f"総件数: {len(locations)}", flush=True)

    results = []

    for i, loc in enumerate(locations):
        name = loc.get("name", "(名称なし)")
        lat = loc.get("lat", 0)
        lng = loc.get("lng", 0)
        url = loc.get("googleMapsUrl", "")
        loc_id = loc.get("id", "")

        # 座標なし
        if not lat and not lng:
            results.append({
                "flag": "📍 座標なし",
                "id": loc_id,
                "name": name,
                "reg_lat": lat, "reg_lng": lng,
                "pin_lat": None, "pin_lng": None,
                "dist_m": None,
                "url": url,
            })
            print(f"[{i+1:3}/{len(locations)}] 📍 座標なし: {name}", flush=True)
            time.sleep(SLEEP_SEC)
            continue

        if not url:
            results.append({
                "flag": "⬜ URLなし",
                "id": loc_id,
                "name": name,
                "reg_lat": lat, "reg_lng": lng,
                "pin_lat": None, "pin_lng": None,
                "dist_m": None,
                "url": "",
            })
            print(f"[{i+1:3}/{len(locations)}] ⬜ URLなし: {name}", flush=True)
            time.sleep(SLEEP_SEC)
            continue

        # リダイレクト先を取得
        final_url = fetch_final_url(url)

        if not final_url:
            results.append({
                "flag": "🔗 リンク切れ/要確認",
                "id": loc_id,
                "name": name,
                "reg_lat": lat, "reg_lng": lng,
                "pin_lat": None, "pin_lng": None,
                "dist_m": None,
                "url": url,
            })
            print(f"[{i+1:3}/{len(locations)}] 🔗 リンク切れ: {name}", flush=True)
            time.sleep(SLEEP_SEC)
            continue

        # ピン座標を抽出
        pin_coords = extract_pin_coords(final_url)

        if not pin_coords:
            results.append({
                "flag": "🔗 リンク切れ/要確認",
                "id": loc_id,
                "name": name,
                "reg_lat": lat, "reg_lng": lng,
                "pin_lat": None, "pin_lng": None,
                "dist_m": None,
                "url": url,
                "final_url": final_url,
            })
            print(f"[{i+1:3}/{len(locations)}] 🔗 座標抽出不可: {name}", flush=True)
            print(f"    → {final_url[:100]}", flush=True)
            time.sleep(SLEEP_SEC)
            continue

        pin_lat, pin_lng = pin_coords
        dist = haversine_m(lat, lng, pin_lat, pin_lng)

        if dist >= 500:
            flag = "❌ 大きくずれ"
        elif dist >= 100:
            flag = "⚠ ずれ"
        else:
            flag = "✅ OK"

        results.append({
            "flag": flag,
            "id": loc_id,
            "name": name,
            "reg_lat": lat, "reg_lng": lng,
            "pin_lat": pin_lat, "pin_lng": pin_lng,
            "dist_m": round(dist, 1),
            "url": url,
        })

        marker = "✅" if flag == "✅ OK" else flag
        print(f"[{i+1:3}/{len(locations)}] {marker}: {name} ({dist:.0f}m)", flush=True)

        time.sleep(SLEEP_SEC)

    # JSON で保存（段階2で再利用）
    out_path = "/Users/sakura/Desktop/thai-series-map/audit/stage1_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n結果を保存: {out_path}", flush=True)

    # サマリー
    flags = {}
    for r in results:
        flags[r["flag"]] = flags.get(r["flag"], 0) + 1
    print("\n=== 段階1 サマリー ===")
    for flag, cnt in sorted(flags.items()):
        print(f"  {flag}: {cnt}件")

if __name__ == "__main__":
    main()
