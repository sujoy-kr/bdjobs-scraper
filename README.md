# BDJobs IT Job Scraper

This is a **Node.js scraping project** designed to extract IT/Telecommunication job listings from [BDJobs](https://www.bdjobs.com/) and analyze them based on technology stacks and salary distribution.

> **Note:** This is purely a personal pet project. I built it because I wanted answers for myself, not to prove anything. I took help from LLMs while building this. If you find it useful or have ideas to improve it, contributions are welcome.

---

## Features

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

## How It Works (Step by Step)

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
    MIN_DELAY_MS: 1000, // Minimum random delay before visiting a job page
    MAX_DELAY_MS: 4000, // Maximum random delay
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

## Installation

1. Clone the repository:

```bash
git clone https://github.com/yourusername/bdjobs-scraper.git
cd bdjobs-scraper
```

2. Install dependencies:

```bash
npm install
```

---

## Usage

1. Open `index.js` (or your main script file) and configure `CONFIG` according to your needs:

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
