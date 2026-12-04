"""Figures use recorded schedules or direct small-QUBO arithmetic, never new routes."""
import pandas as pd
import plotly.graph_objects as go
from project_data import clock,clock_seconds

COLORS={'Delivery':'#1c7895','Pickup':'#c47d27','Depot':'#7a8894','Seyahat':'#91a4b2','Bekleme':'#c6e1eb'}
def style(fig,height=400):
 fig.update_layout(height=height,font=dict(family='Arial, sans-serif',size=13,color='#233b4a'),paper_bgcolor='#ffffff',plot_bgcolor='#ffffff',margin=dict(l=24,r=25,t=35,b=40),legend=dict(orientation='h',y=1.13,x=0),hoverlabel=dict(bgcolor='white'),modebar=dict(remove=['lasso2d','select2d']))
 fig.update_xaxes(showgrid=True,gridcolor='#e9eef1',zeroline=False);fig.update_yaxes(showgrid=False,zeroline=False)
 return fig

def home_comparison(bundle):
 s=bundle['summary'];frame=bundle['raw']['factorial'];r=frame[(frame['H']=='3000')&(frame['cap']=='28')&(frame['engine']=='exact')].iloc[0]
 df=bundle['raw']['qaoa_routes'];v=df[df['valid'].astype(str).str.lower()=='true'].iloc[0]
 names=['OR-Tools referansı','Final · klasik global','RH · kesin klasik','QAOA simülasyonu + filtre'];values=[float(s['reference_km']),float(s['km']),float(r['best_km']),float(v['end_km'])];vehicles=[s['reference_vehicles'],s['vehicles'],int(r['vehicles']),int(v['vehicles'])]
 fig=go.Figure(go.Bar(y=names,x=values,orientation='h',marker_color=['#8b9ba6','#165d74','#438ca3','#c18a44'],customdata=vehicles,text=[f'{x:.5f} km' for x in values],textposition='outside',cliponaxis=False,hovertemplate='%{y}<br>%{x:.5f} km<br>%{customdata} aktif araç<extra></extra>'))
 fig.update_yaxes(autorange='reversed');fig.update_xaxes(title='Gerçek toplam rota mesafesi (km)',range=[0,max(values)*1.16]);return style(fig,350)

def timeline(bundle,vehicle=None,window=None):
 df=bundle['routes'];df=df[df['sequence']>0]
 if vehicle is not None:df=df[df['vehicle_id']==vehicle]
 groups={'Seyahat':[], 'Bekleme':[], 'Delivery hizmet':[], 'Pickup hizmet':[]}
 for _,r in df.iterrows():
  arrival=float(r['arrival_ticks'])/100;start=float(r['service_start_ticks'])/100;travel=float(r['travel_ticks'])/100;service=float(r['service_ticks'])/100;y=f"Araç {int(r['vehicle_id'])}"
  values=[('Seyahat',arrival-travel,travel),('Bekleme',arrival,start-arrival)]
  if service:values.append((r['stop_type']+' hizmet',start,service))
  for kind,base,duration in values:
   if duration>0:groups[kind].append((y,base,duration,int(r['original_id'])))
 fig=go.Figure()
 for kind,rows in groups.items():
  color=COLORS[kind] if kind in COLORS else COLORS[kind.split()[0]]
  if rows:fig.add_trace(go.Bar(name=kind,y=[r[0] for r in rows],x=[r[2] for r in rows],base=[r[1] for r in rows],orientation='h',marker_color=color,customdata=[[r[3],clock(r[1]),clock(r[1]+r[2])] for r in rows],hovertemplate='%{y}<br>Orijinal ID:%{customdata[0]}<br>%{customdata[1]} → %{customdata[2]}<extra>%{fullData.name}</extra>'))
 fig.update_layout(barmode='overlay',bargap=.38)
 fig.update_xaxes(range=[0,28800],tickvals=list(range(0,28801,3600)),ticktext=[clock(x,False) for x in range(0,28801,3600)],title='Planın saat çizelgesi (kaynak CSV)')
 fig.update_yaxes(autorange='reversed')
 if window:
  left,right=window;fig.add_vrect(x0=left,x1=right,fillcolor='#5ab2be',opacity=.18,line_color='#126b82',layer='below',annotation_text='Öğretici pencere',annotation_position='top left')
 return style(fig,370 if vehicle is None else 250)

