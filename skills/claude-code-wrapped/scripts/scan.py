#!/usr/bin/env python3
"""Aggregate a year of local Claude Code usage into one JSON file.

Usage: python3 -I scan.py --year 2026 --out wrapped-stats.json [--tz Europe/Stockholm]
Read-only. Sources: ~/.claude/stats-cache.json, ~/.claude/history.jsonl, ~/.claude/projects/**/*.jsonl
Transcript stats only count days AFTER the stats cache's lastComputedDate, so nothing is double counted.
"""
import argparse, glob, json, os, re, sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from multiprocessing import Pool

HOME = os.path.expanduser('~/.claude')
STOP = set("""this that with have from your what will would could should there their about which when then than them they were been just like also into some only more very much here over make want need dont does done can't cant don't it's i'm the and for are not you but all any can had has her him his how its let may our out see she too use was who why yes get got one two now new""".split()) | set("""och att det som för med inte har jag ett den till eller men var kan vill när från bara ska vara sin sig mig dig oss dem hur vad vem där här nu så om på av en i är de vi ni du hon han""".split())

def local_tz(name):
    if name:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    try:
        from zoneinfo import ZoneInfo
        p = os.path.realpath('/etc/localtime')
        if 'zoneinfo/' in p:
            return ZoneInfo(p.split('zoneinfo/')[1])
    except Exception:
        pass
    return datetime.now().astimezone().tzinfo or timezone.utc

def project_of(cwd):
    if not cwd: return None
    cwd = cwd.split('/.claude/worktrees/')[0]
    return os.path.basename(cwd.rstrip('/')) or None

def parse_args():
    a = argparse.ArgumentParser()
    a.add_argument('--year', type=int, default=date.today().year)
    a.add_argument('--out', default='wrapped-stats.json')
    a.add_argument('--tz', default=None)
    return a.parse_args()

ARGS = parse_args() if __name__ == '__main__' else None

def scan(job):
    path, year, tzname, after = job
    tz = local_tz(tzname)
    r = dict(tools=Counter(), models=Counter(), tok=Counter(), exts=Counter(), bash=Counter(), skills=Counter(),
             agents=Counter(), words=Counter(), hours=Counter(), wd=Counter(), projects=Counter(), mcp=Counter(),
             daymsgs=Counter(), daytools=Counter(), days=set(), sess={}, prompts=0, asst=0, commits=0, pushes=0, prs=0, chars=0)
    seen = set()
    try: f = open(path, errors='ignore')
    except Exception: return r
    with f:
        for line in f:
            if '"timestamp":"' not in line: continue
            try: d = json.loads(line)
            except Exception: continue
            t = d.get('type')
            if t not in ('user', 'assistant'): continue
            ts = d.get('timestamp') or ''
            try: dt = datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone(tz)
            except Exception: continue
            if dt.year != year: continue
            day = dt.strftime('%Y-%m-%d')
            if after and day <= after: continue
            sid = d.get('sessionId') or path
            s = r['sess'].setdefault(sid, [day, day])
            s[0] = min(s[0], day); s[1] = max(s[1], day)
            m = d.get('message') or {}
            if t == 'user':
                if d.get('isSidechain') or (d.get('origin') or {}).get('kind') != 'human': continue
                c = m.get('content')
                if isinstance(c, str): txt = c
                elif isinstance(c, list): txt = ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
                else: txt = ''
                txt = re.sub(r'<system-reminder>.*?</system-reminder>', '', txt, flags=re.S).strip()
                if not txt or txt.startswith('<'): continue
                r['prompts'] += 1; r['chars'] += len(txt); r['daymsgs'][day] += 1; r['days'].add(day)
                r['hours'][dt.hour] += 1; r['wd'][dt.weekday()] += 1
                p = project_of(d.get('cwd'))
                if p: r['projects'][p] += 1
                for w in re.findall(r"[A-Za-zÅÄÖåäö]{4,}", txt.lower()):
                    if w not in STOP: r['words'][w] += 1
            else:
                mid = m.get('id'); key = (mid, d.get('requestId'))
                if mid:
                    if key in seen: continue
                    seen.add(key)
                r['asst'] += 1; r['daymsgs'][day] += 1; r['days'].add(day)
                mod = m.get('model'); u = m.get('usage') or {}
                if mod and mod != '<synthetic>':
                    r['models'][mod] += 1
                    r['tok']['out'] += u.get('output_tokens', 0); r['tok']['in'] += u.get('input_tokens', 0)
                    r['tok']['cache_read'] += u.get('cache_read_input_tokens', 0)
                    r['tok']['cache_create'] += u.get('cache_creation_input_tokens', 0)
                c = m.get('content')
                if isinstance(c, list):
                    for x in c:
                        if not (isinstance(x, dict) and x.get('type') == 'tool_use'): continue
                        nm = x.get('name', '?'); inp = x.get('input') or {}
                        r['tools'][nm] += 1; r['daytools'][day] += 1
                        if nm.startswith('mcp__'): r['mcp'][nm.split('__')[1]] += 1
                        if nm == 'Skill': r['skills'][str(inp.get('skill'))] += 1
                        if nm in ('Agent', 'Task'): r['agents'][str(inp.get('subagent_type') or 'general-purpose')] += 1
                        if nm in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit'):
                            e = os.path.splitext(str(inp.get('file_path') or inp.get('notebook_path') or ''))[1].lower()
                            if e: r['exts'][e] += 1
                        if nm == 'Bash':
                            cmd = str(inp.get('command', '')).strip()
                            if 'git commit' in cmd: r['commits'] += 1
                            if 'git push' in cmd: r['pushes'] += 1
                            if 'gh pr create' in cmd: r['prs'] += 1
                            if cmd: r['bash'][cmd.split()[0]] += 1
    return r

