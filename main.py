#!/usr/bin/env python3
"""One Image: a tiny flour-dusted robot proudly hoisting a lopsided sourdough.
Pure-stdlib procedural PNG renderer (1024x1024). No external assets."""
import math, os, random, struct, zlib

W = H = 1024
buf = bytearray(W * H * 3)

def clamp(v): return 0 if v < 0 else 255 if v > 255 else int(v)

def blend(x, y, col, a):
    if a <= 0 or x < 0 or y < 0 or x >= W or y >= H: return
    if a > 1: a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    buf[i]   = clamp(buf[i]   * ia + col[0] * a)
    buf[i+1] = clamp(buf[i+1] * ia + col[1] * a)
    buf[i+2] = clamp(buf[i+2] * ia + col[2] * a)

def gradient(top, bottom):
    for y in range(H):
        t = y / (H - 1)
        r = clamp(top[0] + (bottom[0]-top[0])*t)
        g = clamp(top[1] + (bottom[1]-top[1])*t)
        b = clamp(top[2] + (bottom[2]-top[2])*t)
        row = bytes((r, g, b)) * W
        buf[y*W*3:(y+1)*W*3] = row

def ellipse(cx, cy, rx, ry, col, a=1.0, rot=0.0, ring=0.0):
    """Filled (or ring) ellipse with ~1.5px anti-aliased edge."""
    cr, sr = math.cos(rot), math.sin(rot)
    ext = max(rx, ry) + 3
    x0, x1 = max(0, int(cx-ext)), min(W-1, int(cx+ext))
    y0, y1 = max(0, int(cy-ext)), min(H-1, int(cy+ext))
    for y in range(y0, y1+1):
        dy = y - cy
        for x in range(x0, x1+1):
            dx = x - cx
            u = (dx*cr + dy*sr) / rx
            v = (-dx*sr + dy*cr) / ry
            d = math.sqrt(u*u + v*v)          # 1.0 on the rim
            scale = min(rx, ry)
            if ring:
                dist = abs(d - 1.0) * scale - ring/2
            else:
                dist = (d - 1.0) * scale
            cov = 0.5 - dist / 1.6
            if cov > 0:
                blend(x, y, col, a * min(1.0, cov))

def rrect(cx, cy, hw, hh, rad, col, a=1.0, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)
    ext = max(hw, hh) + abs(min(hw, hh)*sr) + 3
    x0, x1 = max(0, int(cx-ext)), min(W-1, int(cx+ext))
    y0, y1 = max(0, int(cy-ext)), min(H-1, int(cy+ext))
    for y in range(y0, y1+1):
        dy = y - cy
        for x in range(x0, x1+1):
            dx = x - cx
            u = abs(dx*cr + dy*sr) - (hw - rad)
            v = abs(-dx*sr + dy*cr) - (hh - rad)
            ax, ay = max(u, 0.0), max(v, 0.0)
            dist = math.hypot(ax, ay) + min(max(u, v), 0.0) - rad
            cov = 0.5 - dist / 1.6
            if cov > 0:
                blend(x, y, col, a * min(1.0, cov))

def capsule(xa, ya, xb, yb, width, col, a=1.0):
    hw = width / 2
    x0, x1 = max(0, int(min(xa, xb)-hw-3)), min(W-1, int(max(xa, xb)+hw+3))
    y0, y1 = max(0, int(min(ya, yb)-hw-3)), min(H-1, int(max(ya, yb)+hw+3))
    vx, vy = xb-xa, yb-ya
    L2 = vx*vx + vy*vy or 1.0
    for y in range(y0, y1+1):
        for x in range(x0, x1+1):
            t = max(0.0, min(1.0, ((x-xa)*vx + (y-ya)*vy) / L2))
            dist = math.hypot(x-(xa+vx*t), y-(ya+vy*t)) - hw
            cov = 0.5 - dist / 1.6
            if cov > 0:
                blend(x, y, col, a * min(1.0, cov))

def poly(pts, col, a=1.0):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, x1 = max(0, int(min(xs))-3), min(W-1, int(max(xs))+3)
    y0, y1 = max(0, int(min(ys))-3), min(H-1, int(max(ys))+3)
    n = len(pts)
    for y in range(y0, y1+1):
        for x in range(x0, x1+1):
            inside = False; dmin = 1e9
            for i in range(n):
                xa, ya = pts[i]; xb, yb = pts[(i+1) % n]
                if (ya > y) != (yb > y):
                    if x < (xb-xa) * (y-ya) / (yb-ya) + xa:
                        inside = not inside
                vx, vy = xb-xa, yb-ya
                L2 = vx*vx + vy*vy or 1.0
                t = max(0.0, min(1.0, ((x-xa)*vx + (y-ya)*vy) / L2))
                d = math.hypot(x-(xa+vx*t), y-(ya+vy*t))
                if d < dmin: dmin = d
            dist = -dmin if inside else dmin
            cov = 0.5 - dist / 1.6
            if cov > 0:
                blend(x, y, col, a * min(1.0, cov))

