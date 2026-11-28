"""Original, procedural ISO-7010-*style* pictograms for the sign renderer (no copied artwork).

Every pictogram is drawn into a square box with a Pen that maps unit coordinates (0..1, y down) to
pixels. Shapes are plain polygons / ellipses / round-capped strokes; the renderer supersamples, so the
result is anti-aliased after its box reduction.
"""
import math


class Pen:
    def __init__(self, draw, x0, y0, s, fill):
        self.d, self.x0, self.y0, self.s, self.fill = draw, x0, y0, s, fill

    def pt(self, x, y):
        return (self.x0 + x * self.s, self.y0 + y * self.s)

    def poly(self, pts, fill=None):
        self.d.polygon([self.pt(*p) for p in pts], fill=self.fill if fill is None else fill)

    def circle(self, cx, cy, r, fill=None, outline=None, width=0):
        x, y = self.pt(cx, cy)
        rr = r * self.s
        w = max(1, round(width * self.s)) if outline is not None else 0
        self.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=fill, outline=outline, width=w)

    def stroke(self, pts, w, fill=None):
        col = self.fill if fill is None else fill
        P = [self.pt(*p) for p in pts]
        ww = max(1, round(w * self.s))
        self.d.line(P, fill=col, width=ww, joint="curve")
        r = ww / 2
        for x, y in P:                                   # round caps and joints
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=col)

    def rrect(self, x0, y0, x1, y1, r, fill=None):
        a, b = self.pt(x0, y0), self.pt(x1, y1)
        self.d.rounded_rectangle([a, b], radius=r * self.s, fill=self.fill if fill is None else fill)

    def arc(self, cx, cy, r, a0, a1, w, fill=None):
        x, y = self.pt(cx, cy)
        rr = r * self.s
        self.d.arc([x - rr, y - rr, x + rr, y + rr], a0, a1, fill=self.fill if fill is None else fill,
                   width=max(1, round(w * self.s)))


def smooth_closed(pts, n=10):
    """Closed Catmull-Rom spline through pts (unit coords)."""
    out, m = [], len(pts)
    for i in range(m):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    return out


def sub(pts, x0, y0, s):
    return [(x0 + x * s, y0 + y * s) for x, y in pts]


# --------------------------------------------------------------------------------------------- figures
POSES = {  # joint positions in units of figure height h; x relative to the figure centre, facing +x
    "stand": {"head": (0.0, 0.09), "neck": (0.0, 0.21), "hip": (0.0, 0.56),
              "arms": [[(0.0, 0.25), (0.11, 0.40), (0.13, 0.55)], [(0.0, 0.25), (-0.11, 0.40), (-0.13, 0.55)]],
              "legs": [[(0.0, 0.56), (0.06, 0.77), (0.07, 0.97)], [(0.0, 0.56), (-0.06, 0.77), (-0.07, 0.97)]]},
    "walk": {"head": (0.03, 0.09), "neck": (0.01, 0.21), "hip": (-0.02, 0.56),
             "arms": [[(0.01, 0.25), (0.11, 0.38), (0.17, 0.50)], [(0.01, 0.25), (-0.09, 0.37), (-0.15, 0.48)]],
             "legs": [[(-0.02, 0.56), (0.10, 0.76), (0.17, 0.97)], [(-0.02, 0.56), (-0.08, 0.77), (-0.17, 0.95)]]},
    "run": {"head": (0.11, 0.09), "neck": (0.07, 0.21), "hip": (-0.04, 0.52),
            "arms": [[(0.07, 0.25), (0.21, 0.31), (0.28, 0.19)], [(0.07, 0.25), (-0.08, 0.36), (-0.21, 0.31)]],
            "legs": [[(-0.04, 0.52), (0.17, 0.65), (0.15, 0.90)], [(-0.04, 0.52), (-0.13, 0.73), (-0.31, 0.80)]]},
}


