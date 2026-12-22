#!/usr/bin/env python3
"""
bdjobs_stacks.py - sort live Bdjobs tech jobs by role and language/stack.

Needs Python 3.9+ and nothing else (no pip install).

    python bdjobs_stacks.py --limit 30    quick trial
    python bdjobs_stacks.py               normal run
    python bdjobs_stacks.py --all         open every job on the site (slow)
    python bdjobs_stacks.py --offline     re-sort saved jobs after editing keywords
    python bdjobs_stacks.py --selftest    check the keyword rules

Writes to ./bdjobs_output/ : jobs.csv, summary.csv, report.html
Downloaded jobs are cached, so a stopped run continues where it left off.

It uses the same unofficial endpoints as the Bdjobs website. They can change
without notice. Check Bdjobs' terms first, keep it for personal use, and leave
the delay in place.
"""
import argparse
import csv
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

SEARCH_URL = "https://api.bdjobs.com/Jobs/api/JobSearch/GetJobSearch"
DETAIL_URL = "https://gateway.bdjobs.com/jobapply/api/JobSubsystem/Job-Details"
JOB_PAGE = "https://bdjobs.com/h/details/{}"
IT_CATEGORY = "8"  # IT/Telecommunication
HEADERS = {
    "User-Agent": "bdjobs-stacks/1.0 (personal job-market research)",
    "Accept": "application/json",
    "Origin": "https://bdjobs.com",
    "Referer": "https://bdjobs.com/",
}

# ---------------------------------------------------------------------------
# KEYWORDS - edit these, then run with --offline to re-sort without downloading
# Patterns ignore upper/lower case. [\s.\-]* means "optional space, dot or dash".
# ---------------------------------------------------------------------------
STACKS = {
    ".NET / C#": [
        r"\b(?:asp|ado|vb)[\s.\-]*net\b", r"\basp[\s.\-]*net[\s.\-]*(?:core|mvc)\w*",
        r"(?<![\w.])\.\s?net\b", r"\bdot[\s\-]*net\b", r"\bnet[\s\-]*core\b",
        r"\.net[\s\-]*core\w*", r"\bc[\s\-]?#", r"\bc[\s\-]?sharp\b", r"\bblazor\b",
        r"\bentity\s*framework\b", r"\blinq\b", r"\bwinforms?\b", r"\bwpf\b", r"\bmaui\b",
    ],
    "Java / Spring": [
        r"\bjava\b(?![\s\-]*script)", r"\bspring[\s\-]*(?:boot|mvc|framework|cloud|security|data)\b",
        r"\bj2ee\b", r"\bjava\s*ee\b", r"\bjakarta\s*ee\b", r"\bhibernate\b", r"\bservlets?\b",
    ],
    "PHP / Laravel": [
        r"\bphp\d?\b", r"\blaravel\b", r"\bcode\s*igniter\b", r"\bsymfony\b", r"\byii\d?\b",
    ],
    "WordPress / Shopify": [
        r"\bword\s*press\b", r"\bwoo\s*commerce\b", r"\belementor\b", r"\bshopify\b", r"\bmagento\b",
    ],
    "Node.js": [
        r"\bnode[\s.\-]*js\b", r"\bnode\s+and\s+typescript\b", r"\bexpress[\s.\-]*js\b",
        r"\bexpress\s*\(", r"\bnest[\s.\-]*js\b", r"\bm[eo][ra]n[\s\-]*(?:stack|developer)\b",
    ],
    "React / Next.js": [
        r"\breact[\s.\-]*js\b", r"\breact\b(?=\s*(?:[,;/|&)+]|and\b|developer|front|hook|redux|with|or\b|$))",
        r"\bnext[\s.\-]*js\b", r"\bredux\b", r"\bmern\b",
    ],
    "Angular": [r"\bangular(?:[\s.\-]*js|\d*)\b"],
    "Vue / Nuxt": [r"\bvue(?:[\s.\-]*js|\d*)\b", r"\bnuxt(?:[\s.\-]*js)?\b"],
    "JavaScript / TypeScript (general)": [
        r"\bjava[\s\-]*script\b", r"\btype[\s\-]*script\b", r"\bjquery\b", r"\becmascript\b", r"\bes6\b",
    ],
    "Python": [
        r"\bpython\d?\b", r"\bdjango\b", r"\bfast[\s\-]*api\b", r"\bflask\b", r"\bpandas\b",
    ],
    "AI / ML": [
        r"\bmachine\s*learning\b", r"\bdeep\s*learning\b", r"\bml\s*ops\b", r"\bllms?\b",
        r"\blarge\s*language\s*models?\b", r"\blang\s*(?:chain|graph)\b", r"\bgenerative\s*ai\b",
        r"\bgen\s*ai\b", r"\bagentic\b", r"\bcomputer\s*vision\b", r"\bnlp\b", r"\bpytorch\b",
        r"\btensor\s*flow\b", r"\bai\s*(?:/\s*ml)?\s*(?:engineer|developer)\b", r"\bvector\s*(?:db|databases?)\b",
    ],
    "Flutter / Dart": [r"\bflutter\b", r"\bdart\b"],
    "React Native": [r"\breact[\s\-]*native\b"],
    "Android (Kotlin/Java)": [r"\bandroid\b", r"\bkotlin\b", r"\bjetpack\s*compose\b"],
    "iOS (Swift)": [r"\bios\s*(?:app|dev|sdk)\w*", r"\bswift\s*ui\b", r"\bswift\b(?=\s*(?:[,;/)]|$))", r"\bobjective[\s\-]*c\b"],
    "Go": [r"\bgo[\s\-]*lang\b", r"(?<=[&/,;] )go(?=\s*[,;/)]|$)"],
    "Ruby on Rails": [r"\bruby\b", r"\bruby\s*on\s*rails\b"],
    "Oracle / PL-SQL / APEX": [
        r"\bpl[\s/\-]*sql\b", r"\boracle\s*(?:apex|forms?|developer|database|db|ebs|\d+[cg])\b", r"\bapex\s*developer\b",
    ],
    "Odoo": [r"\bodoo\b"],
    "DevOps / Cloud": [
        r"\bdev[\s\-]*(?:sec)?[\s\-]*ops\b", r"\bkubernetes\b", r"\bk8s\b", r"\bdockers?\b", r"\bterraform\b",
        r"\bjenkins\b", r"\bci\s*[/\-]?\s*cd\b", r"\baws\b", r"\bazure\b",
    ],
}

