"""Audit: how many 60%+ small-cap gap-ups did the old stock list miss? (counts only, no strategy results)"""
import json,os,sys;sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),".."))
import numpy as np, lab, data_fetch as f
old=json.load(open(os.path.join(os.environ["OLD_DATA"],"alp/daily.json")))
for y in map(int,sys.argv[1:]):
    raw,adj=f.load_daily(y,"raw"),f.load_daily(y,"split");tot=hit=0;miss=[]
    for s,R in raw.items():
        S=adj.get(s)
        if not S or len(S)!=len(R) or len(s)==5 and s[-1] in "WRU": continue
        for i in range(1,len(R)):
            if 1<=R[i-1][4]<20 and S[i][1]>=1.6*S[i-1][4] and R[i][1]>=3 and R[i][5]>=5e5:
                tot+=1
                if s in old: hit+=1
                else: miss.append(s)
    print(y,"60%%+ gap-ups opening at $3+ with 500k+ shares: %d, in the old list %d, missed %d (%.0f%%), e.g. %s"%(tot,hit,tot-hit,100*(tot-hit)/tot,sorted(set(miss))[:8]))