def bezier(p0, p1, p2, p3, width, col, a=1.0, steps=26):
    prev = p0
    for i in range(1, steps+1):
        t = i / steps; s = 1-t
        x = s**3*p0[0] + 3*s*s*t*p1[0] + 3*s*t*t*p2[0] + t**3*p3[0]
        y = s**3*p0[1] + 3*s*s*t*p1[1] + 3*s*t*t*p2[1] + t**3*p3[1]
        capsule(prev[0], prev[1], x, y, width, col, a)
        prev = (x, y)

def heart(cx, cy, s, col, a=1.0):
    ellipse(cx-0.42*s, cy-0.25*s, 0.46*s, 0.46*s, col, a)
    ellipse(cx+0.42*s, cy-0.25*s, 0.46*s, 0.46*s, col, a)
    poly([(cx-0.82*s, cy-0.05*s), (cx+0.82*s, cy-0.05*s), (cx, cy+0.95*s)], col, a)

def sparkle(cx, cy, s, col, a=1.0):
    poly([(cx, cy-s), (cx+0.22*s, cy-0.22*s), (cx+s, cy), (cx+0.22*s, cy+0.22*s),
          (cx, cy+s), (cx-0.22*s, cy+0.22*s), (cx-s, cy), (cx-0.22*s, cy-0.22*s)], col, a)

# palette
CREAM=(255,243,214); PEACH=(255,214,165); TEAL=(43,122,120); TEAL_D=(30,92,92)
MINT=(126,205,187); MINT_D=(74,158,148); INK=(38,58,64); WHITE=(255,252,244)
GOLD=(222,150,62); GOLD_L=(244,183,96); GOLD_D=(176,102,38); CRUST=(146,76,30)
PINK=(255,138,128); RED=(214,69,65); WOOD=(168,106,62); WOOD_D=(128,76,42)

