const { Cluster } = require('puppeteer-cluster')
const puppeteer = require('puppeteer-extra')
const StealthPlugin = require('puppeteer-extra-plugin-stealth')
const fs = require('fs')

// Enable stealth mode to reduce bot detection
puppeteer.use(StealthPlugin())

const CONFIG = {
    BASE_URL: 'https://jobs.bdjobs.com/jobsearch.asp?fcatId=8&pg=', // searches through IT/Telecommunication jobs
    // BASE_URL: 'https://jobs.bdjobs.com/jobsearch.asp?pg=', // searches through entire 5000+ jobs
    MAX_LISTING_PAGES: 7, // total page count in the base url (shows in the top right corner of BDJobs)
    CONCURRENCY: 2, // how many scraping works at a time
    TIMEOUT: 15000, // waiting time before going to next job
    CHECKPOINT_INTERVAL: 100, // saves to txt file every 100 jobs
    OUTPUT_JSON: 'bdjobs_data.json',
    OUTPUT_TXT: 'bdjobs_report.txt',

    // Anti-ban delay configuration (milliseconds)
    // Random delay will be applied before each job details page fetch
    MIN_DELAY_MS: 2000, // 2 second
    MAX_DELAY_MS: 5000, // 5 seconds
}

const TECH_STACKS = {
    JavaScript: [
        'node', // sketchy keyword, might include non swe jobs too
        'nodejs',
        'node.js',
        'node js',
        'express', // sketchy keyword, might include non swe jobs too
        'expressjs',
        'express.js',
        'nest', // sketchy keyword, might include non swe jobs too
        'nestjs',
        'nest.js',
        'fastify',
        'typeorm',
        'prisma',
        'mongoose',
        'sequelize',
    ],
    Java: [
        'java', // might often include android jobs
        'spring', // one case included a company name that had 'spring' in it
        'spring boot',
        'springboot',
        'spring mvc',
        'spring framework',
        'jakarta ee',
        'j2ee',
        'hibernate',
        'maven',
        'gradle',
    ],
    PHP: [
        'php',
        'php7',
        'php8',
        'laravel',
        'symfony',
        'codeigniter',
        'cakephp',
        'lumen',
        'magento',
    ],
    '.NET': [
        '.net', // might include company names
        '.net core',
        'dotnet',
        'asp.net',
        'aspnet',
        'c#',
        'csharp',
        'c sharp',
        'c-sharp',
        'entity framework',
        'ef core',
        'linq',
    ],
    Python: ['python', 'python3', 'python2', 'django', 'flask', 'fastapi'], // might include ai/ml jobs due to 'python' keyword
}
// Holds all results, stats, and job entries
let globalData = {
    totalJobsScanned: 0,
    jobs: [],
    stats: {
        onlyStack: {},
        otherMentioned: {},
        salaryBucketsOnlyStack: {}, // salary bucket counts per stack (ONLY STACK)
        salaryCountOnlyStack: {}, // total salaries counted per stack
    },
}

// Initialize stats counters for each stack
for (const k of Object.keys(TECH_STACKS)) {
    globalData.stats.onlyStack[k] = 0
    globalData.stats.otherMentioned[k] = 0
    globalData.stats.salaryBucketsOnlyStack[k] = {}
    globalData.stats.salaryCountOnlyStack[k] = 0
}

// Simple sleep utility
const sleep = (ms) => new Promise((res) => setTimeout(res, ms))

// Generates a random delay between MIN_DELAY_MS and MAX_DELAY_MS
// Used before each job page visit to simulate human browsing
const randomDelay = async () => {
    const delay =
        Math.floor(
            Math.random() * (CONFIG.MAX_DELAY_MS - CONFIG.MIN_DELAY_MS + 1)
        ) + CONFIG.MIN_DELAY_MS
    await sleep(delay)
}