# These support another stack more often than they define a job, so they only
# become the main stack when nothing more specific was found.
SECONDARY = {"DevOps / Cloud", "JavaScript / TypeScript (general)"}
FRONTEND = {"React / Next.js", "Angular", "Vue / Nuxt"}
MOBILE = {"Flutter / Dart", "React Native", "Android (Kotlin/Java)", "iOS (Swift)"}
GENERAL_JS = "JavaScript / TypeScript (general)"

# First match wins. Checked against the job title only.
ROLES = [
    ("Not a developer job", r"\b(sales|marketing|marketer|marketeer|business\s+development|content|seo|recruit\w*|"
                            r"trainer|instructor|teacher|lecturer|professor|accounts?|accountant|"
                            r"graphics?|video|customer|telemarketing|digital\s+growth|surveillance)\b"),
    ("QA / Testing", r"\b(s?qa|quality\s+assurance|test(?:er|ing)?|sdet)\b"),
    ("DevOps / Cloud", r"dev\s*-?\s*(?:sec)?ops|\bsre\b|site\s+reliability|\bcloud\s+(?:engineer|architect)|platform\s+engineer"),
    ("Cyber security", r"cyber|information\s+security|it\s+security|security\s+(?:engineer|analyst)|sec\s*ops|penetration"),
    ("AI / ML", r"\b(?:ai|ml)\b(?!\s*-?\s*assisted).*\b(?:engineer|developer|scientist|architect|researcher)\b|"
                r"\b(?:engineer|developer)\b.*\b(?:ai|ml)\b|machine\s+learning|ml\s*ops|data\s+scien"),
    ("Data", r"\bdata\s+(?:analy\w*|engineer|architect|warehouse)|business\s+intelligence|\bbi\s+developer|"
             r"database\s+admin\w*|\bdba\b"),
    ("Full-stack", r"full\s*-?\s*stack|\bme[ra]n\b"),
    ("Mobile", r"\bmobile\b.*\b(?:app\w*|dev\w*|engineer|programmer)\b|\bandroid\b|\bios\b|flutter|react\s+native|\bapp\s+developer"),
    ("Frontend", r"front\s*-?\s*end|\breact|\bangular|\bvue|\bui\s+developer"),
    ("Backend", r"back\s*-?\s*end|\bapi\s+developer"),
    ("Web developer", r"\bweb(?:site)?\b.*\b(?:dev\w*|programmer|engineer|master)\b|word\s*press|shopify"),
    ("ERP", r"\berp\b|\bodoo\b|\bsap\b"),
    ("Software developer", r"software\s+(?:dev\w*|engineer\w*|programmer|architect)|\bprogrammer\b|\bdeveloper\b|tech(?:nical)?\s+lead|"
                           r"\.net\b|\bjava\b|\bphp\b|\blaravel\b|\bpython\b|\bnode"),
    ("IT support / Network", r"\bit\b|network|system\s+(?:engineer|admin\w*)|support|\bnoc\b|hardware|information\s+technology|\bmis\b"),
]
DEV_ROLES = {"AI / ML", "Mobile", "Full-stack", "Frontend", "Backend", "Web developer", "Software developer",
             "DevOps / Cloud", "QA / Testing", "Data", "ERP"}
