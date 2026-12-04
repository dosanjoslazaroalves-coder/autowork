"""Read-only process-tree sampling. CPU 100% means one logical core.

RSS sums include shared pages more than once. Memory slopes describe this
observation window and do not establish a memory leak. Known descendants
remain monitored after their parent exits; this script never kills processes.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import time

import psutil


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def identity(process):
    return process.pid, process.create_time()


def optional(call):
    try:
        return call()
    except (psutil.Error, OSError, AttributeError, NotImplementedError):
        return None


def total(rows, field):
    values = [row[field] for row in rows if row.get(field) is not None]
    return sum(values) if values else None


def metric_summary(samples, field):
    values = [sample[field] for sample in samples if sample.get(field) is not None]
    return {
        'start': samples[0].get(field) if samples else None,
        'end': samples[-1].get(field) if samples else None,
        'min': min(values) if values else None,
        'peak': max(values) if values else None,
        'mean': statistics.mean(values) if values else None,
        'valid_samples': len(values),
    }


def memory_slope(samples, field):
    points = [(s['elapsed_seconds'], s[field]) for s in samples if s.get(field) is not None]
    if len(points) < 2:
        return None
    xmean = statistics.mean(x for x, _ in points)
    ymean = statistics.mean(y for _, y in points)
    denominator = sum((x - xmean) ** 2 for x, _ in points)
    return sum((x - xmean) * (y - ymean) for x, y in points) / denominator if denominator else None


def monitor(pid, seconds):
    owner = psutil.Process(pid)
    root_key = identity(owner)
    known = {root_key: {'process': owner, 'name': optional(owner.name), 'first_seen_seconds': 0.0}}
    previous_cpu = {}
    samples = []
    started = time.perf_counter()
    started_utc = utc_now()
    interrupted = False

    def sample():
        # Start from all still-known descendants as well as the owner so an
        # orphaned child and its later descendants do not disappear from scope.
        for key, item in list(known.items()):
            process = item['process']
            try:
                if identity(process) != key:
                    continue
                for child in process.children(recursive=True):
                    try:
                        child_key = identity(child)
                        if child_key not in known:
                            known[child_key] = {
                                'process': child, 'name': optional(child.name),
                                'first_seen_seconds': time.perf_counter() - started,
                            }
                    except psutil.Error:
                        pass
            except psutil.Error:
                pass
        stamp = time.perf_counter()
        rows = []
        errors = []
        for key, item in list(known.items()):
            process = item['process']
            try:
                if identity(process) != key or not process.is_running():
                    continue
                status = process.status()
                if status == psutil.STATUS_ZOMBIE:
                    continue
                memory = optional(process.memory_info)
                cpu_times = optional(process.cpu_times)
                cpu_seconds = cpu_times.user + cpu_times.system if cpu_times is not None else None
                old = previous_cpu.get(key)
                cpu = None
                if old is not None and cpu_seconds is not None and stamp > old[0]:
                    cpu = max(0.0, cpu_seconds - old[1]) / (stamp - old[0]) * 100
                if cpu_seconds is not None:
                    previous_cpu[key] = (stamp, cpu_seconds)
                rows.append({
                    'pid': process.pid, 'create_time': key[1], 'name': item['name'],
                    'ppid': optional(process.ppid), 'status': status,
                    'rss_bytes': memory.rss if memory is not None else None,
                    'private_bytes': getattr(memory, 'private', None),
                    'threads': optional(process.num_threads),
                    'handles': optional(lambda: process.num_handles()),
                    'cpu_one_core_percent': cpu,
                })
            except (psutil.Error, OSError) as exc:
                errors.append({'pid': key[0], 'error_type': type(exc).__name__})
        samples.append({
            'elapsed_seconds': stamp - started, 'utc': utc_now(),
            'process_count': len(rows), 'rss_sum_bytes': total(rows, 'rss_bytes'),
            'private_sum_bytes': total(rows, 'private_bytes'),
            'threads_sum': total(rows, 'threads'), 'handles_sum': total(rows, 'handles'),
            'cpu_one_core_percent': total(rows, 'cpu_one_core_percent'),
            'cpu_processes_measured': sum(r['cpu_one_core_percent'] is not None for r in rows),
            'rss_processes_measured': sum(r['rss_bytes'] is not None for r in rows),
            'private_processes_measured': sum(r['private_bytes'] is not None for r in rows),
            'processes': sorted(rows, key=lambda r: r['pid']), 'errors': errors,
        })

    try:
        sample()  # CPU is deliberately null for every process's first sample.
        next_sample = 2.0
        while samples[-1]['elapsed_seconds'] < seconds:
            deadline = min(next_sample, seconds)
            time.sleep(max(0.0, started + deadline - time.perf_counter()))
            sample()
            next_sample += 2.0
    except KeyboardInterrupt:
        interrupted = True

    final = []
    for key, item in sorted(known.items()):
        process = item['process']
        alive = False
        status = 'exited'
        try:
            if identity(process) != key:
                status = 'pid_reused'
            elif process.is_running():
                status = process.status()
                alive = status != psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:
            pass
        except psutil.Error as exc:
            status = type(exc).__name__
        final.append({
            'pid': key[0], 'create_time': key[1], 'name': item['name'],
            'first_seen_seconds': item['first_seen_seconds'], 'alive': alive, 'status': status,
        })
    fields = ['rss_sum_bytes', 'private_sum_bytes', 'threads_sum', 'handles_sum',
              'process_count', 'cpu_one_core_percent']
    return {
        'root_pid': pid, 'root_create_time': root_key[1], 'started_utc': started_utc,
        'finished_utc': utc_now(), 'requested_seconds': seconds,
        'observed_seconds': samples[-1]['elapsed_seconds'] if samples else 0,
        'interval_seconds': 2.0, 'interrupted': interrupted,
        'logical_cores': psutil.cpu_count(),
        'summary': {field: metric_summary(samples, field) for field in fields},
        'rss_slope_bytes_per_second': memory_slope(samples, 'rss_sum_bytes'),
        'private_slope_bytes_per_second': memory_slope(samples, 'private_sum_bytes'),
        'final_processes': final, 'samples': samples,
        'notes': [
            'CPU is computed from user+system time deltas; 100 percent means one logical core.',
            'The first CPU sample of each process is excluded; newly observed processes have null CPU.',
            'Exited processes may consume CPU between their last sample and exit that cannot be recovered.',
            'RSS sums include shared pages multiple times. Private bytes are optional and OS-dependent.',
            'Missing/denied metrics are null. Coverage counts accompany partial aggregates.',
            'Tracked descendants remain in scope after parent exit; final alive status alone does not prove an orphan.',
            'Memory slopes are linear fits over the complete window, including startup and process churn; they do not prove leaks.',
            'Processes born and exited entirely between samples cannot be observed.',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pid', type=int, required=True)
    parser.add_argument('--seconds', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.pid <= 0 or args.seconds <= 0:
        parser.error('--pid and --seconds must be positive')
    result = monitor(args.pid, args.seconds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in {'samples', 'notes', 'final_processes'}}))


if __name__ == '__main__':
    main()
