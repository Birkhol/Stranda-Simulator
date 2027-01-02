"""Corrections for places that are modelled by hand in src/world (esso, schools, svemorka, grilstad, garden, roalden), in whole-map metres (east, north of the origin).
Outlines are read off the 2024 surface model and the map, and checked against street pictures shown by the player; what each yard is paved with follows those pictures."""
from shapely.geometry import Polygon, Point
CEN = dict(core=(0, 0), fjell=(-4944, -1024), bygd=(1536, -4944), dal1=(-2560, -5968), dal2=None, dal3=None)
ASPHALT = [
    [(-1216, -92), (-1219, -84), (-1213, -77), (-1207, -64), (-1193.5, -51.5), (-1188, -45), (-1187.6, -37.6), (-1185.5, -32.5), (-1182, -28), (-1172, -23), (-1160, -22), (-1160, -32), (-1165, -41), (-1190, -66), (-1205, -85)],      # Esso forecourt
    [(-1060, 596), (-1005, 604), (-990, 612), (-1005, 672), (-1050, 662), (-1059, 697), (-1066, 706), (-1109, 696), (-1114, 710), (-1066, 722), (-1040, 712), (-1020, 692), (-985, 675), (-970, 640), (-975, 614), (-990, 601), (-1012, 592), (-1030, 594), (-1058, 592)],      # Grilstad, lower yard
    [(-1128, 700), (-1109, 696), (-1091, 621), (-1084, 622), (-1072, 572), (-1085, 572), (-1090, 600), (-1100, 640), (-1118, 690)],
    [(-3725, -4415), (-3702, -4407), (-3710, -4379), (-3717, -4381), (-3737, -4311), (-3712, -4304), (-3707, -4320), (-3695, -4360), (-3684, -4395), (-3681, -4414), (-3700, -4424)],      # Norsk Sjømat, car park
    [(-3736, -4311), (-3753, -4317), (-3726, -4413), (-3702, -4425), (-3775, -4446), (-3769, -4410), (-3762, -4385), (-3770, -4345), (-3778, -4310)],
    [(-3775, -4118), (-3762, -4114), (-3752, -4150), (-3766, -4190), (-3774, -4176), (-3774, -4161), (-3781, -4135), (-3797, -4138), (-3800, -4124)],      # Orkla, in front of the white sign
    [(-3887, -4150), (-3829, -4143), (-3823, -4180), (-3817, -4188), (-3840, -4194), (-3868, -4200), (-3890, -4196)],
    [(2016, -2528), (2010, -2577), (2033, -2578), (2048, -2588), (2040, -2560), (2036, -2538)], [(2012, -2576), (2012, -2580.8), (2026, -2579.2), (2031, -2580.8), (2034.4, -2584.3), (2035.7, -2589), (2035.2, -2595), (2033.4, -2602), (2030.2, -2612), (2034, -2613), (2044, -2590), (2040, -2577)],      # end of Bygdavegen
]
GRAVEL = [
    [(-1495, -13), (-1437.6, 8.7), (-1400, -87), (-1457.9, -109.3)],      # the gravel pitch at Strandahallen
    [*Point(-4930, 41).buffer(15).exterior.coords], [(-4924, 62), (-4908, 64), (-4903, 48), (-4908, 30), (-4922, 26)],      # round the pavilion on Roalden
]
CLEAR = [[(-1500, -10), (-1437, 17), (-1392, -88), (-1459, -118)], [(-1662, -62), (-1560, -35), (-1577, -83), (-1606, -99), (-1622, -132), (-1650, -112)], [(-3750, -4050), (-3792, -4055), (-3776, -4122), (-3742, -4122)], [(2012, -2578), (2040, -2578), (2037, -2600), (2026, -2612), (2012, -2606)], ASPHALT[0], *ASPHALT[3:7], [(-1109, 696), (-1091, 621), (-1084, 623), (-1072, 572), (-1051, 576), (-1058, 597), (-990, 612), (-984, 660), (-1030, 690), (-1040, 712), (-1066, 706)], [*Point(-4930, 41).buffer(22).exterior.coords],
         [(-1196, -46), (-1184, -59), (-1199, -70), (-1216, -60)], [*Point(2005, -2619).buffer(8).exterior.coords], [(-1668, -210), (-1662, -165), (-1640, -165), (-1618, -190), (-1640, -230)]]      # what the surface model takes for trees there are cars, roofs and lamps
