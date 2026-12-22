# BDJobs IT Job Scraper

Scrapers that collect job listings from [BDJobs](https://www.bdjobs.com/) and show which technology stacks employers in Bangladesh are asking for.

There are two versions in this repo:

| | Python (newer) | Node.js (original) |
| --- | --- | --- |
| File | `bdjobs_stacks.py` | `script.js` |
| How it reads BDJobs | JSON endpoints used by the BDJobs website | Opens pages in a browser with Puppeteer |
| Dependencies | None, only Python 3.9+ | Node.js 18+ and npm packages |
| Sorts jobs by | Role, stack and experience | Stack and salary |
| Output | CSV files and an HTML report | JSON file and a text report |

> **Note:** This is purely a personal pet project. I built it because I wanted answers for myself, not to prove anything. I took help from LLMs while building this. If you find it useful or have ideas to improve it, contributions are welcome.

---

## Latest Results

From the Python scraper on **22 December 2026**: 2,775 jobs read, of which 125 are developer or related tech jobs (including QA, data, DevOps and ERP).

| Main stack | Jobs | 0-2 years | 3-4 years | 5+ years | Jobs mentioning it |
| --- | ---: | ---: | ---: | ---: | ---: |
| Not stated | 41 | 9 | 11 | 17 | 41 |
| .NET / C# | 16 | 8 | 5 | 3 | 19 |
| PHP / Laravel | 13 | 3 | 4 | 2 | 22 |
| Python | 9 | 3 | 1 | 4 | 40 |
| AI / ML | 9 | 1 | 5 | 2 | 18 |
| DevOps / Cloud | 7 | 2 | 3 | 2 | 45 |
| Full-stack JS (Node + React) | 6 | 2 | 4 | 0 | 6 |
| Java / Spring | 5 | 1 | 4 | 0 | 10 |
| React / Next.js | 4 | 0 | 4 | 0 | 32 |
| WordPress / Shopify | 4 | 3 | 0 | 1 | 7 |
| Oracle / PL-SQL / APEX | 4 | 0 | 2 | 2 | 5 |
| Android (Kotlin/Java) | 3 | 0 | 2 | 1 | 8 |

Each job has one main stack but can mention several. "Not stated" means the ad didn't name a clear language or framework. Jobs without a stated experience level are counted in "Jobs" only, and stacks with fewer than two jobs are left out here.

The full output is in [`bdjobs_output/`](bdjobs_output):

-   [`summary.csv`](bdjobs_output/summary.csv): job counts per stack and experience level
-   [`jobs.csv`](bdjobs_output/jobs.csv): every job with its role, stacks, experience, salary, location and link
-   [`report.html`](bdjobs_output/report.html): a searchable report with filters (download it and open it in a browser)

---

## Python Scraper

### Usage

There is nothing to install besides Python 3.9 or newer.

```bash
git clone https://github.com/sujoy-kr/bdjobs-scraper.git
cd bdjobs-scraper
python bdjobs_stacks.py --limit 30
```

| Command | What it does |
| --- | --- |
| `python bdjobs_stacks.py --limit 30` | Quick trial with 30 jobs |
| `python bdjobs_stacks.py` | IT category plus keyword searches for tech jobs posted elsewhere |
| `python bdjobs_stacks.py --all` | Opens every job on the site (slow) |
| `python bdjobs_stacks.py --offline` | Re-sorts saved jobs without downloading |
| `python bdjobs_stacks.py --selftest` | Checks the keyword rules |

`--delay` sets the seconds between requests (default 1, minimum 0.5) and `--out` changes the output folder. A new run overwrites the CSV files and report in that folder.

### How It Works

1. Lists jobs from the BDJobs search endpoint, then opens each job's details.
2. Saves each job to `bdjobs_output/cache.jsonl`, so a stopped run continues where it left off. This file is not in the repo because it is large and contains recruiters' contact details.
3. Works out the role from the job title.
4. Scores each stack by where it is found: title (10), skills list (4), requirements (2), description (1). The best match, after some adjustments for the role, becomes the main stack.
5. Writes the CSV files and the HTML report.

To change the rules, edit `STACKS` and `ROLES` at the top of the script, then run it with `--selftest` and `--offline`.

### Limitations

-   Sorting is based on keywords, so some jobs will be placed wrongly.
-   The endpoints are unofficial and can change without notice.
-   If BDJobs refuses a request, the script stops. Please don't try to get around that.

---

## Node.js Scraper (Original)

The first version, which also breaks down salaries per stack.

### Features

-   Scrapes IT jobs from BDJobs and collects:

    -   Company name
    -   Job title
    -   Job URL
    -   Salary information (if available)
    -   Mentioned technology stacks (Node.js, Java, PHP, .NET, Python)

-   Classifies jobs by **primary stack** and tracks if other stacks are mentioned
-   Calculates **salary distributions** per stack using predefined salary buckets
-   Saves:

    -   Raw data in `bdjobs_data.json`
    -   A human-readable report in `bdjobs_report.txt`

-   Uses **puppeteer-extra** with **StealthPlugin** to reduce bot detection
-   Uses **puppeteer-cluster** for concurrency and faster scraping

---

### How It Works (Step by Step)

1. **Configuration:**
   All key parameters are stored in `CONFIG`:

```js
const CONFIG = {
    BASE_URL: 'https://jobs.bdjobs.com/jobsearch.asp?fcatId=8&pg=',
    MAX_LISTING_PAGES: 7, // Number of pages to scan for job listings
    CONCURRENCY: 2, // How many job pages to scrape at the same time
    TIMEOUT: 15000, // Timeout in milliseconds for page loading
    CHECKPOINT_INTERVAL: 100, // Save progress after every N jobs
    OUTPUT_JSON: 'bdjobs_data.json', // JSON output file
    OUTPUT_TXT: 'bdjobs_report.txt', // Text report output
    MIN_DELAY_MS: 2000, // Minimum random delay before visiting a job page
    MAX_DELAY_MS: 5000, // Maximum random delay
}
```

> **Important:** BDJobs currently does not enforce strict rate limiting _yet_, but you should always be careful not to make too many requests in a short time. Without proper rate limiting, the site might block your scraper.

2. **Tech Stack Definitions:**
   The `TECH_STACKS` object contains keywords for JavaScript, Java, PHP, .NET, and Python. These keywords are used to classify jobs based on the technologies mentioned in the job description.

3. **Scraping Job Listing Pages:**

    - The script navigates through the configured number of listing pages (`MAX_LISTING_PAGES`)
    - Extracts all job URLs that contain `jobdetails?id=`

4. **Job Page Analysis (per URL):**

    - Each job page is fetched using a puppeteer-cluster task
    - **Stealth measures** are applied to avoid detection
    - HTML content is cleaned (removing scripts, styles, tags) to extract meaningful keywords
    - Keywords are matched against `TECH_STACKS` to determine the primary and other mentioned stacks
    - Salary is extracted from the job description and converted into numeric values
    - Each salary is classified into a **bucket**:

        - 0–10,000: Freshers/Internships
        - 10,000–25,000: Entry-level
        - 25,000–50,000: Mid-level
        - 50,000–70,000: Senior
        - 70,000–100,000: Lead/Manager
        - 100,000+: Executive/Top-level

5. **Statistics Tracking:**

    - `onlyStack`: counts jobs that mention only a single stack
    - `otherMentioned`: counts jobs mentioning multiple stacks
    - `salaryBucketsOnlyStack`: tracks how many salaries fall in each bucket per stack
    - `salaryCountOnlyStack`: total salaries counted per stack

6. **Saving Results:**

    - Checkpoints are saved every `CHECKPOINT_INTERVAL` jobs
    - At the end, results are saved in:

        - JSON: `bdjobs_data.json`
        - Text report: `bdjobs_report.txt` (human-readable summary)

---

### Installation

1. Clone the repository:

```bash
git clone https://github.com/sujoy-kr/bdjobs-scraper.git
cd bdjobs-scraper
```

2. Install dependencies:

```bash
npm install
```

---

### Usage

1. Open `script.js` and configure `CONFIG` according to your needs:

    - `BASE_URL`: the URL of BDJobs search results
    - `MAX_LISTING_PAGES`: how many listing pages to scan
    - `CONCURRENCY`: how many pages to scrape in parallel
    - `TIMEOUT`: page load timeout
    - `CHECKPOINT_INTERVAL`: save frequency
    - `MIN_DELAY_MS` / `MAX_DELAY_MS`: optional random delay for anti-ban

2. Run the scraper:

```bash
node script.js
```

3. After completion:

    - `bdjobs_data.json` will contain detailed job entries
    - `bdjobs_report.txt` will provide a summary of job counts and salary distribution

---

## How to Contribute

If you want to contribute:

-   Add more **technology stack keywords** for better classification
-   Improve **salary parsing** or bucket logic
-   Enhance **stealth measures** or **anti-ban delays**
-   Optimize performance using more advanced puppeteer-cluster settings
-   Any other improvement you can think of!

Feel free to open a **pull request** or **issue** with suggestions.

---

## Disclaimer

This project is for **educational and personal use**. Use responsibly. I am **not responsible** for any misuse of this scraper. This project was created as a personal experiment to better understand job distributions in BDJobs.

> Remember: BDJobs does not currently impose strict rate limits, but excessive requests in a short period may trigger blocking. Always use responsible scraping practices.
