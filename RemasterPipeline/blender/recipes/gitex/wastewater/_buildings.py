"""Single-storey plant building generator for gx.wastewater.utility_building_a/b/c (fictional, unbranded).

Frame (contract): pivot = footprint centre on the ground, Blender Z up, +Y = building front (Unity +Z). Metres.
Construction modelled: rendered blockwork walls (plaster_render_sand) 250 mm on a 300 mm concrete plinth band,
flat concrete roof slab behind a parapet with precast coping (concrete_kerb, 30 mm drip overhang both sides),
vertical control joints, roof-line string course, steel doors in pressed-steel frames with vision panels and
canopies on brackets, aluminium windows with precast sills, framed rain louvres (parts.louvre), split-unit AC
condensers on wall brackets with insulated refrigerant lines, downpipes with rainwater heads and shoes, roof
ventilators, roof hatch with guard rail, caged access ladder.

Faces are built in wall_frame coordinates: local x = to the right seen from outside, y = up, z = out of the wall.
Opening tuples (in that face's local coordinates; x = centre along the face):
  ("door", x, w, h)  ("door2", x, w, h)  ("shutter", x, w, h)  ("window", x, z0, w, h)  ("louvre", x, z0, w, h)
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib
from mathutils import Vector, Euler, Matrix

V = Vector
WALL, PLINTH, COPING, ROOF = "plaster_render_sand", "concrete", "concrete_kerb", "concrete"
DOOR, FRAME, ALU, GLASS, GALV = "painted_steel_grey", "painted_steel_charcoal", "aluminium_cladding", "coastal_glazing", "galvanized_steel"
BLK, SS, YEL, IVORY, CU = "black_plastic", "brushed_steel", "painted_steel_yellow", "painted_steel_ivory", "copper"


class Building:
    def __init__(self, b, W_, D_, roof_z, parapet_top, t=.25, plinth=.3):
        self.b, self.W, self.D, self.roof_z, self.top, self.t, self.plinth = b, W_, D_, roof_z, parapet_top, t, plinth
        self.coping_top = parapet_top + .08

    # face frames: name -> (centre on ground at outer surface, outward normal, face length)
    def face(self, name):
        W_, D_ = self.W, self.D
        return {"front": (V((0, D_ / 2, 0)), V((0, 1, 0)), W_), "back": (V((0, -D_ / 2, 0)), V((0, -1, 0)), W_),
                "right": (V((W_ / 2, 0, 0)), V((1, 0, 0)), D_), "left": (V((-W_ / 2, 0, 0)), V((-1, 0, 0)), D_)}[name]

    def fm(self, name, x=0.0, y=0.0, z=0.0):
        c, n, L = self.face(name)
        return P.wall_frame(c, n) @ Matrix.Translation((x, y, z))

    # ------------------------------------------------------------------------------------------ shell
    def wall(self, name, openings):
        """Wall slab of one face from boxes around rectangular openings (x0, x1, y0, y1), parapet included."""
        b, t = self.b, self.t
        c, n, L = self.face(name)
        side = name in ("left", "right")
        u0, u1 = (-L / 2 + t, L / 2 - t) if side else (-L / 2, L / 2)
        holes = [(o[0], o[1], o[2], o[3]) for o in openings]
        us = sorted({u0, u1} | {min(max(h[0], u0), u1) for h in holes} | {min(max(h[1], u0), u1) for h in holes})
        with b.frame(P.wall_frame(c, n)):
            for a, e in zip(us, us[1:]):
                if e - a < 1e-4:
                    continue
                m = (a + e) / 2
                hs = sorted([(h[2], h[3]) for h in holes if h[0] < m < h[1]])
                z = self.plinth - .01
                spans = []
                for za, zb in hs:
                    if za > z:
                        spans.append((z, za))
                    z = max(z, zb)
                if z < self.top:
                    spans.append((z, self.top))
                for za, zb in spans:
                    if zb - za > 1e-4:
                        b.box((m, (za + zb) / 2, -t / 2), (e - a, zb - za, t), WALL)
            # plinth band, 20 mm proud, interrupted at door openings
            pu = [u0 - (.02 if not side else 0), u1 + (.02 if not side else 0)]
            cuts = sorted([(h[0], h[1]) for h in holes if h[2] < self.plinth])
            x = pu[0]
            for ca, cb in cuts + [(pu[1], pu[1])]:
                if ca > x + 1e-4:
                    b.box(((x + ca) / 2, (self.plinth - P.EMBED) / 2, -t / 2 + .01), (ca - x, self.plinth + P.EMBED, t + .02), PLINTH, bevel=.008)
                x = max(x, cb)
            # string course at roof level and control joints
            b.box(((u0 + u1) / 2, self.roof_z + .05, .008), (u1 - u0 + (.03 if not side else 0), .16, .016), WALL)
            nj = int((u1 - u0) / 4.2)
            for k in range(1, nj + 1):
                xj = u0 + (u1 - u0) * k / (nj + 1)
                if any(h[0] - .15 < xj < h[1] + .15 for h in holes):
                    continue
                b.box((xj, (self.plinth + self.top) / 2, .0015), (.012, self.top - self.plinth, .003), BLK)

    def shell(self, faces):
        b, t, W_, D_ = self.b, self.t, self.W, self.D
        for name, ops in faces.items():
            self.wall(name, [self.hole(o) for o in ops])
        # roof slab inside the parapet, coping ring
        b.box((0, 0, self.roof_z - .125), (W_ - 2 * t + .002, D_ - 2 * t + .002, .25), ROOF)
        b.box((0, 0, self.roof_z + .02), (W_ - 2 * t - .02, D_ - 2 * t - .02, .04), ROOF)        # screed / membrane
        ct, cw = self.coping_top, t + .06
        for sy in (-1, 1):
            b.box((0, sy * (D_ / 2 - t / 2), ct - .04), (W_ + .06, cw, .08), COPING, bevel=.008)
        for sx in (-1, 1):
            b.box((sx * (W_ / 2 - t / 2), 0, ct - .04), (cw, D_ - 2 * t - .06 + .002, .08), COPING, bevel=.008)
        # parapet inner upstand flashing
        for sy in (-1, 1):
            b.box((0, sy * (D_ / 2 - t - .01), self.roof_z + .17), (W_ - 2 * t, .02, .3), ROOF)
        for sx in (-1, 1):
            b.box((sx * (W_ / 2 - t - .01), 0, self.roof_z + .17), (.02, D_ - 2 * t, .3), ROOF)

    def hole(self, o):
        k = o[0]
        if k in ("door", "door2", "shutter"):
            _, x, w, h = o[:4]
            return (x - w / 2, x + w / 2, -1.0, h)
        _, x, z0, w, h = o[:5]
        return (x - w / 2, x + w / 2, z0, z0 + h)

    # ------------------------------------------------------------------------------------------ infills
    def infill(self, name, o):
        b, t = self.b, self.t
        k = o[0]
        with b.frame(self.fm(name)):
            if k in ("door", "door2"):
                self._door(o[1], o[2], o[3], 2 if k == "door2" else 1)
            elif k == "shutter":
                self._shutter(o[1], o[2], o[3])
            elif k == "window":
                self._window(*o[1:5])
            elif k == "louvre":
                _, x, z0, w, h = o[:5]
                P.louvre(b, (x, z0 + h / 2, -.07), (0, 0, 1), w, h, up=(0, 1, 0), mat=ALU, pitch=.06, depth=.06, frame=.05, angle=38)
                b.box((x, z0 - .025, .015), (w + .1, .05, .1), COPING, bevel=.006)     # sill
                for s in (-1, 1):                                                          # reveal liners
                    b.box((x + s * (w / 2 + .002), z0 + h / 2, -.12), (.004, h, .1), ALU)

    def _door(self, x, w, h, leaves):
        b = self.b
        f = .06
        for s in (-1, 1):
            b.box((x + s * (w / 2 - f / 2), h / 2, -.06), (f, h, .12), FRAME, bevel=.004)
        b.box((x, h - f / 2, -.06), (w, f, .12), FRAME, bevel=.004)
        lw = (w - 2 * f) / leaves
        for i in range(leaves):
            cx = x - w / 2 + f + lw * (i + .5)
            b.box((cx, (h - f) / 2 + .005, -.09), (lw - .006, h - f - .01, .05), DOOR, bevel=.004)
            for zz in (.35, h - .45):                                                   # pressed panels
                b.box((cx, zz, -.064), (lw - .16, .012, .004), DOOR)
            b.box((cx, .16, -.063), (lw - .06, .28, .003), SS)                          # kick plate
            b.box((cx, 1.55, -.063), (.18, .38, .004), GLASS)                           # vision panel
            hx = cx + (lw / 2 - .09) * (1 if (i % 2 == 0) else -1)
            b.box((hx, 1.05, -.06), (.03, .2, .012), SS)                                # escutcheon
            b.cylinder((hx, 1.12, -.06), (hx, 1.12, -.01), .009, SS, segments=8)
            b.cylinder((hx, 1.12, -.01), (hx - .1 * (1 if i % 2 == 0 else -1), 1.12, -.01), .009, SS, segments=8)
            hingex = cx - (lw / 2 - .005) * (1 if (i % 2 == 0) else -1)
            for zz in (.25, h / 2, h - .35):
                b.cylinder((hingex, zz - .06, -.05), (hingex, zz + .06, -.05), .011, SS, segments=10)
        # landing slab and canopy with brackets, wall light
        b.box((x, .075 - P.EMBED / 2, .6), (w + .6, .15 + P.EMBED, 1.2), PLINTH, bevel=.015)
        cz = h + .3
        b.box((x, cz + .06, .55), (w + .9, .12, 1.1), FRAME, bevel=.006)
        b.box((x, cz + .13, .55), (w + .86, .02, 1.06), ALU)
        b.box((x, cz + .09, 1.1), (w + .9, .18, .03), ALU, bevel=.004)                 # fascia
        for s in (-1, 1):
            xs = x + s * (w / 2 + .3)
            b.box((xs, cz - .1, .035), (.08, .4, .07), FRAME, bevel=.004)             # wall plate
            b.cylinder((xs, cz + .1, 1.0), (xs, cz + .55, .02), .012, SS, segments=8)  # tie rod
            b.box((xs, cz + .55, .02), (.06, .1, .04), SS)
        b.box((x, cz + .02, .02), (w * .5, .03, .04), FRAME)
        lx = x
        b.box((lx, cz - .02, .06), (.3, .14, .12), BLK, bevel=.01)                     # bulkhead light under canopy
        b.box((lx, cz - .095, .07), (.24, .01, .08), "emissive_white")

    def _shutter(self, x, w, h):
        b = self.b
        for s in (-1, 1):
            b.box((x + s * (w / 2 - .04), h / 2, -.05), (.08, h, .1), GALV, bevel=.004)   # guides
        n = int(h / .085)
        for i in range(n):
            zz = .06 + (h - .1) * (i + .5) / n
            b.box((x, zz, -.09), (w - .1, (h - .1) / n - .006, .025), ALU, bevel=.004)
        b.box((x, .03, -.085), (w - .1, .06, .04), ALU)
        b.box((x, h + .25, .12), (w + .3, .5, .24), ALU, bevel=.02)                       # coil box
        b.box((x, .075 - P.EMBED / 2, .9), (w + .6, .15 + P.EMBED, 1.8), PLINTH, bevel=.015)
        for s in (-1, 1):
            with b.frame(W.fm((x + s * (w / 2 + .35), 0, 1.45), z=(0, 1, 0), x=(1, 0, 0))):
                P.bollard(b, 0, 0, .15, .95, r=P.OD[6] / 2, mat=YEL, band_mat=BLK, bands=((.6, .1), (.8, .1)), seg=20)
        b.box((x + w / 2 + .45, 1.3, .05), (.12, .2, .1), "painted_steel_red", bevel=.01)  # push button station
        b.box((x, h + .62, .06), (.3, .14, .12), BLK, bevel=.01)
        b.box((x, h + .545, .07), (.24, .01, .08), "emissive_white")

    def _window(self, x, z0, w, h):
        b = self.b
        f = .05
        for s in (-1, 1):
            b.box((x + s * (w / 2 - f / 2), z0 + h / 2, -.1), (f, h, .08), ALU, bevel=.003)
        for zz in (z0 + f / 2, z0 + h - f / 2):
            b.box((x, zz, -.1), (w, f, .08), ALU, bevel=.003)
        nm = max(1, int(round(w / .8)))
        for i in range(1, nm):
            b.box((x - w / 2 + w * i / nm, z0 + h / 2, -.1), (.04, h, .07), ALU)
        b.box((x, z0 + h / 2, -.12), (w - .02, h - .02, .01), GLASS)
        b.box((x, z0 - .03, .02), (w + .1, .06, .14), COPING, bevel=.008)                 # sill
        for s in (-1, 1):
            b.box((x + s * (w / 2 + .002), z0 + h / 2, -.17), (.004, h, .14), WALL)

    # ------------------------------------------------------------------------------------------ fittings
    def ac_unit(self, name, x, z, pipes_to=None):
        """Split-unit condenser (0.85 x 0.65 x 0.32) on a galvanised wall bracket, fan grille, insulated lines."""
        b = self.b
        with b.frame(self.fm(name)):
            for s in (-1, 1):
                b.box((x + s * .3, z - .06, .2), (.04, .04, .4), GALV)                   # bracket arms
                b.box((x + s * .3, z - .25, .01), (.05, .4, .02), GALV)                  # wall plates
                b.cylinder((x + s * .3, z - .06, .38), (x + s * .3, z - .4, .02), .008, GALV, segments=6)   # struts
            b.box((x, z + .325, .2), (.85, .65, .32), IVORY, bevel=.012)
            b.cylinder((x - .1, z + .33, .36), (x - .1, z + .33, .362), .24, BLK, segments=24)
            for rr in (.08, .16, .23):
                b.torus((x - .1, z + .33, .364), (0, 0, 1), rr, .005, IVORY, segments=20, segments2=4)
            for ang in (0, math.pi / 2):
                with b.frame(W.fm((x - .1, z + .33, .366), z=(0, 0, 1), x=(math.cos(ang), math.sin(ang), 0))):
                    b.box((0, 0, 0), (.46, .012, .006), IVORY)
            b.box((x + .33, z + .2, .2), (.12, .2, .33), IVORY)                          # service cover
            # refrigerant lines: out of the unit side, down and into the wall
            lx = x + .44
            b.tube_path([(lx - .02, z + .25, .2), (lx + .08, z + .25, .2), (lx + .08, z + .25, .08), (lx + .08, z + .9, .06), (lx + .08, z + 1.3, -.02)],
                        .022, BLK, bend_radius=.06, segments=10)
            b.box((lx + .08, z + 1.0, .04), (.08, .06, .06), GALV)

    def downpipe(self, name, x, r=.055):
        """Rainwater head through the parapet, round downpipe with brackets, shoe at the ground."""
        b = self.b
        top = self.roof_z + .12
        with b.frame(self.fm(name)):
            b.box((x, top - .05, .14), (.3, .3, .28), IVORY, bevel=.01)
            b.box((x, top + .08, .02), (.2, .1, .06), IVORY)
            b.cylinder((x, top - .2, .1), (x, .25, .1), r, "painted_steel_grey", segments=16)
            b.tube_path([(x, .3, .1), (x, .12, .1), (x, .05, .25)], r, "painted_steel_grey", bend_radius=.08, segments=16)
            zz = .8
            while zz < top - .4:
                b.cylinder((x, zz - .025, .1), (x, zz + .025, .1), r + .008, GALV, segments=16)
                b.box((x, zz, .03), (.04, .05, .07), GALV)
                zz += 1.5
            b.box((x, .02 - P.EMBED / 2, .3), (.3, .04 + P.EMBED, .4), PLINTH, bevel=.01)     # splash block

    def wall_light(self, name, x, z):
        b = self.b
        with b.frame(self.fm(name)):
            b.box((x, z, .06), (.28, .22, .12), BLK, bevel=.012)
            b.box((x, z - .03, .125), (.22, .12, .01), "emissive_white")

    def sign(self, name, x, z, w=.4, h=.3, kind=None):
        b = self.b
        with b.frame(self.fm(name)):
            if kind:
                P.warning_sign(b, (x, z, 0), (0, 0, 1), size=w, up=(0, 1, 0), kind=kind)
            else:
                P.text_plate(b, (x, z, 0), (0, 0, 1), w, h, up=(0, 1, 0), mat="painted_steel", ink_mat=BLK, border_mat="painted_steel_blue", lines=2)

    def conduit_box(self, name, x, z):
        """Wall isolator / junction box with conduit down into the plinth."""
        b = self.b
        with b.frame(self.fm(name)):
            b.box((x, z, .06), (.25, .32, .12), "painted_steel_grey", bevel=.008)
            b.box((x + .07, z, .125), (.04, .1, .02), "painted_steel_red")
            b.cylinder((x, z - .16, .05), (x, self.plinth, .05), .013, GALV, segments=8)
            b.box((x, z - .2, .02), (.03, .02, .04), GALV)

    def roof_vent(self, x, y, r=.22, kind="mushroom"):
        b = self.b
        z0 = self.roof_z + .04
        b.box((x, y, z0 + .1), (2 * r + .2, 2 * r + .2, .2), ROOF, bevel=.01)                 # upstand
        b.cylinder((x, y, z0 + .2), (x, y, z0 + .6), r * .8, GALV, segments=20)
        if kind == "mushroom":
            b.lathe([(r * .8, .0), (r * 1.6, .02), (r * 1.6, .06), (r * 1.0, .22), (0, .26)], GALV, segments=24, base=(x, y, z0 + .62), caps=False)
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                b.box((x + math.cos(a) * r * .9, y + math.sin(a) * r * .9, z0 + .62), (.02, .02, .06), GALV)
        else:   # turbine ventilator
            b.lathe([(r * .8, 0), (r * 1.2, .08), (r * 1.25, .28), (r * 1.1, .4), (r * .5, .5), (0, .52)], GALV, segments=28, base=(x, y, z0 + .6))
            for k in range(14):
                a = 2 * math.pi * k / 14
                with b.frame(W.fm((x + math.cos(a) * r * 1.24, y + math.sin(a) * r * 1.24, z0 + .78), z=(math.cos(a), math.sin(a), 0))):
                    b.box((0, 0, .004), (.03, .3, .008), GALV, rot=Euler((0, 0, .35)))

    def roof_fan(self, x, y, r=.35, h=.7):
        """Roof exhaust fan: upstand, cylindrical casing with a conical rain cowl."""
        b = self.b
        z0 = self.roof_z + .04
        b.box((x, y, z0 + .15), (2 * r + .3, 2 * r + .3, .3), ROOF, bevel=.01)
        b.cylinder((x, y, z0 + .3), (x, y, z0 + .3 + h), r, ALU, segments=28)
        b.torus((x, y, z0 + .3 + h), (0, 0, 1), r, .015, ALU, segments=28, segments2=6)
        b.box((x + r + .08, y, z0 + .5), (.16, .12, .18), "painted_steel_grey", bevel=.006)
        b.cylinder((x, y, z0 + .3 + h + .06), (x, y, z0 + .3 + h + .3), r * .25, GALV, segments=12)
        b.lathe([(r * 1.25, 0), (r * 1.2, .04), (r * .2, .24), (0, .25)], ALU, segments=28, base=(x, y, z0 + .3 + h + .25))
        for k in range(4):
            a = k * math.pi / 2
            b.box((x + math.cos(a) * r * .65, y + math.sin(a) * r * .65, z0 + .3 + h + .15), (.025, .025, .32), GALV)

    def roof_hatch(self, x, y):
        b = self.b
        z0 = self.roof_z + .04
        b.box((x, y, z0 + .2), (1.0, 1.0, .4), ROOF, bevel=.01)
        b.box((x, y, z0 + .44), (1.08, 1.08, .08), ALU, bevel=.01)
        P.hinge(b, (x - .2, y + .54, z0 + .45), length=.12, r=.01, axis=(1, 0, 0))
        P.hinge(b, (x + .2, y + .54, z0 + .45), length=.12, r=.01, axis=(1, 0, 0))
        pts = [(x - .8, y - .8, z0), (x + .8, y - .8, z0), (x + .8, y + .8, z0), (x - .8, y + .8, z0), (x - .8, y + .05, z0)]
        W.light_rail(b, pts, height=1.1, mat=YEL, post_every=.85)

    def ladder(self, name, x):
        """Caged access ladder on a wall to the roof (stiles return over the coping)."""
        b = self.b
        c, n, L = self.face(name)
        with b.frame(self.fm(name)):
            with b.frame(W.fm((x, 0, .2), z=(0, 1, 0), x=(1, 0, 0))):
                W.light_ladder(b, (0, 0, 0), self.coping_top, (0, 1, 0), mat=GALV, cage=True, cage_from=2.4, ext=1.05, standoff=.2)

    def pipe_out(self, name, x, z, nps=16, out=.7):
        """Air discharge main: through the wall, flanged elbow, down into a grade sleeve (buried main)."""
        b = self.b
        r = P.OD[nps] / 2
        with b.frame(self.fm(name)):
            b.box((x, z, .02), (2 * r + .3, 2 * r + .3, .04), "painted_steel_grey", bevel=.005)     # wall sleeve plate
            pts = [(x, z, -.05), (x, z, out), (x, -.4, out)]
            P.route(b, pts, nps=nps, mat="painted_steel_blue", bend=.6, seg=24)
            W.light_joint(b, (x, z, .3), (0, 0, 1), r, mat="painted_steel_blue", nb=12, seg=24)
            # butterfly valve with gear operator on the vertical leg
            vz = z - 1.05
            b.cylinder((x, vz - .06, out), (x, vz + .06, out), r + .07, "painted_steel_grey", segments=32)
            b.box((x + r + .1, vz, out), (.2, .16, .16), "painted_steel_grey", bevel=.01)
            b.torus((x + r + .22, vz, out), (1, 0, 0), .14, .01, "painted_steel_red", segments=16, segments2=6)
            for k in range(3):
                a = k * 2 * math.pi / 3
                b.cylinder((x + r + .22, vz, out), (x + r + .22, vz + .14 * math.cos(a), out + .14 * math.sin(a)), .007, "painted_steel_red", segments=4)
            b.cylinder((x + r + .228, vz, out), (x + r + .1, vz, out), .02, "painted_steel_grey", segments=8)
            with b.frame(W.fm((x, 0, out), z=(0, 1, 0), x=(1, 0, 0))):
                b.lathe([(r + .13, -P.EMBED), (r + .13, .05), (r + .1, .085), (r + .015, .095), (r + .015, .06)], "concrete", segments=24, caps=False)