def person(p, cx, top, h, pose="stand", fill=None, flip=False):
    P = POSES[pose]
    sx = -1 if flip else 1
    f = lambda q: (cx + sx * q[0] * h, top + q[1] * h)
    p.circle(*f(P["head"]), 0.085 * h, fill=p.fill if fill is None else fill)
    p.stroke([f(P["neck"]), f(P["hip"])], 0.13 * h, fill)
    for limb in P["arms"] + P["legs"]:
        p.stroke([f(q) for q in limb], 0.085 * h, fill)


def arrow(p, x0, y0, x1, y1, w, head=2.4, fill=None):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    hl = w * head
    bx, by = x1 - ux * hl, y1 - uy * hl
    p.stroke([(x0, y0), (bx, by)], w, fill)
    nx, ny = -uy, ux
    p.poly([(x1, y1), (bx + nx * w * 1.5, by + ny * w * 1.5), (bx - nx * w * 1.5, by - ny * w * 1.5)], fill)


FLAME = [(0.50, 0.00), (0.66, 0.20), (0.82, 0.40), (0.88, 0.62), (0.78, 0.84), (0.60, 0.97), (0.40, 0.97),
         (0.20, 0.85), (0.12, 0.62), (0.22, 0.40), (0.34, 0.50), (0.36, 0.26)]
FLAME_IN = [(0.54, 0.46), (0.66, 0.64), (0.62, 0.82), (0.50, 0.88), (0.38, 0.80), (0.42, 0.62)]


def flame(p, x0, y0, s, fill, bg):
    p.poly(smooth_closed(sub(FLAME, x0, y0, s)), fill)
    p.poly(smooth_closed(sub(FLAME_IN, x0, y0, s)), bg)


# --------------------------------------------------------------------------------------------- pictograms
def helmet(p, fg, bg):
    x, y = p.pt(0.17, 0.24)
    x1, y1 = p.pt(0.83, 0.96)
    p.d.chord([x, y, x1, y1], 180, 360, fill=fg)               # shell
    p.rrect(0.43, 0.17, 0.57, 0.32, 0.05, fg)                 # crest ridge
    p.rrect(0.05, 0.57, 0.95, 0.68, 0.045, fg)                # brim
    p.stroke([(0.41, 0.33), (0.39, 0.55)], 0.03, bg)          # rib grooves either side of the ridge
    p.stroke([(0.59, 0.33), (0.61, 0.55)], 0.03, bg)


def glasses(p, fg, bg):
    p.rrect(0.06, 0.34, 0.94, 0.42, 0.03, fg)                 # top bar
    for x0 in (0.09, 0.53):
        p.rrect(x0, 0.36, x0 + 0.38, 0.66, 0.10, fg)
        p.rrect(x0 + 0.05, 0.42, x0 + 0.33, 0.61, 0.07, bg)    # lens
    p.rrect(0.44, 0.40, 0.56, 0.47, 0.02, fg)                 # bridge


BOOT = [(0.24, 0.12), (0.52, 0.12), (0.55, 0.50), (0.70, 0.55), (0.84, 0.62), (0.90, 0.72), (0.88, 0.80),
        (0.20, 0.80), (0.18, 0.60), (0.22, 0.36)]


def safety_shoe(p, fg, bg):
    p.poly(smooth_closed(BOOT, 6), fg)
    p.rrect(0.14, 0.80, 0.94, 0.90, 0.03, fg)                 # sole
    p.stroke([(0.66, 0.58), (0.72, 0.68), (0.72, 0.78)], 0.03, bg)  # toe-cap seam
    for yy in (0.30, 0.40):
        p.stroke([(0.40, yy), (0.53, yy + 0.02)], 0.03, bg)   # laces


def cigarette(p, fg, bg):
    p.rrect(0.12, 0.56, 0.70, 0.66, 0.01, fg)
    p.rrect(0.72, 0.56, 0.84, 0.66, 0.01, fg)                 # filter
    for i, x in enumerate((0.74, 0.80)):                      # smoke wisps
        p.stroke([(x, 0.50), (x - 0.04, 0.42), (x + 0.02, 0.33), (x - 0.03, 0.24)], 0.035, fg)


def lightning(p, fg, bg):
    p.poly([(0.60, 0.04), (0.30, 0.52), (0.48, 0.52), (0.34, 0.96), (0.74, 0.40), (0.54, 0.40), (0.68, 0.04)], fg)


