"""Mean sRGB of matching patches (reference vs game) in the 800x450 sheet frame. usage: patches.py refsDir shotsDir"""
import sys, cv2, numpy as np
P = {"road03": ("03_junction_fjord", 640, 350, 780, 430), "road08": ("08_south_road", 480, 330, 640, 430), "road04": ("04_centre_shops", 20, 350, 130, 430), "grass07": ("07_upper_village", 180, 330, 340, 400), "grass08": ("08_south_road", 260, 265, 420, 300), "pave05": ("05_waterfront", 60, 350, 260, 420), "sky03": ("03_junction_fjord", 500, 20, 780, 120), "sky05": ("05_waterfront", 100, 10, 700, 130), "church": ("01_church", 400, 215, 430, 290), "slate": ("01_church", 330, 160, 460, 200), "mount05": ("05_waterfront", 320, 170, 420, 230), "tree07": ("07_upper_village", 60, 20, 260, 130), "tree02": ("02_main_street_west", 60, 20, 380, 120), "linden01": ("01_church", 270, 240, 370, 320), "facade03": ("03_junction_fjord", 225, 80, 290, 140), "kiosk": ("05_waterfront", 10, 220, 90, 300)}
for k, (v, a, b, c, d) in P.items():
    o = []
    for f in (f"{sys.argv[1]}/{v}_ref.jpg", f"{sys.argv[2]}/{v}.png"):
        m = cv2.resize(cv2.imread(f), (800, 450), interpolation=cv2.INTER_AREA)[b:d, a:c, ::-1].astype(float); o.append((m.reshape(-1, 3).mean(0).round().astype(int).tolist(), round(m.mean(-1).std(), 1)))
    print(f"{k:9s} photo {o[0]}  game {o[1]}")
