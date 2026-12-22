"""Run with: streamlit run dashboard.py. This app uses aggregate cells only."""
from pathlib import Path
import json
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

ROOT=Path(__file__).parent
OUT=ROOT/'outputs'
st.set_page_config(page_title='Zippto Night Owl',layout='wide')
st.title('Zippto Night Owl | 8-week post-launch readout')
st.caption('Aggregated delivered-order metrics; timestamps normalized to IST. Night = 00:00–03:59 IST.')
if not (OUT/'dashboard_summary.csv').exists():
    st.error('Run `python analyze.py` first to build the aggregate dashboard data.')
    st.stop()
d=pd.read_csv(OUT/'dashboard_summary.csv')
res=json.loads((OUT/'results.json').read_text())
groups=st.sidebar.multiselect('Experiment group',sorted(d.experiment_group.dropna().unique()),default=sorted(d.experiment_group.dropna().unique()))
cities=st.sidebar.multiselect('City',sorted(d.city_clean.unique()),default=sorted(d.city_clean.unique()))
bands=st.sidebar.multiselect('Hour band',['Night','Day'],default=['Night','Day'])
weeks=sorted(d.week.unique()); selected_weeks=st.sidebar.multiselect('Week (Sunday ending)',weeks,default=weeks)
f=d[d.city_clean.isin(cities)&d.band.isin(bands)&d.week.isin(selected_weeks)&d.experiment_group.isin(groups)]
orders=int(f.orders.sum()); gmv=float(f.gmv.sum()); aov=gmv/orders if orders else 0; margin=float(f.contribution.sum()/orders) if orders else 0
repeat=100*f.repeat_customers.sum()/f.customers.sum() if f.customers.sum() else 0
ontime=100*f.ontime_orders.sum()/orders if orders else 0
c=st.columns(5)
for col,label,val in zip(c,['Orders','GMV','AOV','Margin / order','Repeat rate'],[f'{orders:,}',f'₹{gmv:,.0f}',f'₹{aov:,.0f}',f'₹{margin:,.1f}',f'{repeat:.1f}%']): col.metric(label,val)
st.metric('On-time delivery',f'{ontime:.1f}%')
st.caption('Repeat rate counts repeat customers within each selected city × week × hour-band × experiment cell; the same customer may appear in more than one selected cell.')
left,right=st.columns(2)
with left:
    st.subheader('Contribution margin by city and hour band')
    tab=f.groupby(['city_clean','band']).apply(lambda g:g.contribution.sum()/g.orders.sum(),include_groups=False).unstack()
    fig,ax=plt.subplots(figsize=(8,4)); tab.plot(kind='bar',ax=ax); ax.axhline(0,color='black',linewidth=.8); ax.set_ylabel('₹ / order'); ax.set_xlabel(''); st.pyplot(fig); plt.close(fig)
with right:
    st.subheader('Orders by week')
    wk=f.groupby(['week','band']).orders.sum().reset_index()
    fig,ax=plt.subplots(figsize=(8,4))
    for b,g in wk.groupby('band'): ax.plot(g.week,g.orders,marker='o',label=b)
    ax.set_ylabel('Delivered orders'); ax.tick_params(axis='x',rotation=55); ax.legend(); st.pyplot(fig); plt.close(fig)
st.subheader('Experiment readout (full assigned-user population)')
e=res['experiment']
rows=[]
for group in groups:
    key='free_delivery' if group=='free_delivery' else 'control'
    rows.append({'Group':group,'Assigned users':e['group_sizes'][key],'Conversion':e['converted'][key+'_mean'],'Orders / assigned user':e['orders'][key+'_mean'],'Night orders / assigned user':e['night_orders'][key+'_mean'],'AOV among ordering users':e['aov'][key+'_mean'],'Contribution / assigned user':e['margin_per_assigned'][key+'_mean']})
st.dataframe(pd.DataFrame(rows).style.format({'Conversion':'{:.1%}','Orders / assigned user':'{:.3f}','Night orders / assigned user':'{:.3f}','AOV among ordering users':'₹{:.2f}','Contribution / assigned user':'₹{:.2f}'}),use_container_width=True,hide_index=True)
st.subheader('Aggregate drill-down')
drill=f.groupby(['week','city_clean','band','experiment_group'],as_index=False).agg(orders=('orders','sum'),GMV=('gmv','sum'),contribution=('contribution','sum'),on_time_orders=('ontime_orders','sum'),customers=('customers','sum'),repeat_customers=('repeat_customers','sum'))
drill['AOV']=drill.GMV/drill.orders
drill['margin_per_order']=drill.contribution/drill.orders
st.dataframe(drill.sort_values(['week','city_clean','band','experiment_group'],ascending=[False,True,True,True]),use_container_width=True,hide_index=True)
st.download_button('Download filtered aggregate CSV',drill.to_csv(index=False),'zippto_aggregate_summary.csv','text/csv')