# "Developer" titles that have nothing to do with software.
FALSE_DEV = re.compile(r"\b(?:real\s+estate|land|property|pattern|sample|fabric|garments?\s+product|"
                       r"product\s+development|curriculum)\b", re.I)

# Used to find tech jobs posted outside the IT category.
SEARCH_TERMS = ["software engineer", "software developer", "programmer", "web developer", "full stack", "frontend",
                "backend", "asp.net", ".net core", "c#", "dotnet", "java", "spring boot", "php", "laravel", "wordpress",
                "shopify", "node.js", "nodejs", "nestjs", "react", "next.js", "angular", "vue", "javascript",
                "typescript", "python", "django", "machine learning", "LLM", "flutter", "android",
                "react native", "ios developer", "golang", "oracle apex", "odoo", "devops", "sqa", "data engineer",
                "data analyst", "cyber security"]

COMPILED = {s: [re.compile(p, re.I) for p in ps] for s, ps in STACKS.items()}
COMPILED_ROLES = [(n, re.compile(p, re.I)) for n, p in ROLES]


# --------------------------- text cleaning and sorting ---------------------
def clean(value):
    """HTML to plain text, with emails and web addresses removed."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    text = re.sub(r"\S+@\S+", " ", text)
    text = re.sub(r"(?:https?://|www\.)\S+", " ", text, flags=re.I)
    # Drop bare domains such as abc.net or abc.com.bd, but keep technology names.
    def domain(m):
        name = m.group(1).lower()
        return m.group(0) if name in {"asp", "vb", "ado", "ml", "c#"} else " "
    text = re.sub(r"\b([a-z0-9][a-z0-9\-]*)\.(?:net|com|org|info|io|bd)(?:\.bd)?\b(?!\s*core)", domain, text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def plain(value):
    """HTML to plain text for display, keeping names such as "Abc.net Ltd"."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))).strip()


def find_stacks(text):
    # "React Native" should not also count as React web.
    web = re.sub(r"\breact[\s\-]*native\b", " ", text, flags=re.I)
    return {s for s, ps in COMPILED.items()
            if any(p.search(web if s == "React / Next.js" else text) for p in ps)}


def find_role(title):
    if FALSE_DEV.search(title):
        return "Not a developer job"
    for name, pattern in COMPILED_ROLES:
        if pattern.search(title):
            return name
    return "Other"


