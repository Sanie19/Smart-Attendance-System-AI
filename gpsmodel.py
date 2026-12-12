import math
import numpy as np
from sklearn.neighbors import LocalOutlierFactor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
rng=np.random.default_rng(42)
training=np.column_stack([np.clip(rng.normal(16,7,300),3,30),np.clip(rng.normal(6,3,300),1,12),np.clip(rng.normal(12,5,300),3,30)])
model=make_pipeline(StandardScaler(),LocalOutlierFactor(n_neighbors=20,novelty=True,contamination=.1)).fit(training)
def distance_m(lat,lon,clat,clon):
    a=math.sin(math.radians(clat-lat)/2)**2+math.cos(math.radians(lat))*math.cos(math.radians(clat))*math.sin(math.radians(clon-lon)/2)**2
    return 6371000*2*math.asin(math.sqrt(min(1,max(0,a))))
def check_gps(distance,minutes,accuracy):
    # Accuracy alone is not evidence of misconduct.
    unusual=model.predict([[distance,minutes,accuracy]])[0]==-1
    return 'Suspicious attendance detected!' if unusual and (distance>30 or minutes>12) else 'Normal attendance'