def no_entry_person(p, fg, bg):
    person(p, 0.50, 0.08, 0.84, "walk", fg)


def fire_exit(p, fg, bg):
    p.d.rectangle([p.pt(0.58, 0.10), p.pt(0.94, 0.92)], outline=fg, width=max(1, round(0.07 * p.s)))
    person(p, 0.40, 0.14, 0.70, "run", fg)
    arrow(p, 0.08, 0.84, 0.46, 0.84, 0.065, 2.0, fg)


def assembly_point(p, fg, bg):
    for cx in (0.36, 0.50, 0.64):
        person(p, cx, 0.34, 0.36, "stand", fg)
    w = 0.055
    for (x0, y0, x1, y1) in ((0.06, 0.06, 0.24, 0.24), (0.94, 0.06, 0.76, 0.24),
                             (0.06, 0.94, 0.24, 0.76), (0.94, 0.94, 0.76, 0.76)):
        arrow(p, x0, y0, x1, y1, w, 2.2, fg)


def fire_extinguisher(p, fg, bg):
    p.rrect(0.20, 0.34, 0.46, 0.94, 0.09, fg)                 # cylinder
    p.rrect(0.28, 0.22, 0.38, 0.34, 0.02, fg)                 # valve
    p.stroke([(0.18, 0.20), (0.46, 0.16)], 0.05, fg)          # lever
    p.stroke([(0.38, 0.27), (0.56, 0.32), (0.60, 0.52), (0.58, 0.70)], 0.05, fg)   # hose
    p.poly([(0.54, 0.70), (0.62, 0.70), (0.64, 0.80), (0.52, 0.80)], fg)            # nozzle
    flame(p, 0.62, 0.06, 0.34, fg, bg)


def hose_reel(p, fg, bg):
    p.circle(0.40, 0.56, 0.32, outline=fg, width=0.07)
    p.circle(0.40, 0.56, 0.08, fill=fg)
    p.arc(0.40, 0.56, 0.17, 200, 520, 0.05, fg)
    p.arc(0.40, 0.56, 0.245, 230, 530, 0.05, fg)
    p.stroke([(0.40, 0.875), (0.82, 0.875)], 0.06, fg)        # hose run-out
    p.poly([(0.80, 0.83), (0.96, 0.80), (0.96, 0.95), (0.80, 0.92)], fg)            # nozzle
    flame(p, 0.68, 0.02, 0.30, fg, bg)


def parking_p(p, fg, bg, font_fn=None):
    """White 'P' on a rounded blue square. font_fn(size_px) -> ImageFont (Latin)."""
    p.rrect(0.04, 0.04, 0.96, 0.96, 0.12, bg)
    f = font_fn(int(0.92 * p.s))
    x, y = p.pt(0.5, 0.5)
    p.d.text((x, y), "P", font=f, fill=fg, anchor="mm")


def pedestrian_crossing(p, fg, bg, ink):
    """fg = triangle white, bg = square blue, ink = figure/zebra black."""
    p.rrect(0.03, 0.03, 0.97, 0.97, 0.08, bg)
    p.d.rounded_rectangle([p.pt(0.07, 0.07), p.pt(0.93, 0.93)], radius=0.06 * p.s, outline=fg,
                          width=max(1, round(0.025 * p.s)))
    p.poly([(0.50, 0.12), (0.88, 0.84), (0.12, 0.84)], fg)
    for i in range(4):                                        # zebra bars
        x = 0.28 + i * 0.12
        p.poly([(x, 0.70), (x + 0.07, 0.70), (x + 0.05, 0.79), (x - 0.02, 0.79)], ink)
    person(p, 0.50, 0.33, 0.40, "walk", ink)


DRAW = {"helmet": helmet, "glasses": glasses, "safety_shoe": safety_shoe, "no_smoking": cigarette,
        "lightning": lightning, "no_entry_person": no_entry_person, "fire_exit": fire_exit,
        "assembly_point": assembly_point, "fire_extinguisher": fire_extinguisher, "hose_reel": hose_reel}
