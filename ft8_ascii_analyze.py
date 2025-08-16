#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FT8 ASCII Analyzer
------------------
Parses WSJT-X ALL.TXT (or CQ_output.txt style) log and prints ASCII summaries:
 - Per-band aligned summary (spots, unique calls, median/mean/max distance)
 - Distance histograms per band (configurable bin size)
 - Hourly histogram (cumulative 00–23 UTC, bars scaled by busiest hour)
 - ASCII polar histogram (bearing distribution) if grids are present

Configuration is read from config.ini (see example).
"""

import math, os, configparser
from collections import defaultdict, Counter
from datetime import datetime

# -------------------------------
# Maidenhead grid -> lat/lon
# -------------------------------
def maidenhead_to_latlon(locator):
    """Convert Maidenhead locator (4–6 chars) to approximate lat/lon (center)."""
    locator = locator.strip().upper()
    lon = (ord(locator[0]) - ord('A')) * 20 - 180
    lat = (ord(locator[1]) - ord('A')) * 10 - 90
    lon += int(locator[2]) * 2
    lat += int(locator[3]) * 1
    if len(locator) >= 6:
        lon += (ord(locator[4]) - ord('A')) * 5 / 60
        lat += (ord(locator[5]) - ord('A')) * 2.5 / 60
    lon += 1
    lat += 0.5
    return lat, lon

# -------------------------------
# Distance and azimuth
# -------------------------------
def distance_and_bearing(lat1, lon1, lat2, lon2):
    """Return great-circle distance (km) and initial bearing (deg)."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    d = 2*R*math.atan2(math.sqrt(a), math.sqrt(1-a))
    y = math.sin(dlambda) * math.cos(phi2)
    x = math.cos(phi1)*math.sin(phi2) - math.sin(phi1)*math.cos(phi2)*math.cos(dlambda)
    brng = (math.degrees(math.atan2(y, x)) + 360) % 360
    return d, brng

# -------------------------------
# ASCII helpers
# -------------------------------
def ascii_bar(n, maxn, width=40, char="█"):
    """Return ASCII bar scaled to maxn, fixed width."""
    if maxn <= 0:
        return ""
    filled = int(round((n/maxn)*width))
    return char * filled