# Strandahallen and the lower secondary school: u along the wall, d out from it
_ha, _he = (-1551.9, -44.56), (-.5413, -.8408); _hall = lambda u, d: (_ha[0] + _he[0]*u + _he[1]*d, _ha[1] + _he[1]*u - _he[0]*d)
_sa, _se = (-1589.6, -87.6), (-.5388, -.8425); _sch = lambda u, d: (_sa[0] + _se[0]*u + _se[1]*d, _sa[1] + _se[1]*u - _se[0]*d)
_box = lambda f, u0, u1, d0, d1: [f(u0, d0), f(u1, d0), f(u1, d1), f(u0, d1)]
ASPHALT += [_box(_hall, -1, 43.5, -1, 11.4), [(-1591, -76), (-1594, -74.5), (-1610, -73), (-1617, -86), (-1625.5, -103), (-1630, -118), (-1632, -131), (-1628, -140), (-1617, -134), (-1606, -112), (-1590, -88), (-1577, -84), (-1573, -77), (-1584, -74)],
            [(-1184.4, -32.2), (-1179.2, -25.2), (-1182.7, -22.6), (-1187.9, -29.6)],      # bay beside the car wash
            [(-1971.5, -29.5), (-1977.2, -31.9), (-1978.1, -30.6), (-1983.2, -27.4), (-1984.6, -25.2), (-1988.9, -21.9), (-1995, -27), (-2001.8, -22.4), (-1998, -16.5), (-1993.8, -12.4), (-1982.9, -21.4), (-1974.6, -26.8)]]      # drive at Tegane 10
ASPHALT += [[_hall(-1, 11), _hall(20, 11), _hall(20, 14), _hall(8, 20), _hall(-1, 20)]]
CLEAR += [_box(_hall, 44, 62, -8, 16), _box(_hall, -1, 46, 0, 14), _box(_sch, -4, 48, 0, 12), [(-1988, -46), (-1977, -32), (-1984, -24), (-1990, -20), (-2000, -34), (-1996, -42)]]
import numpy as np
def local(area, polys):
    c = CEN.get(area)
    return [Polygon([(x - c[0], n - c[1]) for x, n in p]).buffer(0) for p in polys] if c else []

# Ground the laser left out: (outline, height at a point, edges that fall straight into the water). Raised only, never lowered; the land side is blended over 1.5 m.
_o, _d = (183.9, 91.5), (.893, .45)
_q = lambda u, v: (_o[0] + _d[0]*u - _d[1]*v, _o[1] + _d[1]*u + _d[0]*v)
LEVEL = [([_q(-8, -8.5), _q(.2, -8.5), _q(.2, 7), _q(-8, 7)], lambda x, n: 1.97 + .012*((x-_o[0])*_d[0] + (n-_o[1])*_d[1]), [_q(.2, -8.5), _q(.2, 7)])]      # the ferry quay in front of the ramp (estimated: level with the hinge)
# Ground that drops straight down beside a wall. The 1 m grid cannot hold an edge, so the low side reaches under the slab that the model lays on top (src/world/schools.ts).
SET = [(_box(_hall, 21, 46, 12.4, 15), lambda u, d: 120.9 + .05*(u-24), _ha, _he), (_box(_hall, 43.3, 47, -4, 14.2), lambda u, d: 122.35 - .11*np.maximum(d-6.5, 0), _ha, _he), (_box(_hall, 2, 43.3, -4, 10.5), lambda u, d: 118.7 + 0*u, _ha, _he), (_box(_hall, 21, 43.3, 10, 12.4), lambda u, d: 118.7 + 0*u, _ha, _he),
       (_box(_sch, -2, 19, 2.6, 6), lambda u, d: 122.15 + .011*u, _sa, _se), (_box(_sch, -2, 3.4, -4, 2.6), lambda u, d: 122.15 + .011*u, _sa, _se), (_box(_sch, 3.4, 24, -4, 2.6), lambda u, d: 118.6 + 0*u, _sa, _se)]