def classify(title, skills="", requirements="", description=""):
    """Return role, main stack, all stacks and how strong the evidence is."""
    title, skills = clean(title), clean(skills)
    requirements, description = clean(requirements), clean(description)
    in_title, in_skills = find_stacks(title), find_stacks(skills)
    in_req, in_desc = find_stacks(requirements), find_stacks(description)
    score = Counter()
    for found, points in ((in_title, 10), (in_skills, 4), (in_req, 2), (in_desc, 1)):
        for stack in found:
            score[stack] += points

    role = find_role(title)
    # A vague title ("Officer, IT") counts as software only if the skills list says so.
    if role in {"Other", "IT support / Network"} and len(in_skills - {"DevOps / Cloud"}) >= 2:
        role = "Software developer"

    if role == "Frontend" and in_title - FRONTEND - SECONDARY:
        role = "Full-stack"  # e.g. "Programmer (.NET & Angular)"

    main = ""
    if score:
        def rank(stack):
            points = score[stack]
            if stack in SECONDARY:
                points -= 5
            if stack in FRONTEND:
                points += 10 if role == "Frontend" else -4.5
            if stack in MOBILE:
                points += 10 if role == "Mobile" else 0
            return points, -list(STACKS).index(stack)
        main = max(score, key=rank)
        web_js = {"Node.js", "React / Next.js"}
        if main in web_js | {GENERAL_JS}:
            if web_js <= set(score) and role != "Frontend":
                main = "Full-stack JS (Node + React)"
            elif main == GENERAL_JS and web_js & set(score):
                main = (web_js & set(score)).pop()
        if main == "DevOps / Cloud" and role != "DevOps / Cloud":
            main = ""  # a cloud keyword alone doesn't tell us the language
    evidence = ("title" if in_title else "skills list" if in_skills else
                "requirements" if in_req else "description only" if in_desc else "none")
    return {"role": role, "main_stack": main or "Not stated",
            "all_stacks": sorted(score, key=lambda s: -score[s]), "evidence": evidence,
            "is_developer_job": role in DEV_ROLES}


def experience(text):
    """Return (minimum years or None, group)."""
    text = clean(text)
    if re.search(r"\bat\s+most\b|\bfresh", text, re.I):
        return 0, "0-2 years"
    m = re.search(r"(\d+)\s*(?:to|-|–|~|years?|\+)", text, re.I)
    if not m:
        return None, "Not stated"
    low = int(m.group(1))
    return low, "0-2 years" if low <= 2 else "3-4 years" if low <= 4 else "5+ years"


# --------------------------- downloading -----------------------------------
class Blocked(Exception):
    pass


