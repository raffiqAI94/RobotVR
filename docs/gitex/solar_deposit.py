"""Bake the fictional PV-R17 dried residue from the study's CC0 gravel surface.

Run from any directory with Python, Pillow, NumPy and SciPy.
"""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

textures = Path(__file__).resolve().parents[2] / "Assets/TatweerSolarStudy/Textures"
size = 384
rng = np.random.default_rng(17)
y, x = np.mgrid[-1:1:complex(size), -1:1:complex(size)]

def noise(sigma):
    field = gaussian_filter(rng.normal(size=(size, size)), sigma, mode="reflect")
    return (field - field.mean()) / field.std()

variation = noise(12) * .055 + noise(3) * .027 + noise(.65) * .019
radius = np.sqrt((x + .13 * np.sin(3*y) - .14*y)**2 + (1.17*y)**2)
angle = np.arctan2(y, x)
edge = radius - (.68 + .12*np.sin(3*angle+.4) + .06*np.sin(6*angle) + variation)
halo = np.exp(-np.maximum(edge, 0) * 18)
grain = np.asarray(Image.open(textures / 'Gulf_aggregate_albedo.jpg').convert('L').crop((64,64,64+size,64+size))) / 255
streak = .5+.5*np.sin(26*(x-.11*y**2)+.4*noise(8))
dryness = np.clip(.27+.3*grain+.17*streak+.10*noise(4)+.18*np.exp(-np.abs(edge)*18),0,1)
color = np.array([98,86,70])[None,None,:] + dryness[:,:,None]*np.array([112,111,103])
alpha = np.clip(.50-edge*21 + noise(.6)*.14,0,1)
pits = (noise(1.8) > 1.45) & (noise(7) > -.2)
alpha[pits] *= .20
speck = (rng.uniform(size=(size,size)) < halo*.23) & (radius<.98)
alpha[speck] = np.maximum(alpha[speck],.72)
rgba = np.dstack((np.clip(color,0,255).astype(np.uint8),(alpha*255).astype(np.uint8)))
Image.fromarray(rgba,'RGBA').save(textures / 'PV_deposit.png')