def level(area, Z):
    import numpy as np; from shapely import contains_xy, distance, points, linestrings
    c = CEN.get(area); H = Z.shape[0]//2
    if area == "core":
        for poly, f, o, e in SET:
            x0, n0, x1, n1 = Polygon(poly).bounds; J, I = np.meshgrid(np.arange(int(x0+H)-1, int(x1+H)+2), np.arange(int(H-n1)-1, int(H-n0)+2)); X, Y = J + .5 - H, H - I - .5; m = contains_xy(Polygon(poly), X, Y); u = (X-o[0])*e[0] + (Y-o[1])*e[1]; d = (X-o[0])*e[1] - (Y-o[1])*e[0]; Z[I, J] = np.where(m, f(u, d), Z[I, J])
    for poly, f, sea in LEVEL if c else []:
        P = Polygon(poly); x0, n0, x1, n1 = P.bounds; J, I = np.meshgrid(np.arange(int(x0-c[0]+H)-1, int(x1-c[0]+H)+2), np.arange(int(H-n1+c[1])-1, int(H-n0+c[1])+2))
        if J.min() < 0 or I.min() < 0 or J.max() >= 2*H or I.max() >= 2*H: continue
        X, Y = J + .5 - H + c[0], H - I - .5 + c[1]; m = contains_xy(P, X, Y); land = P.exterior.difference(linestrings(sea).buffer(.05)); w = np.clip(distance(points(X, Y), land)/1.5, 0, 1)*m; h = Z[I, J]; Z[I, J] = h + np.maximum(f(X, Y) - h, 0)*w; print("quay levelled, cells", int((w > 0).sum()))

def _row(a, b, d, gap=2.5, fill=.5, z=None, seed=1):
    """Parked cars in a row of bays along a-b, each `d` metres deep to the left. Which bays are taken is made up."""
    import math, zlib
    L = math.dist(a, b); e = ((b[0]-a[0])/L, (b[1]-a[1])/L); o = []
    for i in range(int(L/gap)):
        h = (zlib.crc32(f"{seed}_{i}".encode()) & 0xffff)/0xffff
        if h > fill: continue
        u, v = (i+.5)*gap, d/2; t = math.atan2(e[0], -e[1]) + (math.pi if h < fill/3 else 0); o.append([round(a[0]+e[0]*u-e[1]*v, 2), round(a[1]+e[1]*u+e[0]*v, 2), round(t, 3)] + ([z] if z else []))
    return o
D_ = 94.63      # the car deck on Grilstad's roof
BAYS = (_row((-3700.6, -4402), (-3707, -4380), -5, seed=2) + _row((-3714, -4372), (-3729, -4320), -5, fill=.4, seed=3) + _row((-3685, -4409), (-3688.5, -4388), 5, fill=.35, seed=4) + _row((-3690, -4382), (-3702, -4341), 5, fill=.3, seed=5)
        + _row((-3763, -4118), (-3758.5, -4134), 5, 2.6, .4, seed=6) + _row((-1104, 684), (-1095, 645), 5, z=D_, seed=7) + _row((-1090.5, 690), (-1082, 655), 5, fill=.55, z=D_, seed=8) + _row((-1090.5, 690), (-1082, 655), -5, fill=.4, z=D_, seed=9) + _row((-1064, 690), (-1056, 658), -5, fill=.4, z=D_, seed=10) + [[-1203.5, -67.3, 4.0], [-1206, -78, .85]])