def draw():
    gradient(CREAM, PEACH)
    # sunburst rays behind arch, very soft
    for i in range(12):
        ang = i * math.pi / 6
        poly([(512, 500),
              (512+760*math.cos(ang-0.07), 500+760*math.sin(ang-0.07)),
              (512+760*math.cos(ang+0.07), 500+760*math.sin(ang+0.07))],
             (255, 226, 170), 0.35)
    # teal arch stage
    rrect(512, 470, 386, 430, 190, TEAL)
    rrect(512, 470, 356, 402, 168, (63, 148, 142))
    ellipse(512, 470, 330, 372, (92, 175, 163), 0.55)
    # (bunting removed: the loaf is the star)
    # counter / floor
    rrect(512, 932, 512, 96, 10, WOOD)
    rrect(512, 848, 512, 26, 12, (196, 132, 80))
    for gx in range(90, 1000, 150):
        capsule(gx, 890, gx+70, 890, 5, WOOD_D, 0.35)
        capsule(gx+30, 950, gx+110, 950, 5, WOOD_D, 0.3)
    # soft shadow under robot
    ellipse(512, 862, 265, 42, (90, 50, 30), 0.30)
    ellipse(512, 858, 200, 30, (90, 50, 30), 0.25)

    # side props: flour sack (left), mixing bowl (right)
    rrect(196, 782, 66, 74, 26, (244, 231, 205))
    rrect(196, 716, 58, 20, 16, (225, 205, 172))
    ellipse(196, 706, 44, 16, WHITE)
    capsule(196, 824, 196, 752, 6, GOLD_D)
    for wy in (762, 784, 806):
        ellipse(180, wy, 17, 9, GOLD, rot=-0.7)
        ellipse(212, wy, 17, 9, GOLD, rot=0.7)
    ellipse(830, 812, 86, 30, TEAL_D)
    poly([(748, 806), (912, 806), (878, 862), (782, 862)], TEAL)
    ellipse(830, 802, 80, 24, (250, 240, 218))
    capsule(872, 792, 918, 724, 13, WOOD)
    ellipse(922, 716, 17, 24, WOOD, rot=0.6)

    # ---- body ----
    rrect(512, 706, 138, 122, 62, MINT)
    rrect(512, 706, 138, 122, 62, MINT_D, 0.0)
    ellipse(512, 640, 120, 42, (168, 226, 210), 0.8)  # chest light
    # apron
    poly([(440, 648), (584, 648), (606, 782), (418, 782)], WHITE)
    rrect(512, 782, 96, 16, 14, WHITE)
    capsule(440, 648, 584, 648, 10, PINK)
    rrect(512, 742, 52, 32, 14, (255, 233, 220))     # pocket
    heart(512, 700, 24, RED)
    capsule(466, 640, 478, 596, 12, PINK)            # apron straps
    capsule(558, 640, 546, 596, 12, PINK)
    # belly dial
    ellipse(512, 606, 22, 22, GOLD_L)
    ellipse(512, 606, 22, 22, INK, ring=5)
    capsule(512, 606, 524, 594, 5, RED)

    # ---- head ----
    capsule(512, 600, 512, 566, 42, MINT_D)          # neck
    ellipse(368, 486, 30, 44, MINT_D)                 # ears
    ellipse(656, 486, 30, 44, MINT_D)
    ellipse(368, 486, 14, 24, GOLD_L)
    ellipse(656, 486, 14, 24, GOLD_L)
    rrect(512, 478, 168, 136, 74, (250, 248, 238))
    rrect(512, 478, 168, 136, 74, (210, 226, 218), 0.35)
    ellipse(452, 392, 108, 40, WHITE, 0.9, rot=-0.12)  # head highlight
    # face screen
    rrect(512, 490, 132, 104, 56, (34, 66, 72))
    ellipse(462, 428, 82, 34, (86, 140, 140), 0.55, rot=-0.15)
    # eyes looking UP at the loaf, huge and earnest
    for ex in (462, 562):
        ellipse(ex, 472, 34, 42, WHITE)
        ellipse(ex, 452, 19, 24, INK)                # pupil high
        ellipse(ex-6, 442, 7, 9, WHITE)
        ellipse(ex+7, 460, 4, 5, WHITE, 0.9)
    # raised brows
    bezier((424, 420), (448, 404), (478, 404), (500, 418), 9, WHITE, 0.95)
    bezier((524, 418), (546, 404), (576, 404), (600, 420), 9, WHITE, 0.95)
    # cheeks
    ellipse(424, 528, 26, 16, PINK, 0.9)
    ellipse(600, 528, 26, 16, PINK, 0.9)
    # proud open grin
    poly([(466, 530), (558, 530), (542, 580), (482, 580)], (120, 40, 44))
    ellipse(512, 540, 44, 13, WHITE)                 # teeth
    ellipse(512, 572, 27, 11, PINK)                  # tongue
    bezier((470, 530), (492, 544), (532, 544), (554, 530), 8, WHITE, 0.0)
    # ---- arms behind loaf/body (raised, straining) ----
    capsule(384, 696, 266, 600, 48, (168, 226, 210))          # left upper arm, elbow out
    capsule(266, 600, 302, 386, 44, MINT)            # left forearm up to loaf
    capsule(640, 696, 758, 600, 48, (168, 226, 210))
    capsule(758, 600, 722, 386, 44, MINT)
    ellipse(384, 696, 24, 24, TEAL_D)                # shoulder joints
    ellipse(640, 696, 24, 24, TEAL_D)
    ellipse(266, 600, 29, 29, TEAL_D)                # elbow joints
    ellipse(758, 600, 29, 29, TEAL_D)
    ellipse(266, 600, 12, 12, GOLD_L)
    ellipse(758, 600, 12, 12, GOLD_L)

    # ---- legs & feet (one slipping in flour) ----
    capsule(452, 800, 428, 848, 44, MINT_D)
    capsule(572, 800, 622, 842, 44, MINT_D)
    rrect(414, 856, 56, 24, 22, RED)                 # left boot
    rrect(648, 850, 58, 24, 22, RED, rot=-0.16)      # right boot sliding
    rrect(414, 838, 50, 12, 10, WHITE)
    rrect(648, 832, 50, 12, 10, WHITE, rot=-0.16)
    ellipse(712, 868, 66, 15, WHITE, 0.9)            # flour skid
    ellipse(742, 862, 34, 10, WHITE, 0.8)


    # ---- THE LOAF: hilariously lopsided, bigger than the robot ----
    # deflated right tail first
    ellipse(756, 300, 96, 58, GOLD, rot=0.42)
    ellipse(806, 338, 52, 34, GOLD_D, 0.85, rot=0.42)
    # main body, leaning left
    ellipse(486, 238, 292, 152, GOLD, rot=-0.10)
    # giant inflated left dome
    ellipse(332, 196, 168, 128, GOLD_L, rot=-0.22)
    ellipse(300, 150, 104, 72, (250, 205, 130), 0.95, rot=-0.3)
    # crust shading bottom + right
    ellipse(500, 330, 250, 74, GOLD_D, 0.55, rot=-0.06)
    ellipse(690, 286, 110, 66, GOLD_D, 0.45, rot=0.25)
    ellipse(486, 238, 292, 152, CRUST, 0.9, rot=-0.10, ring=7)
    # flour dusting on top
    ellipse(368, 138, 96, 34, WHITE, 0.75, rot=-0.28)
    ellipse(540, 150, 80, 26, WHITE, 0.6, rot=-0.08)
    ellipse(660, 196, 52, 20, WHITE, 0.5, rot=0.15)
    # scoring slashes (cream gashes)
    for (x, y, r) in [(318, 216, -0.5), (452, 196, -0.45), (580, 210, -0.4), (690, 248, -0.3)]:
        ellipse(x, y, 58, 17, (255, 238, 205), 0.98, rot=r)
        ellipse(x, y+4, 46, 10, (255, 250, 232), 0.98, rot=r)
    # little burst bubble / ear on top
    ellipse(452, 96, 44, 30, GOLD_L, rot=-0.4)
    ellipse(452, 96, 44, 30, CRUST, 0.8, rot=-0.4, ring=5)
    ellipse(742, 336, 84, 60, GOLD, rot=0.55)        # sagging droopy lobe
    ellipse(768, 368, 48, 36, GOLD_D, 0.7, rot=0.55)
    # hands gripping loaf bottom (over crust)
    for hx, hy in [(306, 372), (718, 372)]:
        ellipse(hx, hy, 42, 36, (250, 248, 238))
        for f in (-24, 0, 24):
            ellipse(hx+f, hy-30, 13, 20, (250, 248, 238))
        ellipse(hx, hy+8, 30, 20, (225, 235, 228), 0.8)
    # flour handprints on loaf
    ellipse(392, 300, 20, 16, WHITE, 0.65)
    ellipse(640, 310, 18, 14, WHITE, 0.6)

    # steam hearts + sparkles
    heart(196, 210, 26, PINK, 0.95)
    heart(842, 176, 30, PINK, 0.95)
    heart(788, 104, 20, RED, 0.9)
    heart(250, 110, 18, RED, 0.9)
    sparkle(150, 330, 26, GOLD_L)
    sparkle(884, 330, 30, GOLD_L)
    sparkle(866, 470, 20, WHITE, 0.95)
    sparkle(158, 486, 20, WHITE, 0.95)
    sparkle(620, 84, 22, GOLD_L)
    # sweat / effort drops
    for (x, y) in [(216, 508), (808, 508)]:
        ellipse(x, y, 13, 20, (140, 210, 235))
        poly([(x-12, y-6), (x+12, y-6), (x, y-38)], (140, 210, 235))

    # flour dust everywhere: face, body, air, floor
    rnd = random.Random(7)
    for _ in range(90):
        x = rnd.uniform(180, 844); y = rnd.uniform(90, 850); r = rnd.uniform(2, 6)
        ellipse(x, y, r, r*0.8, WHITE, rnd.uniform(0.25, 0.7))
    for (x, y, r) in [(420, 560, 16), (606, 556, 13), (452, 668, 14), (578, 730, 17),
                      (486, 788, 12), (392, 470, 12), (636, 452, 11), (512, 368, 13)]:
        ellipse(x, y, r, r*0.7, WHITE, 0.85)
    ellipse(458, 736, 16, 14, (255, 214, 200), 0.95)  # floury handprint on apron
    for fx in (-16, 0, 16):
        ellipse(458+fx, 714, 7, 11, (255, 214, 200), 0.95)
    # flour puffs at feet
    for (x, y, r) in [(330, 862, 34), (382, 874, 26), (660, 874, 30), (716, 864, 24)]:
        ellipse(x, y, r, r*0.55, WHITE, 0.92)
    # vignette corners
    for (x, y) in [(0, 0), (W, 0), (0, H), (W, H)]:
        ellipse(x, y, 330, 330, (120, 60, 30), 0.10)

def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y*stride:(y+1)*stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

if __name__ == "__main__":
    draw()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    print("wrote", out, write_png(out), "bytes")
