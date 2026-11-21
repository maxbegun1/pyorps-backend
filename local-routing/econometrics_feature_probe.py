from pathlib import Path
import sys,json,warnings
import numpy as np,pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score,log_loss
warnings.filterwarnings('ignore')
ROOT=Path(r'C:\Users\mbbeg\OneDrive\Desktop\Energy\miso-prediction-fix\regional_models')
sys.path.insert(0,str(ROOT/'MISO'/'dynamic_ia'))
from train import prepare

def load(region):
 if region=='MISO':
  d,_=prepare(ROOT/'MISO'/'data'/'MISO_panel_operational_ready.csv'); d=d[d.observed].copy();d['y']=d.target
 else:
  d=pd.read_csv(ROOT/'NYISO'/'data'/'NYISO_panel_model_ready.csv',low_memory=False);d=d[d.model_eligible.astype(str).str.lower().eq('true')].copy();d['quarter_start']=pd.to_datetime(d.quarter_start);d['y']=d.transition_outcome.map({'stay':0,'withdraw':1,'IA/operational':2});d=d[d.y.notna()].copy()
 for col in ('q_date','quarter_start'):d[col]=pd.to_datetime(d[col],errors='coerce')
 for col in ('age_quarters','project_mw','mw_ahead'):d[col]=pd.to_numeric(d[col],errors='coerce')
 for col in ('type_clean','state','service','utility','county'):
  if col not in d:d[col]=None
  d[col]=d[col].fillna('Unknown').astype(str)
 return d.dropna(subset=['q_date','quarter_start','age_quarters']).sort_values(['project_id','quarter_start']).drop_duplicates(['project_id','quarter_start'])

def features(df,extra):
 x=pd.DataFrame(index=df.index);x['age']=pd.to_numeric(df.age_quarters);x['mw']=np.log1p(pd.to_numeric(df.project_mw,errors='coerce').clip(lower=0));x['tech']=df.type_clean.fillna('Unknown').astype(str)
 if extra in ('service','utility','state','county'):x[extra]=df[extra].fillna('Unknown').astype(str)
 if extra=='mw_ahead':x[extra]=np.log1p(pd.to_numeric(df.mw_ahead,errors='coerce').clip(lower=0))
 if extra=='entry_year':x[extra]=df.q_date.dt.year.astype(float)
 return x

def build(train,region,extra):
 num=['age','mw'] + ([extra] if extra in ('mw_ahead','entry_year') else [])
 cat=['tech']+([extra] if extra in ('service','utility','state','county') else [])
 t=[('num',make_pipeline(SimpleImputer(strategy='median'),StandardScaler()),num),('cats',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cat)]
 estimator=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15 if region=='MISO' else 5,min_samples_leaf=100 if region=='MISO' else 150,l2_regularization=10 if region=='MISO' else 20,random_state=42)
 model=make_pipeline(ColumnTransformer(t),estimator);model.fit(features(train,extra),train.y.astype(int));return model

def forecast(model,d,extra):
 x=d.copy();n=len(x);stay=np.ones(n);event=np.zeros((n,2));out={}
 for q in range(1,13):
  v=model.predict_proba(features(x,extra));p=np.zeros((n,3));p[:,model[-1].classes_]=v
  event+=stay[:,None]*p[:,1:3];stay*=p[:,0];
  if q in (4,8,12):out[q]=np.column_stack((stay,event))
  x['age_quarters']+=1
 return out

def metrics(y,p):
 out={'n':len(y),'brier':float(np.mean(np.sum((np.eye(3)[y]-p)**2,axis=1))),'log_loss':float(log_loss(y,p,labels=[0,1,2]))}
 for k,name in [(1,'withdraw'),(2,'ia')]:
  label=(y==k);out[name+'_observed']=float(label.mean());out[name+'_predicted']=float(p[:,k].mean());out[name+'_auc']=float(roc_auc_score(label,p[:,k])) if label.any() and not label.all() else None
 return out

results=[]; effects=[]
for region in ('MISO','NYISO'):
 d=load(region)
 extra=['none','state','service','utility','mw_ahead','entry_year'] if region=='MISO' else ['none','utility','county','mw_ahead','entry_year']
 for origin in (2020,2022,2023):
  start=pd.Timestamp(origin,1,1); tr=d[d.quarter_start<start]; test=d[d.quarter_start==start].drop_duplicates('project_id').copy()
  ev=d[d.y.isin([1,2])].drop_duplicates('project_id').set_index('project_id');last=d.groupby('project_id').quarter_start.max();test['eventq']=test.project_id.map(ev.quarter_start);test['event']=test.project_id.map(ev.y);test['lastq']=test.project_id.map(last)
  for feat in extra:
   print(region,origin,feat,flush=True);model=build(tr,region,feat);forecasted=forecast(model,test,feat)
   if feat in ('state','service','utility'):
    sample=test[test.type_clean=='Solar'].head(1).copy()
    if len(sample):
     vals={'state':['IL','IN'],'service':['NRIS','ERIS'],'utility':['CONED','NYSEG']}[feat]
     if all(v in tr[feat].values for v in vals):
      out=[]
      for value in vals:
       sample[feat]=value;p=forecast(model,sample,feat)[12][0];out.append({'value':value,'ia_3y':float(p[2]),'withdraw_3y':float(p[1])})
      effects.append({'region':region,'origin':origin,'feature':feat,'values':out})
   for q,p in forecasted.items():
    end=start+pd.DateOffset(months=q*3)
    if end>d.quarter_start.max(): continue
    occur=test.eventq.notna()&(test.eventq<end);eligible=occur|(test.lastq>=end-pd.DateOffset(months=3)); y=np.where(occur,test.event.fillna(0),0).astype(int);mask=eligible.to_numpy()
    for group,maskgroup in [('all',np.ones(len(test),bool)),('solar',test.type_clean.str.contains('Solar',case=False).to_numpy()),('wind',test.type_clean.str.contains('Wind',case=False).to_numpy())]:
     m=mask&maskgroup
     if m.sum()<20:continue
     z={'region':region,'origin':origin,'feature':feat,'horizon':q//4,'group':group};z.update(metrics(y[m],p[m]));results.append(z)
output={'warnings':['Exploratory retrospective panels: current project attributes may be later snapshots; MISO selection uses eventual status, and NYISO outcomes combine IA and operation.', 'Complete-case outcomes can bias Brier and calibration, because projects lost to follow-up are excluded. These are not censoring-adjusted.', 'Queue MW ahead is frozen at landmark throughout the horizon and can be later-revised; static utility/location/service/entry cohort are not reliable causal effects.', 'Historical origins already inspected in previous modeling; 2022 and 2023 are not untouched final tests.'], 'results':results,'effects':effects}
Path('econometrics_feature_results.json').write_text(json.dumps(output,indent=2),encoding='utf-8');print('results:',len(results),flush=True)
