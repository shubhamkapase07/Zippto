"""Reproducible Zippto Night Owl analysis. Run: python analyze.py"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).parent
DATA = ROOT / '1797833337810-zippto_night_owl_v1.1'
OUT = ROOT / 'outputs'
OUT.mkdir(exist_ok=True)
ALIASES = {'mumbai':'Mumbai','bombay':'Mumbai','bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
LAUNCH = pd.Timestamp('2026-09-28')

def clean_city(s): return s.astype(str).str.strip().str.lower().map(ALIASES)
def pval(a,b):
    a=np.asarray(a,dtype=float); b=np.asarray(b,dtype=float)
    return float(stats.ttest_ind(a,b,equal_var=False,nan_policy='omit').pvalue)
def boot_diff(a,b,seed=17,n=3000):
    rng=np.random.default_rng(seed); a=np.asarray(a,dtype=float); b=np.asarray(b,dtype=float)
    draws=np.empty(n)
    for i in range(n): draws[i]=rng.choice(a,len(a),replace=True).mean()-rng.choice(b,len(b),replace=True).mean()
    return np.quantile(draws,[.025,.975]).tolist()

raw=pd.read_csv(DATA/'orders.csv')
customers=pd.read_csv(DATA/'customers.csv'); stores=pd.read_csv(DATA/'stores.csv'); assign=pd.read_csv(DATA/'experiment_assignment.csv')
cost=json.loads((DATA/'cost_sheet.json').read_text()); rider_cost=pd.read_csv(DATA/'cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order.to_dict()
raw_rows=len(raw); utc_mask=raw.created_at.astype(str).str.endswith('Z'); utc_count=int(utc_mask.sum())
dups=int(raw.duplicated('order_id',keep='first').sum()); d=raw.drop_duplicates('order_id',keep='first').copy()
d['city_clean']=clean_city(d.city)
d['created_utc']=pd.to_datetime(d.created_at,utc=True,errors='coerce')
# Naive app timestamps are IST; Z-stamped legacy POS timestamps are UTC.
d['created_ist']=d.created_utc.dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)
naive=~d.created_at.astype(str).str.endswith('Z')
d.loc[naive,'created_ist']=pd.to_datetime(d.loc[naive,'created_at'],errors='coerce')
valid_status=d.status.eq('DELIVERED'); valid_test=~d.is_test.fillna(False)
base=d[valid_status & valid_test & d.city_clean.notna() & d.created_ist.notna()].copy()
order_counts={'raw_rows':raw_rows,'duplicate_rows_removed':dups,'after_dedup':len(d),'test_rows_removed':int(d.is_test.fillna(False).sum()),'non_delivered_rows_removed':int((~valid_status).sum()),'unmapped_city_rows_removed':int(d.city_clean.isna().sum()),'clean_delivered_orders':len(base),'utc_raw_rows':utc_count}
base['hour']=base.created_ist.dt.hour; base['band']=np.where(base.hour.lt(4),'Night','Day'); base['week']=base.created_ist.dt.to_period('W-SUN').astype(str)
base['since_launch']=base.created_ist.ge(LAUNCH)
base['net_goods']=base.gmv-base.discount
base['rider_cost']=base.hour.map(rider_cost)
base['packaging_cost']=cost['packaging_cost_per_order']
st=stores.copy(); st['city_clean']=clean_city(st.city)
store_meta=st.set_index('store_id').to_dict('index')
base['night_enabled']=base.store_id.map(lambda x: bool(store_meta.get(x,{}).get('night_enabled',False)))
base['city_clean']=base.city_clean
base['refund_gmv']=0.0
# Refund records are separate negative GMV rows and use original order id + '-R'. Deduplicated base is the numerator denominator population.
ref=d[d.status.eq('REFUNDED') & ~d.is_test.fillna(False)].copy(); ref['original_order_id']=ref.order_id.str.removesuffix('-R')
refunds=ref.groupby('original_order_id').gmv.sum()
base['refund_gmv']=base.order_id.map(refunds).fillna(0).abs()
base['net_gmv']=base.gmv-base.refund_gmv
base['net_revenue']=(base.gmv-base.discount-base.refund_gmv)*cost['gross_margin_on_goods']+base.delivery_fee

since=base[base.since_launch].copy()
# Store-night costs include zero-order store nights: all calendar nights from launch through last observed launch-period day, each night-enabled store.
last=since.created_ist.max().normalize(); night_dates=pd.date_range(LAUNCH,last,freq='D')
night_store_cost=cost['night_store_cost_per_store_per_night_inr']
sn=st[st.night_enabled & st.city_clean.notna()].groupby('city_clean').store_id.nunique().to_dict()
night_orders=since[since.band.eq('Night')]
night_cost_city={c:float(sn.get(c,0)*len(night_dates)*night_store_cost) for c in since.city_clean.unique()}
night_count_city=night_orders.groupby('city_clean').size().to_dict()
since['store_cost']=np.where(since.band.eq('Night'), since.city_clean.map(lambda c:night_cost_city.get(c,0)/max(night_count_city.get(c,0),1)),0)
since['contribution']=since.net_revenue-since.rider_cost-since.packaging_cost-since.store_cost
night_orders=since[since.band.eq('Night')]

q1=len(base)
q2=since.groupby('city_clean').agg(gmv=('gmv','sum'),refund=('refund_gmv','sum')).assign(net_gmv=lambda x:x.gmv-x.refund).sort_values('net_gmv',ascending=False)
q3=since.band.eq('Night').mean()*100
q4=since.groupby('band').gmv.mean()
q5=since.assign(ontime=since.delivered_minutes.le(since.promised_minutes)).groupby('band').ontime.mean()*100
q6=since.groupby('band').contribution.mean()
q7=night_orders.groupby('city_clean').contribution.mean().sort_values().index[0]
nc=night_orders.groupby('customer_id').size(); q8=float(nc.ge(2).mean()*100)
q9=since.groupby('band').agg(refund=('refund_gmv','sum'),gmv=('gmv','sum')); q9['rate']=q9.refund/q9.gmv*100
q12base=since.merge(assign[['customer_id','experiment_group']],on='customer_id',how='inner')
per=q12base[q12base.band.eq('Night')].groupby('customer_id').size().rename('night_orders')
allusers=assign[['customer_id','experiment_group']].merge(per,left_on='customer_id',right_index=True,how='left').fillna({'night_orders':0})
exp=allusers.groupby('experiment_group').night_orders.agg(['mean','std','count'])
groups=allusers.experiment_group.unique().tolist(); free=allusers[allusers.experiment_group.eq('free_delivery')].night_orders.to_numpy(); ctrl=allusers[allusers.experiment_group.eq('control')].night_orders.to_numpy()
lift=(free.mean()/ctrl.mean()-1)*100 if ctrl.mean() else np.nan

# User-level experiment metrics among assigned users since launch; bootstrap percentile intervals for free minus control.
user_orders=since.merge(assign[['customer_id','experiment_group']],on='customer_id',how='inner')
assigned=assign[['customer_id','experiment_group']].copy()
byuser=user_orders.groupby('customer_id').agg(orders=('order_id','size'),gmv=('gmv','sum'),discount=('discount','sum'),contribution=('contribution','sum'),night_orders=('band',lambda x:(x=='Night').sum()))
u=assigned.merge(byuser,left_on='customer_id',right_index=True,how='left').fillna(0)
u['converted']=(u.orders>0).astype(int); u['aov']=np.divide(u.gmv,u.orders,out=np.full(len(u),np.nan),where=u.orders.to_numpy()!=0); u['margin_per_assigned']=u.contribution
exp_metrics={}
for metric in ['converted','orders','aov','margin_per_assigned','night_orders']:
    subset=u if metric!='aov' else u[u.orders.gt(0)]
    x=subset[subset.experiment_group.eq('free_delivery')][metric].to_numpy(); y=subset[subset.experiment_group.eq('control')][metric].to_numpy()
    exp_metrics[metric]={'free_mean':float(x.mean()),'control_mean':float(y.mean()),'diff':float(x.mean()-y.mean()),'p_value':pval(x,y),'diff_ci95':boot_diff(x,y)}
exp_metrics['night_orders_per_user_lift_pct']=float(lift)
exp_metrics['group_sizes']=u.experiment_group.value_counts().to_dict()
# Randomization diagnostics use pre-launch delivered history, grouped at the assigned-user level.
pre=base[base.created_ist.lt(LAUNCH)].merge(assign[['customer_id','experiment_group']],on='customer_id',how='inner')
preuser=pre.groupby('customer_id').agg(pre_orders=('order_id','size'),pre_gmv=('gmv','sum'))
preu=assign[['customer_id','experiment_group']].merge(preuser,left_on='customer_id',right_index=True,how='left').fillna(0)
exp_metrics['randomization_preperiod']={}
for metric in ['pre_orders','pre_gmv']:
    x=preu[preu.experiment_group.eq('free_delivery')][metric].to_numpy(); y=preu[preu.experiment_group.eq('control')][metric].to_numpy()
    exp_metrics['randomization_preperiod'][metric]={'free_mean':float(x.mean()),'control_mean':float(y.mean()),'p_value':pval(x,y),'diff_ci95':boot_diff(x,y)}
ac=assign.merge(customers[['customer_id','city']],on='customer_id',how='left')
exp_metrics['randomization_preperiod']['city_counts']=pd.crosstab(ac.experiment_group,ac.city).to_dict()
weekly=user_orders.assign(week=user_orders.created_ist.dt.to_period('W-SUN').astype(str)).groupby(['week','experiment_group']).agg(orders=('order_id','size'),users=('customer_id','nunique'),night_orders=('band',lambda x:(x=='Night').sum()),gmv=('gmv','sum'),contribution=('contribution','sum')).reset_index()
weekly.to_csv(OUT/'experiment_weekly.csv',index=False)

quality={**order_counts,'raw_city_spellings':raw.city.nunique(),'city_alias_rows_fixed':int((raw.city.str.lower().map(ALIASES).fillna('')!=raw.city).sum()),'refund_rows':len(ref),'refunds_with_no_matching_order':int((~ref.original_order_id.isin(base.order_id)).sum()),'raw_timestamp_utc_by_source':raw.assign(is_utc=utc_mask).groupby('source_system').is_utc.sum().to_dict(),'test_rows_removed_from_delivered':int((d.is_test.fillna(False)&d.status.eq('DELIVERED')).sum())}
results={'quality':quality,'q1_clean_delivered':q1,'q2_net_gmv_by_city':q2.reset_index().to_dict('records'),'q3_night_share_pct':float(q3),'q4_aov':q4.to_dict(),'q5_ontime_pct':q5.to_dict(),'q6_cm_per_order':q6.to_dict(),'q7_worst_night_city':str(q7),'q8_night_repeat_pct':q8,'q9_refund_rate_pct':q9.rate.to_dict(),'q10_duplicate_rows_removed':dups,'q11_utc_raw_rows':utc_count,'q12_night_orders_per_assigned_user':exp[['mean','count']].to_dict(orient='index'),'experiment':exp_metrics,'night_window_dates':{'first':str(LAUNCH.date()),'last':str(last.date()),'nights':len(night_dates)},'store_nights':{c:int(v*len(night_dates)) for c,v in sn.items()}}
(OUT/'results.json').write_text(json.dumps(results,indent=2,default=float))
base.to_csv(OUT/'cleaned_orders.csv',index=False)
since.to_csv(OUT/'since_launch_orders.csv',index=False)
u.to_csv(OUT/'experiment_users.csv',index=False)
q2.reset_index().to_csv(OUT/'net_gmv_by_city.csv',index=False)
exp_order=since.merge(assign[['customer_id','experiment_group']],on='customer_id',how='left')
dashboard=exp_order.groupby(['city_clean','band','week','experiment_group']).agg(
    orders=('order_id','size'),gmv=('gmv','sum'),contribution=('contribution','sum'),refund_gmv=('refund_gmv','sum'),
    ontime_orders=('delivered_minutes',lambda x:int((x<=exp_order.loc[x.index,'promised_minutes']).sum())),
    customers=('customer_id','nunique')).reset_index()
repeat=exp_order.groupby(['city_clean','band','week','experiment_group','customer_id']).size().ge(2).groupby(level=[0,1,2,3]).sum().rename('repeat_customers').reset_index()
dashboard=dashboard.merge(repeat,on=['city_clean','band','week','experiment_group'],how='left')
dashboard.to_csv(OUT/'dashboard_summary.csv',index=False)
print(json.dumps(results,indent=2,default=float))
