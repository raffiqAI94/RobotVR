import numpy as np, json, sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
site=sys.argv[1]
b=np.load(f'{site}_blocked.npy'); w=np.load(f'{site}_walk.npy'); j=json.load(open(f'{site}_paths.json')); sp=json.load(open(f'{site}_spatial.json'))
info=sp['info']
x0,z0=j['origin']; nx,nz=j['shape']; c=j['cell']
img=np.ones((nz,nx,3))*0.15; img[b.T]=[0.8,0.1,0.1]; img[w.T]=[0.2,0.65,0.25]
fig,ax=plt.subplots(figsize=(12,13),dpi=80); ax.imshow(img,origin='lower',extent=[x0,x0+nx*c,z0,z0+nz*c])
for p in j['paths']:
    if p['pts']:
        xs,zs=zip(*p['pts']); ax.plot(xs,zs,'y-',lw=2)
for (ax0,az0,bx,bz,n,L) in info['segs']: ax.plot([ax0,bx],[az0,bz],'c--',lw=0.8)
for k,(lx,lz) in info['landings'].items(): ax.plot(lx,lz,'wo',ms=4); ax.text(lx+.3,lz+.3,k,color='w',fontsize=7)
for r in sp['rows']:
    if r['in_nav'] and r['wsize'][0]<40 and r['wsize'][2]<40 and r['wsize'][1]>0.3 and 'Paint' not in r['name']:
        ax.text(r['wcenter'][0],r['wcenter'][2],r['name'][:12],color='yellow',fontsize=5,ha='center')
ax.set_xticks(range(int(x0//5*5),int(x0+nx*c)+1,5)); ax.set_yticks(range(int(z0//5*5),int(z0+nz*c)+1,5)); ax.grid(lw=0.3,color='w',alpha=0.4)
ax.tick_params(labelsize=7)
ax.set_title(f'{site}: approx ground walkable (green, connected to dock), blocked (red), other (dark); yellow = approx A* path')
fig.tight_layout(); fig.savefig(f'{site}_occ.png')
