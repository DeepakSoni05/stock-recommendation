"""Generate fictional price histories; no historical or live market data."""
import numpy as np
import pandas as pd

def demo_prices(seed=42, sessions=900):
    rng=np.random.default_rng(seed)
    market=rng.normal(.00025,.010,sessions)
    regime=np.where(np.arange(sessions)<300,.00024,np.where(np.arange(sessions)<600,-.00025,.00018))
    data={"DEMO_INDEX":100*np.exp(np.cumsum(market+regime))}
    for i,(name,drift,vol,beta) in enumerate([
        ("ALPHA_FIN",.00045,.008,.9),("BETA_TECH",.00055,.018,1.2),
        ("CEDAR_HEALTH",.00018,.006,.6),("DELTA_ENERGY",.00031,.014,1.1),
        ("EMBER_CONS",.00022,.009,.8),("FJORD_INDUSTRIAL",.00032,.010,1.0),
        ("GROVE_UTIL",.00012,.004,.4),("HARBOR_LOGISTICS",.00038,.012,1.0)]):
        shocks=beta*(market+regime)+drift+rng.normal(0,vol,sessions)
        data[name]=float(40+23*i)*np.exp(np.cumsum(shocks))
    return pd.DataFrame(data,index=pd.bdate_range("2021-01-04",periods=sessions,name="date"))

if __name__=="__main__":
    demo_prices().to_csv("data/demo_prices.csv",float_format="%.8f")