def print_polar_hist(bearings, step=30):
    """Print ASCII histogram of bearings (polar rose)."""
    bins = {deg: 0 for deg in range(0, 360, step)}
    for b in bearings:
        slot = int((b % 360) // step) * step
        bins[slot] += 1
    peak = max(bins.values()) if bins else 1
    print("\nASCII polar histogram ({}° bins):".format(step))
    for deg in sorted(bins.keys()):
        bar = ascii_bar(bins[deg], peak, width=40)
        print(f"{deg:3d}°–{deg+step:3d}° | {bar} {bins[deg]}")

# -------------------------------
# Band mapping
# -------------------------------
def band_from_freq(f):
    """Map frequency (MHz) to amateur band string."""
    if 7 <= f < 8:   return "40 m"
    if 10 <= f < 11: return "30 m"
    if 14 <= f < 15: return "20 m"
    if 18 <= f < 19: return "17 m"
    if 21 <= f < 22: return "15 m"
    if 24 <= f < 25: return "12 m"
    if 28 <= f < 30: return "10 m"
    return f"{f:6.3f} MHz"

# -------------------------------
# Log parsing
# -------------------------------
def parse_file(path):
    """Parse ALL.TXT / CQ_output.txt file into row dicts."""
    rows = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 8:
                continue
            try:
                freq = float(parts[1])
            except:
                continue
            if parts[2] != "Rx" or parts[3] != "FT8":
                continue
            try:
                snr = int(parts[4])
            except:
                continue
            dist = None
            for i in range(6, min(12, len(parts))):
                if parts[i] == "CQ":
                    break
                try:
                    dist = int(parts[i]); break
                except:
                    pass
            if dist is None:
                continue
            try:
                cq_idx = parts.index("CQ")
            except ValueError:
                continue
            call = parts[cq_idx+1] if cq_idx+1 < len(parts) else "?"
            grid = parts[-1] if len(parts[-1]) in (4,6) and parts[-1][:2].isalpha() and parts[-1][2:4].isdigit() else None
            ts_raw = parts[0]
            try:
                ts = datetime.strptime(ts_raw, "%y%m%d_%H%M%S")
            except:
                ts = None
            rows.append({"ts": ts, "freq": freq, "band": band_from_freq(freq),
                         "snr": snr, "km": dist, "call": call, "grid": grid})
    return rows

# -------------------------------
# Main
# -------------------------------
def main():
    # Load config
    cfg = configparser.ConfigParser()
    cfg.read("config.ini")
    own = cfg["DEFAULT"].get("own_locator", "KP00aa")
    infile = cfg["DEFAULT"].get("input_file", "CQ_output.txt")
    infile = os.path.expanduser(infile)
    bin_km = cfg["DEFAULT"].getint("bin_km", 1000)
    show_hours = cfg["DEFAULT"].getboolean("show_hours", True)
    show_polar = cfg["DEFAULT"].getboolean("show_polar", True)

    # Parse file
    try:
        rows = parse_file(infile)
    except FileNotFoundError:
        print(f"Input file not found: {infile}")
        return
    if not rows:
        print("No CQ RX spots found.")
        return

    # --- Band summary ---
    bands = defaultdict(list)
    for r in rows:
        bands[r["band"]].append(r)

    band_w = max(6, max(len(b) for b in bands.keys()))
    header = f'{"Band":<{band_w}}  {"Spots":>6}  {"Unique":>6}  {"Median":>9}  {"Mean":>8}  {"Max":>7}'
    print("Per-band summary:")
    print(header)
    print("-"*len(header))
    for b in sorted(bands.keys()):
        kms = sorted(r["km"] for r in bands[b])
        n = len(kms)
        med = kms[n//2] if n % 2 else (kms[n//2-1] + kms[n//2]) / 2
        mean = sum(kms)/n if n else 0
        mx = max(kms) if kms else 0
        uniq = len(set(r["call"] for r in bands[b]))
        print(f"{b:<{band_w}}  {n:6d}  {uniq:6d}  {med:9.1f}  {mean:8.1f}  {mx:7d}")

    # --- Distance histograms ---
    print("\nDistance histograms:")
    for b in sorted(bands.keys()):
        kms = [r["km"] for r in bands[b]]
        maxkm = max(kms)
        bins = range(0, int(math.ceil(maxkm/bin_km))*bin_km+bin_km, bin_km)
        counts = Counter((k//bin_km)*bin_km for k in kms)
        peak = max(counts.values())
        print(f"\n[{b}] (bin={bin_km} km)")
        for bb in bins:
            bar = ascii_bar(counts.get(bb,0), peak, width=40)
            print(f"{bb:5}-{bb+bin_km-1:5} km | {bar} {counts.get(bb,0)}")

    # --- Hourly histogram (cumulative, 00–23 UTC) ---
    if show_hours:
        by_hour = defaultdict(list)  # key = 0–23 hour
        for r in rows:
            if r["ts"]:
                h = r["ts"].hour
                by_hour[h].append(r["km"])
        stats = []
        for h in range(24):
            vals = sorted(by_hour.get(h, []))
            n = len(vals)
            if n:
                med = vals[n//2] if n % 2 else (vals[n//2-1] + vals[n//2]) / 2
                mx = max(vals)
            else:
                med, mx = 0, 0
            stats.append((h, n, med, mx))
        max_spots = max(n for (_,n,_,_) in stats) or 1
        print("\nHourly histogram (UTC, cumulative across all days)")
        print("Hour   Spots   Median(km)   Max(km)  | Bar")
        print("-"*80)
        for (h,n,med,mx) in stats:
            bar = ascii_bar(n, max_spots, width=40)
            print(f"{h:02d}:00  {n:6d}   {med:9.1f}   {mx:7d}  | {bar}")

    # --- Polar histogram ---
    if show_polar:
        try:
            lat0, lon0 = maidenhead_to_latlon(own)
            bearings = []
            for r in rows:
                if not r["grid"]:
                    continue
                try:
                    lat1, lon1 = maidenhead_to_latlon(r["grid"])
                    _, brng = distance_and_bearing(lat0, lon0, lat1, lon1)
                    bearings.append(brng)
                except:
                    pass
            if bearings:
                print_polar_hist(bearings, step=30)
        except Exception as e:
            print("Polar histogram failed:", e)

if __name__ == "__main__":
    main()