def fam(m):
    return re.sub(r'-\d{8}$', '', m.replace('claude-', ''))

def streak(days):
    ds = sorted(date.fromisoformat(d) for d in days)
    if not ds: return dict(days=0)
    best = cur = 1; st = bs = be = ds[0]
    for a, b in zip(ds, ds[1:]):
        if (b - a).days == 1: cur += 1
        else: cur = 1; st = b
        if cur > best: best, bs, be = cur, st, b
    return dict(days=best, start=str(bs), end=str(be))

def main():
    A = ARGS; year = A.year; tz = local_tz(A.tz)
    out = dict(year=year, timezone=str(tz), notes=[])
    # ---- stats cache
    cache = None; cache_end = None
    try: cache = json.load(open(f'{HOME}/stats-cache.json'))
    except Exception: out['notes'].append('stats-cache.json missing or unreadable')
    cdaily = {}
    if cache:
        cdaily = {x['date']: x for x in cache.get('dailyActivity', []) if x['date'].startswith(str(year))}
        cache_end = cache.get('lastComputedDate')
        if cache_end and not cache_end.startswith(str(year)):
            cache_end = None if cache_end < f'{year}-01-01' else f'{year}-12-31'
    # ---- transcripts (only days after cache end)
    files = [f for f in glob.glob(f'{HOME}/projects/**/*.jsonl', recursive=True)
             if os.path.getmtime(f) >= datetime(year, 1, 1).timestamp()]
    tot = dict(tools=Counter(), models=Counter(), tok=Counter(), exts=Counter(), bash=Counter(), skills=Counter(),
               agents=Counter(), words=Counter(), hours=Counter(), wd=Counter(), projects=Counter(), mcp=Counter(), daymsgs=Counter(), daytools=Counter())
    days = set(); sess = {}; sc = Counter()
    with Pool(min(8, os.cpu_count() or 2)) as p:
        for r in p.imap_unordered(scan, [(f, year, A.tz, cache_end) for f in files], chunksize=4):
            for k in tot: tot[k].update(r[k])
            days |= r['days']
            for k in ('prompts', 'asst', 'commits', 'pushes', 'prs', 'chars'): sc[k] += r[k]
            for sid, v in r['sess'].items():
                o = sess.setdefault(sid, list(v)); o[0] = min(o[0], v[0]); o[1] = max(o[1], v[1])
    tdays = sorted(days)
    out['coverage'] = dict(
        cache=dict(first=min(cdaily) if cdaily else None, last=cache_end if cdaily else None),
        transcripts=dict(first=tdays[0] if tdays else None, last=tdays[-1] if tdays else None, files=len(files)))
    if cdaily and tdays:
        g0 = date.fromisoformat(cache_end) + timedelta(days=1); g1 = date.fromisoformat(tdays[0]) - timedelta(days=1)
        if g1 >= g0:
            out['coverage']['gap'] = dict(first=str(g0), last=str(g1), days=(g1 - g0).days + 1)
            out['notes'].append(f'No data between {g0} and {g1}; totals are minimums.')
    # ---- history (prompts typed, all dates in year)
    hh = Counter(); hw = Counter(); hp = Counter(); hd = Counter(); hn = 0
    try:
        for l in open(f'{HOME}/history.jsonl', errors='ignore'):
            try: d = json.loads(l)
            except Exception: continue
            dt = datetime.fromtimestamp(d['timestamp'] / 1000, tz)
            if dt.year != year: continue
            hn += 1; hh[dt.hour] += 1; hw[dt.weekday()] += 1; hd[dt.strftime('%Y-%m-%d')] += 1
            p = project_of(d.get('project'))
            if p: hp[p] += 1
    except Exception: out['notes'].append('history.jsonl missing')
    out['history'] = dict(prompts=hn, first=min(hd) if hd else None, last=max(hd) if hd else None)
    use_hist = hn >= sc['prompts']
    pick = (lambda h, t: h if use_hist else t)
    out['hours'] = {str(h): pick(hh, tot['hours'])[h] for h in range(24)}
    out['weekdays_mon0'] = {str(i): pick(hw, tot['wd'])[i] for i in range(7)}
    out['projects_top'] = [dict(name=k, prompts=v) for k, v in pick(hp, tot['projects']).most_common(10)]
    out['hours_source'] = 'history.jsonl' if use_hist else 'transcripts'
    # ---- totals
    tsess = len(sess)
    csess = sum(x['sessionCount'] for x in cdaily.values())
    ctools = sum(x['toolCallCount'] for x in cdaily.values())
    cmsgs = sum(x['messageCount'] for x in cdaily.values())
    all_days = set(cdaily) | days
    monthly = Counter()
    for d, x in cdaily.items(): monthly[d[:7]] += x['sessionCount']
    for v in sess.values(): monthly[v[0][:7]] += 1
    # tokens
    c_out = c_all = 0; fam_out = Counter()
    if cache:
        for m, v in (cache.get('modelUsage') or {}).items():
            c_out += v.get('outputTokens', 0)
            c_all += sum(v.get(k, 0) for k in ('outputTokens', 'inputTokens', 'cacheReadInputTokens', 'cacheCreationInputTokens'))
            fam_out[fam(m)] += v.get('outputTokens', 0)
        out['notes'].append('Per-model token totals in stats-cache are cumulative for the whole cache period, not strictly this year.')
    t = tot['tok']
    out['totals'] = dict(
        sessions=csess + tsess, active_days=len(all_days), tool_calls=ctools + sum(tot['tools'].values()),
        messages_approx=cmsgs + sc['prompts'] + sc['asst'],
        output_tokens=c_out + t['out'],
        all_tokens_processed=c_all + sum(t.values()),
        cache_read_share=round((t['cache_read'] + (c_all and sum(v.get('cacheReadInputTokens', 0) for v in cache['modelUsage'].values()))) / max(1, c_all + sum(t.values())), 3) if cache else None,
        prompt_chars_transcripts=sc['chars'])
    out['sessions_by_month'] = dict(sorted(monthly.items()))
    out['streak'] = streak(all_days)
    # busiest day: compare cache messageCount and transcript user+assistant counts
    # rank by tool calls: the one unit that is comparable between cache and transcripts
    tsd = Counter(v[0] for v in sess.values())
    cands = [dict(date=d, tool_calls=x['toolCallCount'], sessions=x['sessionCount'], messages=x['messageCount'], source='cache') for d, x in cdaily.items()]
    cands += [dict(date=d, tool_calls=n, sessions=tsd[d], messages=tot['daymsgs'][d], source='transcripts') for d, n in tot['daytools'].items()]
    out['busiest_day'] = max(cands, key=lambda c: c['tool_calls']) if cands else None
    out['top_days_by_tool_calls'] = sorted(cands, key=lambda c: -c['tool_calls'])[:5]
    # models
    top = lambda c, n=10: [[k, v] for k, v in c.most_common(n)]
    out['models'] = dict(distinct_in_cache=len(fam_out), top_by_output_tokens_cache=top(fam_out, 8),
                         transcript_messages_by_model=top(Counter({fam(k): v for k, v in tot['models'].items()}), 8))
    out['tools'] = top(tot['tools'], 15); out['mcp_servers'] = top(tot['mcp'], 8)
    out['bash_commands'] = top(tot['bash'], 10); out['edited_extensions'] = top(tot['exts'], 10)
    out['skills'] = top(tot['skills'], 10); out['subagent_types'] = top(tot['agents'], 10)
    out['shipped'] = dict(commits=sc['commits'], pushes=sc['pushes'], prs=sc['prs'], period='transcripts only (see coverage.transcripts)')
    out['top_words'] = top(tot['words'], 80)
    out['daily_active_dates'] = sorted(all_days)
    if cdaily:
        ct = Counter()
        for d, x in cdaily.items(): ct[d[:7]] += x['toolCallCount']
        out['tool_calls_by_month_cache'] = dict(sorted(ct.items()))
    json.dump(out, open(A.out, 'w'), indent=1, ensure_ascii=False)
    print(json.dumps({k: out[k] for k in ('coverage', 'totals', 'streak', 'busiest_day', 'notes')}, indent=1, ensure_ascii=False))

if __name__ == '__main__':
    main()
