#!/usr/bin/env python3
"""Small deterministic, tileable PBR texture seed generator. Standard library only.
Not a final art-quality texture library; extend and review with actual rendered assets.
"""
import argparse, math, random, struct, zlib, json
from pathlib import Path

PRESETS={'asphalt':((62,61,59),0.0,.83,19), 'concrete':((161,153,139),0.0,.78,14),
         'painted_steel':((112,128,130),0.0,.48,8), 'galvanized_steel':((158,161,160),1.0,.44,13),
         'desert_sand':((192,164,119),0.0,.91,12)}

def png(path,n,channels,rows):
    def chunk(tag,data): return struct.pack('!I',len(data))+tag+data+struct.pack('!I',zlib.crc32(tag+data)&0xffffffff)
    raw=b''.join(b'\x00'+row for row in rows)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',n,n,8,{1:0,3:2,4:6}[channels],0,0,0))+chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b''))

def byte(x):return max(0,min(255,round(x)))

def noise(n,seed):
    rng=random.Random(seed); grids=[]
    for k,amp in [(4,.45),(16,.28),(32,.17),(64,.10)]:
        grid=[[rng.uniform(-1,1) for _ in range(k)] for _ in range(k)];grids.append((k,amp,grid))
    out=[]
    for y in range(n):
        row=[]
        for x in range(n):
            v=0
            for k,amp,g in grids:
                fx=x*k/n;fy=y*k/n;ix=int(fx);iy=int(fy);u=fx-ix;t=fy-iy
                u=u*u*(3-2*u);t=t*t*(3-2*t)
                a=g[iy%k][ix%k]*(1-u)+g[iy%k][(ix+1)%k]*u
                b=g[(iy+1)%k][ix%k]*(1-u)+g[(iy+1)%k][(ix+1)%k]*u
                v+=amp*(a*(1-t)+b*t)
            row.append(v)
        out.append(row)
    return out

def generate(out,n=256,seed=42):
    if n<32 or n>2048 or n&(n-1):raise ValueError('size must be power of two, 32–2048')
    if out.exists() and (not out.is_dir() or any(out.iterdir())):raise ValueError('output must be new or empty')
    out.mkdir(parents=True,exist_ok=True)
    for i,(name,(base,metal,rough,variation)) in enumerate(PRESETS.items()):
        h=noise(n,seed+i*131);folder=out/name;folder.mkdir(); maps={key:[] for key in ('baseColor','normal','roughness','metallic','ao','height','urpMetalSmooth','hdrpMask')}
        for y in range(n):
            rows={k:bytearray() for k in maps}
            for x in range(n):
                v=h[y][x];r=byte((rough+v*.12)*255);m=byte(metal*255);ao=byte(248+v*10);s=255-r
                rows['baseColor'].extend(byte(c+v*variation) for c in base)
                dx=(h[y][(x+1)%n]-h[y][(x-1)%n])*1.8;dy=(h[(y+1)%n][x]-h[(y-1)%n][x])*1.8
                length=math.sqrt(dx*dx+dy*dy+1);rows['normal'].extend(byte((c/length*.5+.5)*255) for c in (-dx,dy,1))
                for k,val in [('roughness',r),('metallic',m),('ao',ao),('height',byte(128+v*90))]:rows[k].append(val)
                rows['urpMetalSmooth'].extend((m,m,m,s));rows['hdrpMask'].extend((m,ao,255,s))
            for k,row in rows.items():maps[k].append(bytes(row))
        for k,rows in maps.items():png(folder/(k+'.png'),n,3 if k in ('baseColor','normal') else 4 if k in ('urpMetalSmooth','hdrpMask') else 1,rows)
    (out/'manifest.json').write_text(json.dumps(dict(seed=seed,size=n,materials=list(PRESETS),license='Original generated seed; review organizational ownership policy',color_space='baseColor sRGB, all data maps linear; normal map import and Y orientation must be verified',limitations='Simple noise-based seed, not finished hero textures. AO is stylized, not baked geometry AO. Check shader map packing.'),indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);p.add_argument('--size',type=int,default=256);p.add_argument('--seed',type=int,default=42);a=p.parse_args()
    try:generate(a.out,a.size,a.seed)
    except (OSError,ValueError) as e:p.exit(1,f'{e}\n')
    print(f'Generated {len(PRESETS)} seed material sets in {a.out}')
if __name__=='__main__':main()
