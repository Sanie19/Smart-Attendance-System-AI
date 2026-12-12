import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
rng=np.random.default_rng(42)
held=rng.integers(5,25,2000); rate=rng.uniform(.3,1,2000)
attended=rng.binomial(held,rate); remaining=rng.integers(1,15,2000)
future=rng.binomial(remaining,rate)
X=np.column_stack([attended,held,remaining]); y=(attended+future)/(held+remaining)<.7
Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=.25,random_state=42,stratify=y)
model=make_pipeline(StandardScaler(),LogisticRegression()).fit(Xtr,ytr)
def predict_risk(attended,held,remaining):
    if not held or remaining<=0: return None
    return round(float(model.predict_proba([[attended,held,remaining]])[0,1])*100,1)
if __name__=='__main__':
    print('Synthetic risk model: 1500 training, 500 testing')
    print(classification_report(yte,model.predict(Xte),zero_division=0))
