"""Rebuild additional short port responses from the supplied M4As.

Run from the project root, passing a directory containing the source clips.
Filenames must retain their original HH-MM-SS time. The RPM anchors are
estimates from the spacing of the firing harmonics, not logged tach data.
Usage: python tools/fleet_ports.py PATH
"""
from pathlib import Path
import sys
from port_responses import decode, write

# (cylinder count, [(file time, [(estimated RPM, seconds), ...]), ...])
TAKES = {
    "s85": (10, [
        ("20-05-34", [(1296,15.25),(1464,12.75),(1536,2.75),(1872,1.50),
                       (2184,17.75),(2304,7.75)]),
        ("10-56-45", [(2688,2.5),(2964,2.25),(3540,2),(5232,4.5),
                       (5628,4.75),(6912,1.75)])]),
    "s54": (6, [("13-31-39", [(1640,5.25),(1880,5.75),(2060,7.25),
                                (2460,8.5),(2720,5),(3200,6.25),(4560,6)])]),
    "ma1-gt3": (6, [("21-07-19", [(1480,1.25),(1580,.25),(2600,5),(3060,6.5),
                                   (3760,55.25),(4020,60.75),(4860,11.25),
                                   (5420,82.75),(6180,88.25),(7120,93.75),
                                   (7520,16.75),(8180,18.25),(8700,19.5),(8900,20)])]),
    "temerario": (8, [("21-09-50", [(1095,56),(1485,20.5),(1980,58),(2550,59),
                                     (3105,60),(3765,61),(4425,62),(5175,63),(5880,64),
                                     (6585,65),(7185,66),(7770,67),(8280,68),(8775,69),
                                     (9195,70),(9375,117)])]),
    "f163": (6, [("21-13-22", [(1060,.25),(1160,5.75),(2060,33.25),(2940,14.75),
                                 (3400,15.25),(3900,16),(4580,16.75),(5400,17.25),
                                 (6100,17.75),(6640,18.5),(7340,19),(7840,19.5),(8360,25)])]),
    "f154": (8, [("00-26-32", [(720,27.75),(750,5.25),(795,12.75),(900,15.25),
                                 (945,17),(1260,9.75),(1650,11),(1875,9),(2040,17.25),
                                 (2730,17.75),(3180,17.5),(3900,9.25),(4275,8.5),(5280,10.25)])]),
    # S63 has only a start and settling idle, not a full pull.
    "s63-idle": (8, [("01-40-47", [(885,28.25),(1215,26.5),(1380,10.75),(1425,5.5)])]),
    "m156": (8, [
        ("23-15-38", [(645,5.75),(750,4.75),(885,3.25)]),
        ("23-32-18", [(1246,11),(1524,15.5),(1680,7.9),(2177,29.5),(2562,37.78),
                       (3120,39.1),(3665,40),(4104,62.87),(4788,82.4),(5160,83),
                       (5508,83.55),(5868,84.15),(6204,84.8),(6636,85.55),(6840,86.05)])])
}

if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, (count, takes) in TAKES.items():
        rows = []
        for timestamp, anchors in takes:
            paths = sorted(root.rglob(f"*{timestamp}_1.m4a"))
            if not paths:
                raise FileNotFoundError(timestamp)
            samples = decode(paths[0])
            rows.extend((rpm, samples, t) for rpm, t in anchors)
        rows.sort(key=lambda row: row[0])
        write(name, count, rows)
        print(name, len(rows))