def customer_windows(bundle,vehicle):
 df=bundle['schedule'];df=df[df['vehicle']==vehicle];fig=go.Figure();labels=[]
 for _,r in df.iterrows():
  y=f"{int(r['position'])}. ID {int(r['original_node'])}";labels.append(y);ready=clock_seconds(r['earliest']);due=clock_seconds(r['latest']);start=clock_seconds(r['service_start']);end=clock_seconds(r['service_end'])
  fig.add_trace(go.Scatter(x=[ready,due],y=[y,y],mode='lines',line=dict(color='#d7e0e6',width=15),showlegend=False,hovertemplate=f"{y}<br>Arr:{r['earliest']}<br>Due:{r['latest']}<extra></extra>"))
  fig.add_trace(go.Scatter(x=[start,end],y=[y,y],mode='lines+markers',line=dict(color=COLORS[r['kind']],width=7),marker=dict(size=6),showlegend=False,hovertemplate=f"{y}<br>{r['kind']}<br>Başlangıç:{r['service_start']}<br>Bitiş:{r['service_end']}<extra></extra>"))
 fig.update_yaxes(categoryorder='array',categoryarray=list(reversed(labels)));fig.update_xaxes(range=[0,28800],tickvals=list(range(0,28801,3600)),ticktext=[clock(x,False) for x in range(0,28801,3600)],title='Gri: izin verilen hizmet başlangıcı; renk: gerçek hizmet')
 return style(fig,max(320,36*len(df)+95))

def visit_order(bundle,vehicle):
 df=bundle['routes'];df=df[df['vehicle_id']==vehicle].sort_values('sequence');fig=go.Figure(go.Scatter(x=df['sequence'],y=[0]*len(df),mode='lines+markers+text',text=df['original_id'].astype(int).astype(str),textposition='top center',marker=dict(size=20,color=[COLORS[k] for k in df['stop_type']]),line=dict(color='#c6d2da',width=2),customdata=df[['stop_type','arrival_time','service_start_time','load_after_lbs']].values.tolist(),hovertemplate='Ziyaret%{x}<br>Orijinal ID:%{text}<br>%{customdata[0]}<br>Varış:%{customdata[1]}<br>Hizmet:%{customdata[2]}<br>Son yük:%{customdata[3]} lbs<extra></extra>'))
 fig.update_xaxes(title='Ziyaret konumu',dtick=1);fig.update_yaxes(visible=False,range=[-.4,.65]);return style(fig,220)

def loads(bundle,vehicle):
 df=bundle['routes'];df=df[df['vehicle_id']==vehicle].sort_values('sequence');fig=go.Figure(go.Scatter(x=df['sequence'],y=df['load_after_lbs'],mode='lines+markers',line=dict(color='#126b82',width=3,shape='hv'),customdata=df['original_id'].astype(int).tolist(),hovertemplate='Ziyaret%{x}<br>ID%{customdata}<br>Gerçek yük:%{y} lbs<extra></extra>'))
 fig.add_hline(y=37000,line_dash='dash',line_color='#ba5b50',annotation_text='37.000 lbs kapasite');fig.update_yaxes(range=[0,39500],title='Ziyaret sonrası yük (lbs)');fig.update_xaxes(title='Ziyaret konumu',dtick=1);return style(fig,310)

def energy_states(model,bits):
 states=model.states();minimum=min(x['energy_fraction'] for x in states);selected=''.join(map(str,reversed(bits)));colors=['#287f78' if x['energy_fraction']==minimum else '#bb6256' if not x['valid'] else '#9bb9c7' for x in states]
 fig=go.Figure(go.Bar(x=[x['qiskit'] for x in states],y=[x['energy'] for x in states],marker_color=colors,customdata=[[x['variable_bits'],x['conflicts']] for x in states],hovertemplate='Qiskit:%{x}<br>Değişken sırası:%{customdata[0]}<br>Enerji:%{y:.2f}<br>Çatışma:%{customdata[1]}<extra></extra>'))
 selected_state=next(x for x in states if x['qiskit']==selected);fig.add_trace(go.Scatter(x=[selected],y=[selected_state['energy']],mode='markers',name='Seçtiğiniz bitler',marker=dict(symbol='diamond-open',size=20,color='#152f41',line=dict(width=2))))
 fig.update_xaxes(type='category',title='Qiskit etiketi: x[n−1]…x[0]');fig.update_yaxes(title='Yerel QUBO enerjisi (metre katsayılı)');return style(fig,380)
