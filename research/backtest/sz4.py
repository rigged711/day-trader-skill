exec(open("robust.py").read().split("rows = []")[0])
for per,lo,hi in (("dev","2024","2026"),("2026","2026","2027")):
  Ld=[t for t in L if lo<=t[0]<hi]; Sd=[t for t in S if lo<=t[0]<hi]
  for fl in (0.2,0.3,0.4):
    for fs in (0.15,0.2,0.25):
      eq,dd,_=run(Ld,Sd,fl,fs); print(per,fl,fs,int(eq),round(100*dd))