class Client:
    def __init__(self, delay):
        self.delay, self.last = max(delay, 0.5), 0.0

    def get(self, url, **params):
        full = url + "?" + urllib.parse.urlencode(params)
        for attempt in range(4):
            time.sleep(max(0, self.delay - (time.time() - self.last)))
            self.last = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(full, headers=HEADERS), timeout=30) as r:
                    return json.loads(r.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise Blocked(f"Bdjobs refused the request (HTTP {e.code}).")
                if e.code == 404:
                    return None
                problem = f"HTTP {e.code}"
            except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
                problem = str(e)
            wait = 5 * 2 ** attempt
            print(f"\n  {problem}; retrying in {wait}s")
            time.sleep(wait)
        return None


def list_jobs(client, jobs, label, max_jobs=0, **filters):
    """Read every results page for one search and add new jobs to `jobs`."""
    page, pages, added = 1, 1, 0
    while page <= pages:
        data = client.get(SEARCH_URL, pg=page, rpp=50, isPro=0, **filters)
        if not data or not isinstance(data.get("data"), list):
            print(f"\n  WARNING: '{label}' page {page} could not be read; results may be incomplete.")
            return False
        pages = int((data.get("common") or {}).get("totalpages") or 1)
        for item in data["data"] + (data.get("premiumData") or []):
            job_id = str(item.get("Jobid") or "")
            if job_id and job_id not in jobs:
                jobs[job_id] = item
                added += 1
        print(f"\r  {label}: page {page}/{pages}, {added} new   ", end="", flush=True)
        if max_jobs and len(jobs) >= max_jobs:
            break
        page += 1
    print()
    return True


def download(args, cache_file):
    client, jobs, complete = Client(args.delay), {}, True
    print("Step 1: listing jobs")
    if args.all:
        complete &= list_jobs(client, jobs, "every job", args.limit)
    else:
        complete &= list_jobs(client, jobs, "IT category", args.limit, category=IT_CATEGORY)
        for term in SEARCH_TERMS:
            if args.limit and len(jobs) >= args.limit:
                break
            complete &= list_jobs(client, jobs, term, args.limit, keyword=term)
    if not jobs:
        sys.exit("No jobs were returned. The Bdjobs endpoint may have changed.")
    ids = list(jobs)[:args.limit or None]

    cache = load_cache(cache_file)
    todo = [i for i in ids if i not in cache]
    print(f"Step 2: opening {len(todo)} jobs ({len(ids) - len(todo)} already saved), "
          f"about {len(todo) * client.delay / 60:.0f} minutes or more")
    failed = 0
    with cache_file.open("a", encoding="utf-8") as f:
        for n, job_id in enumerate(todo, 1):
            data = client.get(DETAIL_URL, jobId=job_id)
            detail = ((data or {}).get("data") or [None])[0]
            if not detail or str(detail.get("JobFound")) == "False":
                failed += 1
                detail = None
            record = {"id": job_id, "list": jobs[job_id], "detail": detail}
            cache[job_id] = record
            if detail:  # jobs that failed are tried again next time
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()
            print(f"\r  {n}/{len(todo)}", end="", flush=True)
    print()
    if failed:
        print(f"  {failed} jobs could not be opened; those were sorted by title only.")
    if not complete:
        print("  NOTE: some result pages failed, so counts are lower than the real total.")
    return [cache[i] for i in ids]


def load_cache(path):
    cache = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
                cache[record["id"]] = record
            except (ValueError, KeyError):
                continue  # a half-written line from a stopped run
    return cache


# --------------------------- output ----------------------------------------
def to_row(record):
    item, d = record["list"], record["detail"] or {}
    title = plain(d.get("JobTitle") or item.get("jobTitle"))
    result = classify(title, d.get("SkillsRequired"),
                      f"{d.get('EducationRequirements') or ''} {d.get('AdditionJobRequirements') or ''} {d.get('experience') or ''}",
                      f"{d.get('JobDescription') or ''} {item.get('jobContext') or ''}")
    exp_text = clean(item.get("experience") or d.get("experience"))
    low, group = experience(exp_text)
    return {
        "role": result["role"], "main_stack": result["main_stack"], "all_stacks": "; ".join(result["all_stacks"]),
        "evidence": result["evidence"], "developer_job": "yes" if result["is_developer_job"] else "no",
        "title": title, "company": plain(item.get("companyName") or d.get("CompnayName")),
        "experience_group": group, "min_years": "" if low is None else low, "experience": exp_text[:80],
        "salary": plain(d.get("JobSalaryRangeText") or item.get("Salary")),
        "location": plain(item.get("location") or d.get("JobLocation")),
        "published": str(item.get("publishDate") or ""), "deadline": str(item.get("deadlineDB") or item.get("deadline") or ""),
        "skills": plain(d.get("SkillsRequired")), "details_read": "yes" if d else "no",
        "url": JOB_PAGE.format(record["id"]),
    }


def summarise(rows):
    """Developer jobs only. A job with several stacks is in 'mentions' for each, but 'main' once."""
    dev = [r for r in rows if r["developer_job"] == "yes"]
    names = set()
    for r in dev:
        names.add(r["main_stack"])
        names.update(s for s in r["all_stacks"].split("; ") if s)
    out = []
    for name in names:
        main = [r for r in dev if r["main_stack"] == name]
        groups = Counter(r["experience_group"] for r in main)
        out.append({"stack": name, "main_stack_jobs": len(main), "0-2 years": groups["0-2 years"],
                    "3-4 years": groups["3-4 years"], "5+ years": groups["5+ years"], "not stated": groups["Not stated"],
                    "mentions": sum(name in r["all_stacks"].split("; ") for r in dev) or len(main)})
    return sorted(out, key=lambda x: (-x["main_stack_jobs"], -x["mentions"]))


def safe_cell(value):
    """Stop spreadsheet programs from running text that starts like a formula."""
    text = str(value)
    return "'" + text if re.match(r"[=+@]|-(?!-?$)", text) else value


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k: safe_cell(v) for k, v in r.items()} for r in rows)


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Bdjobs by stack</title><style>
body{font:16px/1.5 system-ui,sans-serif;margin:24px auto;max-width:1200px;padding:0 16px;color:#1c2430;background:#fff}
table{border-collapse:collapse;width:100%;margin:12px 0 32px}th,td{text-align:left;padding:8px;border-bottom:1px solid #d9dee5;vertical-align:top}
th{background:#f2f5f8}.scroll{overflow-x:auto}select,input{font:inherit;padding:8px;margin:0 8px 8px 0;border:1px solid #8894a3;border-radius:6px}
a{color:#0b5cad}small{color:#526070}</style>
<h1>Bdjobs developer jobs by stack</h1><p>__INFO__</p>
<div class="scroll"><table id="s"></table></div><h2>Jobs</h2>
<select id="stack" aria-label="Stack"></select><select id="role" aria-label="Role"></select><select id="exp" aria-label="Experience"></select>
<input id="q" placeholder="Search title or company" aria-label="Search"><label><input type="checkbox" id="all">Include non-developer jobs</label>
<p id="n"></p><div class="scroll"><table id="j"></table></div>
<script id="data" type="application/json">__DATA__</script><script>
const D=JSON.parse(document.getElementById('data').textContent),$=i=>document.getElementById(i);
function row(cells,tag){const tr=document.createElement('tr');cells.forEach(c=>{const td=document.createElement(tag||'td');
c instanceof Node?td.append(c):td.textContent=c;tr.append(td)});return tr}
if(D.summary.length){$('s').append(row(['Stack','Jobs (main stack)','0-2 years','3-4 years','5+ years','Not stated','Jobs mentioning it'],'th'));
D.summary.forEach(s=>$('s').append(row(Object.values(s))))}
function fill(id,label,vals){$(id).append(new Option(label,''));[...new Set(vals)].filter(Boolean).sort().forEach(v=>$(id).append(new Option(v,v)))}
fill('stack','Any stack',D.jobs.flatMap(j=>[j.main_stack,...j.all_stacks.split('; ')]));fill('role','Any role',D.jobs.map(j=>j.role));fill('exp','Any experience',D.jobs.map(j=>j.experience_group));
function draw(){const s=$('stack').value,r=$('role').value,e=$('exp').value,q=$('q').value.toLowerCase();
const L=D.jobs.filter(j=>($('all').checked||j.developer_job=='yes')&&(!s||j.main_stack==s||j.all_stacks.split('; ').includes(s))&&(!r||j.role==r)&&(!e||j.experience_group==e)&&(j.title+j.company).toLowerCase().includes(q));
$('n').textContent=L.length+' jobs';$('j').replaceChildren(row(['Job','Role','Main stack','Found in','Experience','Salary'],'th'),...L.map(j=>{
const d=document.createElement('div'),a=document.createElement('a'),m=document.createElement('small');a.href=j.url;a.target='_blank';a.rel='noopener';a.textContent=j.title;
m.textContent=j.company+' · '+j.location;d.append(a,document.createElement('br'),m);return row([d,j.role,j.main_stack,j.evidence,j.experience,j.salary])}))}
['stack','role','exp','q','all'].forEach(i=>$(i).addEventListener('input',draw));draw();
</script></html>"""


def write_outputs(rows, out):
    summary = summarise(rows)
    write_csv(out / "jobs.csv", rows)
    if summary:
        write_csv(out / "summary.csv", summary)
    dev = sum(r["developer_job"] == "yes" for r in rows)
    info = f"{date.today()} · {len(rows)} jobs read, {dev} are developer or related tech jobs."
    data = json.dumps({"summary": summary, "jobs": rows}, ensure_ascii=False).replace("<", "\\u003c")
    (out / "report.html").write_text(PAGE.replace("__INFO__", html.escape(info)).replace("__DATA__", data), encoding="utf-8")
    print(f"\n{info}\n\n{'Main stack':36}{'Jobs':>6}{'0-2 yrs':>9}{'Mentions':>10}")
    for s in summary:
        print(f"{s['stack']:36}{s['main_stack_jobs']:>6}{s['0-2 years']:>9}{s['mentions']:>10}")
    print(f"\nOpen {(out / 'report.html').resolve()}")


# --------------------------- keyword checks --------------------------------
def selftest():
    has = [(".NET / C#", x) for x in ["aspnet", "ASP.NET", "asp net core", ".net", ".NET 8", ".netcore", "netcore", "net core",
                                      "dotnet", "dot net", "C#", "c sharp", "ASP.NET MVC", "aspnetcore", "VB.NET"]]
    has += [("Node.js", x) for x in ["nodejs", "node.js", "node js", "Node-JS", "NestJS", "nest.js", "express.js", "MERN stack"]]
    has += [("Java / Spring", x) for x in ["Java", "Core Java, SQL", "springboot", "Spring Boot", "SPRING boot", "J2EE"]]
    has += [("PHP / Laravel", x) for x in ["PHP", "php8", "Laravel", "code igniter"]]
    has += [("Python", x) for x in ["python3", "Django", "fast api", "FastAPI"]]
    has += [("React / Next.js", x) for x in ["reactjs", "React.js", "React, Node", "nextjs", "next js", "React"]]
    has += [("JavaScript / TypeScript (general)", x) for x in ["javascript", "Java Script", "TypeScript"]]
    has += [("React Native", "react-native"), ("Vue / Nuxt", "vuejs"), ("AI / ML", "AI Engineer"), ("Go", "Golang")]
    hasnt = [(".NET / C#", x) for x in ["Visit www.abc.net", "hr@abc.net", "abc.net", "Galaxy Net", "Infinity net BD", "net salary",
                                        "fishing net", "internet", "https://xyz.net/jobs"]]
    hasnt += [("Java / Spring", x) for x in ["JavaScript", "java script", "Spring 2027 collection", "spring summer"]]
    hasnt += [("React / Next.js", x) for x in ["React Native", "react quickly to problems", "chemical reactions"]]
    hasnt += [("Go", "go to market"), ("Node.js", "node of the network"), ("Python", "monty")]
    bad = [f"missed {s}: {t!r}" for s, t in has if s not in find_stacks(clean(t))]
    bad += [f"wrongly found {s}: {t!r}" for s, t in hasnt if s in find_stacks(clean(t))]
    for title, want in [("Civil Sergeant", False), ("Solar Engineer", False), ("Sales Executive - Software", False),
                        ("Fashion Designer", False), ("Junior Programmer", True), ("Software Engineer (.NET)", True),
                        ("Full Stack Developer", True), ("Real Estate Developer", False)]:
        if classify(title, "", "", "Apply at www.abc.net")["is_developer_job"] != want:
            bad.append(f"wrong developer flag: {title!r}")
    for title, skills, want in [
            ("Android Developer (Java & Kotlin)", "Java; Kotlin", "Android (Kotlin/Java)"),
            ("Senior Programmer (.NET & Angular)", "Angular; ASP.NET Core", ".NET / C#"),
            ("Full Stack Developer (PHP, Laravel, ReactJS)", "ReactJS; Git", "PHP / Laravel"),
            ("Full Stack Developer", "Node JS; React.js; TypeScript", "Full-stack JS (Node + React)"),
            ("Full-Stack TypeScript Developer", "Node.js; TypeScript", "Node.js"),
            ("Frontend Developer", ".NET Core; Angular", "Angular"),
            ("Civil Sergeant", "", "Not stated")]:
        got = classify(title, skills, "", "Apply at www.abc.net")["main_stack"]
        if got != want:
            bad.append(f"wrong main stack for {title!r}: {got}")
    print("\n".join(bad) if bad else f"All {len(has) + len(hasnt) + 15} keyword checks passed.")
    return not bad


def main():
    p = argparse.ArgumentParser(description="Sort live Bdjobs tech jobs by role and stack.")
    p.add_argument("--all", action="store_true", help="open every job on Bdjobs, not only likely tech jobs")
    p.add_argument("--limit", type=int, default=0, help="stop after this many jobs (for a trial)")
    p.add_argument("--delay", type=float, default=1.0, help="seconds between requests (minimum 0.5)")
    p.add_argument("--offline", action="store_true", help="re-sort jobs already saved, without downloading")
    p.add_argument("--selftest", action="store_true", help="check the keyword rules and exit")
    p.add_argument("--out", default="bdjobs_output", help="output folder")
    args = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.selftest:
        sys.exit(0 if selftest() else 1)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cache_file = out / "cache.jsonl"
    try:
        records = list(load_cache(cache_file).values()) if args.offline else download(args, cache_file)
    except Blocked as e:
        sys.exit(f"\n{e} Stopping. Don't try to get around it; wait or ask Bdjobs for access.")
    except KeyboardInterrupt:
        sys.exit("\nStopped. Run the same command again to continue, or use --offline to sort what was saved.")
    if not records:
        sys.exit("Nothing saved yet. Run without --offline first.")
    write_outputs([to_row(r) for r in records], out)


if __name__ == "__main__":
    main()
