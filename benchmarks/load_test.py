import argparse, concurrent.futures, csv, json, statistics, time
from datetime import datetime, timezone
from pathlib import Path
import requests

def percentile(values, p):
    xs=sorted(values)
    if not xs: return None
    pos=(len(xs)-1)*p; lo=int(pos); hi=min(lo+1,len(xs)-1)
    return xs[lo]*(1-(pos-lo))+xs[hi]*(pos-lo)

def submit(base, i):
    body={"customer_id":f"cust-{i%1000}","store_id":f"store-{i%25}",
          "total_amount":50+(i%500),"order_status":"PLACED"}
    t=time.perf_counter()
    r=requests.post(base+"/orders",json=body,timeout=30); r.raise_for_status()
    return (time.perf_counter()-t)*1000

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base-url",default="http://localhost:8000")
    p.add_argument("--events",type=int,default=100)
    p.add_argument("--concurrency",type=int,default=5)
    p.add_argument("--out",default="benchmarks/benchmark_results.csv")
    a=p.parse_args()
    requests.get(a.base_url+"/health",timeout=10).raise_for_status()
    start=time.perf_counter(); good=[]; errors=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.concurrency) as ex:
        futures=[ex.submit(submit,a.base_url,i) for i in range(a.events)]
        for f in concurrent.futures.as_completed(futures):
            try: good.append(f.result())
            except Exception as e: errors.append(str(e))
    elapsed=time.perf_counter()-start
    row={"timestamp_utc":datetime.now(timezone.utc).isoformat(),"requested":a.events,
      "success":len(good),"failures":len(errors),"concurrency":a.concurrency,
      "wall_seconds":round(elapsed,4),
      "successful_requests_per_second":round(len(good)/elapsed,3) if elapsed else 0,
      "http_latency_avg_ms":round(statistics.mean(good),3) if good else None,
      "http_latency_p50_ms":round(percentile(good,.5),3) if good else None,
      "http_latency_p95_ms":round(percentile(good,.95),3) if good else None,
      "http_latency_max_ms":round(max(good),3) if good else None,
      "measurement":"Client-observed POST /orders latency including API, DB, Kafka acknowledgement and network; not Spark latency."}
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True); exists=out.exists()
    with out.open("a",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=row.keys())
        if not exists: w.writeheader()
        w.writerow(row)
    print(json.dumps(row,indent=2))
    if errors: print("Sample errors:",errors[:3])
if __name__=="__main__": main()
