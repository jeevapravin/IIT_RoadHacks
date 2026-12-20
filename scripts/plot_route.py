"""Generate slide evidence figure (optional matplotlib)."""
from pathlib import Path
import json,math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
root=Path(__file__).resolve().parents[1]
j=json.load(open(root/'data'/'vandalur_routes.json'))
p=j['pins'];s=p['S1'];origin=(s['lon'],s['lat'])
def xy(q):return [(q[0]-origin[0])*111.32*math.cos(math.radians(origin[1])),(q[1]-origin[1])*110.57]
def path(k):return list(zip(*(xy(q) for q in j['routes'][k]['geometry'])))
fig,axes=plt.subplots(1,2,figsize=(13.6,6.3),dpi=180,gridspec_kw={'width_ratios':[1.2,1]})
fig.patch.set_facecolor('#f7fafb')
colors={'A1-S1':'#b86d19','A2-S1':'#087d72'}
for ax in axes:
 ax.set_facecolor('#eef4f5');ax.grid(True,alpha=.6,color='#cbdde0');ax.set_axisbelow(True)
 for k,c in colors.items():
  x,y=path(k);ax.plot(x,y,color='white',lw=7,zorder=2);ax.plot(x,y,color=c,lw=3.6,zorder=3,alpha=.96)
 for k,caption,c in [('A1','U1','#b86d19'),('A2','U2','#087d72'),('S1','Scene','#c44548')]:
  x,y=xy([p[k]['lon'],p[k]['lat']]);ax.scatter([x],[y],s=115,c=c,edgecolors='white',linewidths=1.8,zorder=5)
  if ax is axes[0] and k=='A1': continue
  if ax is axes[1] and k=='A2': continue
  ax.annotate(caption,(x,y),xytext=(11,(-15 if k=='S1' else 9)),textcoords='offset points',fontsize=11,fontweight=600,color='#142e3c',bbox=dict(boxstyle='round,pad=.25',fc='white',ec='none',alpha=.92),zorder=6)
 ax.set_aspect('equal',adjustable='box')
 ax.tick_params(axis='both',colors='#57717e',labelsize=9)
 for spine in ax.spines.values():spine.set_color('#c9dade')
axes[0].set_title('Full directed access routes',loc='left',fontsize=15,fontweight='bold',color='#142e3c',pad=12)
axes[1].set_title('Scene detail · opposite access paths',loc='left',fontsize=15,fontweight='bold',color='#142e3c',pad=12)
full=[xy(q) for k in colors for q in j['routes'][k]['geometry']]
xs,ys=zip(*full);axes[0].set_xlim(min(xs)-.12,max(xs)+.12);axes[0].set_ylim(min(ys)-.09,max(ys)+.09)
axes[1].set_xlim(-.10,.10);axes[1].set_ylim(-.13,.14)
for ax in axes: ax.set_xlabel('East offset from scene (km)',fontsize=10,color='#57717e')
axes[0].set_ylabel('North offset (km)',fontsize=10,color='#57717e')
axes[1].yaxis.set_major_locator(MultipleLocator(.05));axes[1].xaxis.set_major_locator(MultipleLocator(.05))
fig.suptitle('A nearby unit can face a longer road-network approach',x=.035,ha='left',fontsize=22,fontweight='bold',color='#102b3b',y=.98)
fig.text(.035,.908,'Vandalur flyover  •  Real OSRM geometry; hypothetical incident and unit positions',fontsize=12,color='#57717e')
fig.legend(handles=[Line2D([0],[0],color=colors['A1-S1'],lw=4,label='Unit 01: 3.00 km / 197.3 s'),Line2D([0],[0],color=colors['A2-S1'],lw=4,label='Unit 02: 0.54 km / 51.2 s')],loc='lower center',bbox_to_anchor=(.51,.065),ncol=2,frameon=False,fontsize=11)
fig.text(.035,.022,'Source: route capture, 20 Dec 2026 · OSRM / © OpenStreetMap contributors. No live traffic; estimated driving only.',fontsize=10,color='#57717e')
fig.subplots_adjust(top=.83,bottom=.20,left=.07,right=.98,wspace=.20)
fig.savefig(root/'docs'/'route_evidence.png',dpi=160,facecolor=fig.get_facecolor(),bbox_inches='tight',pad_inches=.18)