// Removes scripts, styles, tags and keeps only meaningful keywords
function cleanHtmlToText(html) {
    if (!html) return ''
    return html
        .replace(/<script[\s\S]*?<\/script>/gi, ' ')
        .replace(/<style[\s\S]*?<\/style>/gi, ' ')
        .replace(/<[^>]+>/g, ' ')
        .replace(/[^\w#\.+]+/g, ' ') // keep letters, numbers, #, ., +
        .toLowerCase()
}

// Matches cleaned words strictly against predefined tech stack keywords
function analyzeText(text) {
    const words = text.split(/\s+/)
    const stacks = {}

    for (const [stack, variations] of Object.entries(TECH_STACKS)) {
        const matchedWords = []
        let count = 0

        for (const w of words) {
            if (variations.includes(w)) {
                count++
                matchedWords.push(w)
            }
        }

        if (count > 0) stacks[stack] = { count, words: matchedWords }
    }

    return stacks
}

// Converts salary string into a representative numeric value
// Uses midpoint if range exists, ignores negotiable or invalid values
function parseSalaryToNumber(salary) {
    if (!salary) return null
    if (/negotiable/i.test(salary)) return null

    const nums = salary.match(/\d+/g)
    if (!nums) return null

    const values = nums.map(Number)
    if (values.length === 1) return values[0]

    return Math.round((values[0] + values[1]) / 2)
}

// Salary buckets for Bangladeshi jobs
const SALARY_BUCKETS = [
    [0, 10000], // very low / internship / freshers
    [10000, 25000], // entry-level
    [25000, 50000], // mid-level
    [50000, 70000], // senior
    [70000, 100000], // lead/manager
    [100000, Infinity], // top/executive
]

// Determines which salary bucket a number falls into
function getSalaryBucket(amount) {
    for (const [min, max] of SALARY_BUCKETS) {
        if (amount >= min && amount < max) {
            return max === Infinity ? `${min}+` : `${min}-${max}`
        }
    }
    return null
}

function saveResults(final = false) {
    fs.writeFileSync(CONFIG.OUTPUT_JSON, JSON.stringify(globalData, null, 2))

    let report = `BDJOBS TECH STACK REPORT\n`
    report += `Date: ${new Date().toLocaleString()}\n`
    report += `Total Jobs Scanned: ${globalData.totalJobsScanned}\n\n`

    report += `ONLY STACK:\n-----------------\n`
    for (const [k, v] of Object.entries(globalData.stats.onlyStack))
        report += `${k}: ${v}\n`

    report += `\nOTHER MENTIONED TOO:\n-----------------\n`
    for (const [k, v] of Object.entries(globalData.stats.otherMentioned))
        report += `${k}: ${v}\n`

    report += `\nSALARY DISTRIBUTION PER STACK (ONLY STACK JOBS):\n-----------------\n`
    for (const [stack, buckets] of Object.entries(
        globalData.stats.salaryBucketsOnlyStack
    )) {
        let totalSalaries = globalData.stats.salaryCountOnlyStack[stack] || 0
        report += `${stack} (total salaries: ${totalSalaries}):\n`
        for (const [range, count] of Object.entries(buckets)) {
            report += `  Tk. ${range}: ${count}\n`
        }
        report += '\n'
    }

    fs.writeFileSync(CONFIG.OUTPUT_TXT, report)

    if (!final)
        console.log(`Checkpoint saved at ${globalData.totalJobsScanned}`)
}

;(async () => {
    console.log('Starting scraper...')

    const browser = await puppeteer.launch({ headless: 'new' })
    const page = await browser.newPage()

    // Block unnecessary resources for speed & stealth
    await page.setRequestInterception(true)
    page.on('request', (req) => {
        const t = req.resourceType()
        if (['image', 'font', 'media'].includes(t)) req.abort()
        else req.continue()
    })

    const jobLinks = new Set()

    for (let i = 1; i <= CONFIG.MAX_LISTING_PAGES; i++) {
        try {
            await page.goto(`${CONFIG.BASE_URL}${i}`, {
                waitUntil: 'domcontentloaded',
                timeout: CONFIG.TIMEOUT,
            })

            // Extract all job detail URLs from listing page
            const links = await page.evaluate(() =>
                [...document.querySelectorAll('a[href*="jobdetails"]')]
                    .map((a) => a.href)
                    .filter((h) => h.includes('id='))
            )

            if (!links.length) break
            links.forEach((l) => jobLinks.add(l))
            console.log(`Page ${i}: ${links.length} links`)
        } catch (e) {
            console.log(`Error on page ${i}: ${e.message}`)
        }
    }

    await browser.close()

    const urls = [...jobLinks]
    console.log(`Total jobs queued: ${urls.length}`)

    const cluster = await Cluster.launch({
        concurrency: Cluster.CONCURRENCY_CONTEXT,
        maxConcurrency: CONFIG.CONCURRENCY,
        puppeteerOptions: { headless: 'new', args: ['--no-sandbox'] },
    })

    await cluster.task(async ({ page, data: url }) => {
        await page.setRequestInterception(true)
        page.on('request', (req) => {
            const t = req.resourceType()
            if (['image', 'font', 'media'].includes(t)) req.abort()
            else req.continue()
        })

        try {
            // Random sleep before visiting each job page
            await randomDelay()

            await page.goto(url, { timeout: CONFIG.TIMEOUT })

            const html = await page.content()
            const text = cleanHtmlToText(html)
            const stacks = analyzeText(text)

            // Extract salary using label-based DOM traversal
            const salary = await page.evaluate(() => {
                const spans = Array.from(document.querySelectorAll('span'))
                const label = spans.find(
                    (s) => s.innerText.trim().toLowerCase() === 'salary:'
                )
                if (!label) return null
                return label.parentElement.innerText
                    .replace(label.innerText, '')
                    .replace(/\s+/g, ' ')
                    .trim()
            })

            const { company, title } = await page.evaluate(() => {
                const container = document.querySelector(
                    'div.flex.flex-col-reverse div.flex-1'
                )

                if (!container) {
                    return {
                        company: 'Unknown Company',
                        title: 'Unknown Title',
                    }
                }

                const h2s = container.querySelectorAll('h2')

                return {
                    company: h2s[0]?.innerText.trim() || 'Unknown Company',
                    title: h2s[1]?.innerText.trim() || 'Unknown Title',
                }
            })

            if (Object.keys(stacks).length) {
                if (Object.keys(stacks).length === 1) {
                    const stack = Object.keys(stacks)[0]
                    globalData.stats.onlyStack[stack]++

                    const numericSalary = parseSalaryToNumber(salary)
                    if (numericSalary) {
                        const bucket = getSalaryBucket(numericSalary)
                        if (bucket) {
                            // Increment salary bucket count for this stack
                            globalData.stats.salaryBucketsOnlyStack[stack][
                                bucket
                            ] =
                                (globalData.stats.salaryBucketsOnlyStack[stack][
                                    bucket
                                ] || 0) + 1

                            // Increment total salaries counted for this stack
                            globalData.stats.salaryCountOnlyStack[stack]++
                        }
                    }
                }

                Object.keys(stacks).forEach(
                    (s) => globalData.stats.otherMentioned[s]++
                )

                globalData.jobs.push({
                    company,
                    title,
                    url,
                    salary,
                    stacks,
                })
            }

            globalData.totalJobsScanned++

            console.log(
                `[${globalData.totalJobsScanned}/${urls.length}] ${
                    Object.keys(stacks).length
                        ? Object.keys(stacks).join(', ')
                        : 'NONE'
                }`
            )

            if (globalData.totalJobsScanned % CONFIG.CHECKPOINT_INTERVAL === 0)
                saveResults()
        } catch (_) {}
    })

    urls.forEach((u) => cluster.queue(u))
    await cluster.idle()
    await cluster.close()

    saveResults(true)
    console.log('DONE')
})()
