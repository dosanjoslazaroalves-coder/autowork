"""Sample the installed desktop process tree; RSS sums include shared pages."""
import os
import json
from pathlib import Path
import sys
import time
import psutil

owner = psutil.Process(int(sys.argv[1]))
phase = sys.argv[2] if len(sys.argv) > 2 else 'idle'
samples = []
prior = {}
for _ in range(11):
    stamp = time.perf_counter()
    processes = [owner, *owner.children(recursive=True)]
    rss = 0
    cpu = 0
    ids = []
    for process in processes:
        try:
            info = process.memory_info()
            times = process.cpu_times()
            consumed = times.user + times.system
            previous = prior.get(process.pid)
            if previous:
                cpu += max(0,consumed-previous[1]) / (stamp-previous[0]) * 100
            prior[process.pid] = (stamp,consumed)
            rss += info.rss
            ids.append({'pid':process.pid,'name':process.name(),'rss_bytes':info.rss})
        except psutil.Error:
            continue
    samples.append({'rss_sum_bytes':rss,'cpu_one_core_percent':cpu,'processes':ids})
    time.sleep(1)
result = {'phase':phase,'sample_seconds':10,'rss_sum_idle_bytes':samples[-1]['rss_sum_bytes'],
          'rss_sum_peak_bytes':max(s['rss_sum_bytes'] for s in samples),
          'cpu_one_core_percent_mean':sum(s['cpu_one_core_percent'] for s in samples[1:])/10,
          'logical_cores':psutil.cpu_count(),'gpu':'not measured',
          'note':'Working-set sums include shared pages; CPU 100% means one logical core.',
          'samples':samples}
directory=Path(os.environ.get('AUTOWORK_BENCHMARK_DIR',Path(__file__).resolve().parents[1]/'docs/mission07'))
directory.mkdir(parents=True,exist_ok=True)
destination=directory/f'benchmark-{phase}.json'
destination.write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='samples'}))
