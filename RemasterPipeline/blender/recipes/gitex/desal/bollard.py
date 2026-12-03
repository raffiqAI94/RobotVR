"""gx.desal.bollard - 168 mm steel pipe guard bollard, cast into the floor, 1.0 m, safety yellow with two black bands
(fictional). Pivot = bollard centre on the hall datum (polished floor top 0.03 in gitex-11: the pipe and grout fillet
start at that level). Placed at the aisle-side corners of the RO pump/motor skids.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib

ASSET = "gx.desal.bollard"
rlib.reset()
b = rlib.Builder(ASSET)
P.bollard(b, 0, 0, .03, 1.0, r=P.OD[6] / 2, mat="painted_steel_yellow", band_mat="black_plastic", bands=((.62, .08), (.80, .08)), seg=32)
P.finish(ASSET, b, {"semantic": "guard bollard (gitex-11)"}, box=(.3, .3, 1.1), tris=(100, 3000), ground_z=-.03)
