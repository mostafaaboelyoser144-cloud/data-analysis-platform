# Stack Overflow Developer Survey 2026 - Answers to the Analysis Questions

## Data cleaning applied before answering

1. Standardised text formatting: 751 cell(s) fixed in 14 column(s)

2. Replaced 217 placeholder values with NaN in 12 column(s)

3. [Age] 5 value(s) outside the allowed list set to NaN

4. [WorkExp] converted to numeric

5. [YearsCode] converted to numeric

6. [ConvertedCompYearly] converted to numeric

7. [JobSat] converted to numeric

8. Range rules: 45 invalid value(s) set to NaN in 3 column(s)

9. Removed 80 duplicate row(s) (same ResponseId, including '_DUP' copies)

10. Removed 0 duplicate row(s) (exact)

Rows: 10,080 loaded -> 10,000 after cleaning.

## Q1 - Dataset overview: How many survey responses and columns are available after loading the dataset?

The raw file has 10,080 responses and 24 columns. After cleaning (duplicates removed) 10,000 unique responses remain with the same 24 columns.

| stage | responses | columns |
|---|---|---|
| After loading | 10,080 | 24 |
| After cleaning | 10,000 | 24 |

## Q2 - Data quality: Which columns contain missing values, and what is the missing-value percentage for each?

23 of 24 columns contain missing values in the loaded file (every column except ResponseId). Placeholders such as 'Unknown' / 'Not Specified' were converted to real missing values, so percentages rise slightly after cleaning. The highest after cleaning: WebFrameworkHaveWorkedWith (69.08%), AIDaily (67.03%), AIWorkCurrentlyUse (66.64%). The full table is below.

| column | missing (loaded) | missing_% (loaded) | missing (cleaned) | missing_% (cleaned) |
|---|---|---|---|---|
| WebFrameworkHaveWorkedWith | 6955 | 69 | 6908 | 69.08 |
| AIDaily | 6730 | 66.77 | 6703 | 67.03 |
| AIWorkCurrentlyUse | 6711 | 66.58 | 6664 | 66.64 |
| CloudPlatHaveWorkedWith | 6702 | 66.49 | 6660 | 66.6 |
| LanguagesWantToWorkWith | 6622 | 65.69 | 6572 | 65.72 |
| DatabasesHaveWorkedWith | 6370 | 63.19 | 6325 | 63.25 |
| DevIDEHaveWorkedWith | 5972 | 59.25 | 5926 | 59.26 |
| ConvertedCompYearly | 5950 | 59.03 | 5918 | 59.18 |
| AITrust | 5735 | 56.89 | 5724 | 57.24 |
| LanguagesHaveWorkedWith | 5693 | 56.48 | 5652 | 56.52 |
| AISentiment | 5640 | 55.95 | 5632 | 56.32 |
| Compensation | 5619 | 55.74 | 5583 | 55.83 |
| AISelect | 4669 | 46.32 | 4639 | 46.39 |
| JobSat | 4351 | 43.16 | 4342 | 43.42 |
| Industry | 4287 | 42.53 | 4274 | 42.74 |
| OrgSize | 3518 | 34.9 | 3525 | 35.25 |
| Country | 3323 | 32.97 | 3298 | 32.98 |
| WorkExp | 2526 | 25.06 | 2527 | 25.27 |
| YearsCode | 2260 | 22.42 | 2272 | 22.72 |
| Role | 2159 | 21.42 | 2147 | 21.47 |
| Education | 563 | 5.59 | 585 | 5.85 |
| Employment | 417 | 4.14 | 439 | 4.39 |
| Age | 404 | 4.01 | 406 | 4.06 |
| ResponseId | 0 | 0 | 0 | 0 |

*[Figure: Which columns contain missing values, and what is the missing-value percentage for each?]*

## Q3 - Data quality: Are there exact duplicate records or near-duplicate records?

Yes. There are 43 exact duplicate rows in the loaded file (48 once text formatting is fixed) and 30 near-duplicate rows whose ResponseId carries a '_DUP' suffix (all other fields copied). Together 80 repeated records were removed, leaving 10,000 unique responses.

| check | count |
|---|---|
| Exact duplicate rows (loaded file) | 43 |
| Exact duplicates after fixing text formatting | 48 |
| Rows with a repeated ResponseId (copies of another row) | 50 |
| Near-duplicates: ID ends with '_DUP' | 30 |
| Near-duplicates: identical in all columns except ResponseId (rows >=50% filled) | 37 |

## Q4 - Data quality: Which columns have inconsistent text formatting (case or extra spaces)?

14 columns have inconsistent text formatting (751 cells): Age, Country, Education, Employment, Role, WorkExp, YearsCode, Industry, OrgSize, JobSat, ConvertedCompYearly, AIDaily, AISentiment, AITrust. The same value appears with different case (e.g. 'EMPLOYED') or leading/trailing spaces. They were standardised to the most frequent spelling of each value.

| column | inconsistent_cells | examples |
|---|---|---|
| Age | 1 | ' 42 ' |
| Country | 75 | ' turkey ', 'INDIA ', 'CHILE ' |
| Education | 75 | " bachelor's degree (b.a., b.s., b.eng., etc.) ", ' some college/university study without earning a degree ', ' other, please specify ' |
| Employment | 75 | ' employed ', ' independent contractor, freelancer, or self-employed ', 'EMPLOYED ' |
| Role | 75 | ' developer, embedded applications or devices ', 'DATA OR BUSINESS ANALYST ', ' developer, back-end ' |
| WorkExp | 1 | ' 12 ' |
| YearsCode | 1 | ' 20 ' |
| Industry | 75 | 'SOFTWARE DEVELOPMENT ', 'ENERGY ', 'HEALTHCARE ' |
| OrgSize | 75 | '5,000 TO 9,999 EMPLOYEES ', '20 TO 99 EMPLOYEES ', 'LESS THAN 20 EMPLOYEES ' |
| JobSat | 75 | ' 5.0 ', '10.0 ', '9.0 ' |
| ConvertedCompYearly | 1 | ' 125000 ' |
| AIDaily | 74 | ' 4+ hours/day ', ' 1-2 hours/day ', '2-4 HOURS/DAY ' |
| AISentiment | 75 | ' very favorable ', ' somewhat favorable ', 'VERY UNFAVORABLE ' |
| AITrust | 73 | 'I TRUST IT WHEN I CAN EASILY VERIFY THE OUTPUT ', ' i trust it for many tasks, but not important work decisions ', ' i trust it when i can easily verify the output ' |

## Q5 - Data quality: Are there invalid or implausible values in Age, WorkExp, YearsCode, or ConvertedCompYearly?

Yes, 54 implausible values were found. Age contains values that are not age groups (-3, 150, 42, 5, 999); WorkExp and YearsCode contain negative or impossible numbers (more than 60 years, up to 999) and the word 'unknown'; ConvertedCompYearly contains negative or zero amounts and impossible values up to 999,999,999 dollars. All of them were set to missing.

| column | total invalid | out-of-range / wrong type | non-numeric text (e.g. 'unknown') | rule | examples |
|---|---|---|---|---|---|
| Age | 6 | 5 | 1 | must be one of the survey age groups | -3, 150, 42, 5, 999 |
| WorkExp | 18 | 17 | 1 | between 0 and 60 | -4, 61, 62, 77, 85, 99 |
| YearsCode | 24 | 23 | 1 | between 0 and 60 | -5, 61, 62, 63, 64, 65 |
| ConvertedCompYearly | 6 | 5 | 1 | between 1 and 10,000,000 | -5,000, 0, 31,919,350, 888,888,888, 999,999,999 |

## Q6 - Demographics: What are the most common age groups and countries among respondents?

The most common age group is 25-34 years old (30.8% of answers). The top countries are United States of America, Germany, India; United States of America alone represents 22.4% of respondents who gave a country.

| value | count | % |
|---|---|---|
| Under 18 years old | 319 | 3.3 |
| 18-24 years old | 1493 | 15.6 |
| 25-34 years old | 2952 | 30.8 |
| 35-44 years old | 2578 | 26.9 |
| 45-54 years old | 1282 | 13.4 |
| 55-64 years old | 583 | 6.1 |
| 65 years or older | 264 | 2.8 |
| Prefer not to say | 123 | 1.3 |

*[Figure: What are the most common age groups and countries among respondents?]*

## Q6 - Top 10 countries

| value | count | % |
|---|---|---|
| United States of America | 1498 | 22.4 |
| Germany | 629 | 9.4 |
| India | 417 | 6.2 |
| United Kingdom of Great Britain and Northern Ireland | 410 | 6.1 |
| Canada | 266 | 4 |
| France | 240 | 3.6 |
| Netherlands | 169 | 2.5 |
| Italy | 165 | 2.5 |
| Poland | 160 | 2.4 |
| Australia | 159 | 2.4 |

## Q7 - Education & employment: What education levels and employment statuses are most common?

The most common education level is 'Bachelor's degree (B.A., B.S., B.Eng., etc.)' (40.2%). The most common employment status is 'Employed' (65.8%), followed by 'Independent contractor, freelancer, or self-employed' (14.8%).

| value | count | % |
|---|---|---|
| Bachelor's degree (B.A., B.S., B.Eng., etc.) | 3788 | 40.2 |
| Master's degree (M.A., M.S., M.Eng., MBA, etc.) | 2407 | 25.6 |
| Some college/university study without earning a degree | 1167 | 12.4 |
| Secondary school (e.g. American high school, German Realschule or Gymnasium, etc.) | 759 | 8.1 |
| Professional degree (JD, MD, Ph.D, Ed.D, etc.) | 564 | 6 |
| Associate degree (A.A., A.S., etc.) | 293 | 3.1 |
| Primary/elementary school | 227 | 2.4 |
| Other, please specify | 210 | 2.2 |

*[Figure: What education levels and employment statuses are most common?]*

## Q7 - Employment status

| value | count | % |
|---|---|---|
| Employed | 6287 | 65.8 |
| Independent contractor, freelancer, or self-employed | 1414 | 14.8 |
| Student | 974 | 10.2 |
| Not employed | 521 | 5.4 |
| Retired | 187 | 2 |
| I prefer not to say | 178 | 1.9 |

## Q8 - Professional profile: Which professional roles and industries are most represented?

The leading role is 'Developer, full-stack' (28.2%), then 'Developer, back-end' (13.2%). The leading industry is 'Software development' (20.3%), then 'IT services, consulting, systems integration, or managed services' (15.9%).

| value | count | % |
|---|---|---|
| Developer, full-stack | 2213 | 28.2 |
| Developer, back-end | 1033 | 13.2 |
| Student | 562 | 7.2 |
| Architect, software or solutions | 536 | 6.8 |
| Developer, desktop or enterprise applications | 304 | 3.9 |
| Developer, front-end | 275 | 3.5 |
| Developer, embedded applications or devices | 230 | 2.9 |
| Developer, mobile | 217 | 2.8 |
| Academic researcher | 209 | 2.7 |
| Engineering manager | 191 | 2.4 |

*[Figure: Which professional roles and industries are most represented?]*

## Q8 - Top 10 industries

| value | count | % |
|---|---|---|
| Software development | 1164 | 20.3 |
| IT services, consulting, systems integration, or managed services | 909 | 15.9 |
| Other, please specify | 421 | 7.4 |
| Banking/financial services | 349 | 6.1 |
| Healthcare | 289 | 5 |
| Retail, e-commerce, or consumer services | 279 | 4.9 |
| Fintech | 273 | 4.8 |
| Engineering services or applied R&D | 230 | 4 |
| Education | 227 | 4 |
| Government | 218 | 3.8 |

## Q9 - Experience: How is professional work experience distributed? How does it compare with coding experience?

Median professional experience is 11 years (mean 14.2); median coding experience is 15 years (mean 17.2). Coding experience is on average 3.6 years longer than work experience, and 90.4% of respondents have coded at least as long as they have worked professionally. The two are strongly correlated (Pearson r = 0.86).

| statistic | WorkExp | YearsCode |
|---|---|---|
| count | 7,473 | 7,728 |
| mean | 14.16 | 17.19 |
| median | 11 | 15 |
| std | 11.28 | 11.65 |
| min | 1 | 0 |
| max | 60 | 60 |

*[Figure: How is professional work experience distributed? How does it compare with coding experience?]*

## Q9 - Work experience bands

| WorkExp (years) | count | % |
|---|---|---|
| 0-2 | 1031 | 13.8 |
| 3-5 | 1048 | 14 |
| 6-10 | 1444 | 19.3 |
| 11-20 | 2145 | 28.7 |
| 21-30 | 1139 | 15.2 |
| 31+ | 666 | 8.9 |

## Q10 - Organization: What organization sizes are represented, and which size category is most common?

9 organization size categories are represented. The most common is '20 to 99 employees' (17.2%), followed by '100 to 499 employees' (16.6%).

| value | count | % |
|---|---|---|
| 20 to 99 employees | 1113 | 17.2 |
| 100 to 499 employees | 1077 | 16.6 |
| Less than 20 employees | 1077 | 16.6 |
| 10,000 or more employees | 912 | 14.1 |
| 1,000 to 4,999 employees | 737 | 11.4 |
| Just me - I am a freelancer, sole proprietor, etc. | 686 | 10.6 |
| 500 to 999 employees | 397 | 6.1 |
| 5,000 to 9,999 employees | 314 | 4.8 |
| I don’t know | 162 | 2.5 |

*[Figure: What organization sizes are represented, and which size category is most common?]*

## Q11 - Job satisfaction: What is the overall distribution of job satisfaction?

Job satisfaction (0-10) is left-skewed (most people are satisfied): median 7, mean 6.93. The most common score is 8 and 67.0% of respondents rate their satisfaction 7 or higher.

| JobSat (0-10) | count | % |
|---|---|---|
| 0 | 77 | 1.4 |
| 1 | 64 | 1.1 |
| 2 | 139 | 2.5 |
| 3 | 237 | 4.2 |
| 4 | 215 | 3.8 |
| 5 | 441 | 7.8 |
| 6 | 696 | 12.3 |
| 7 | 1,155 | 20.4 |
| 8 | 1,393 | 24.6 |
| 9 | 702 | 12.4 |
| 10 | 539 | 9.5 |

*[Figure: What is the overall distribution of job satisfaction?]*

## Q12 - Compensation: What are the median and mean annual converted compensation values?

After removing invalid entries the median is $79,610 and the mean is $100,208 (n = 4,082). The mean is higher than the median because compensation is right-skewed. The raw mean ($565,349) is distorted by impossible values; capping IQR outliers gives a mean of $91,219.

| version | count | median | mean |
|---|---|---|---|
| Raw values (with invalid entries) | 4129 | 79,610 | 565,349 |
| Cleaned (invalid values removed) | 4082 | 79,610 | 100,208 |
| Cleaned + IQR outliers capped | 4082 | 79,610 | 91,219 |

*[Figure: What are the median and mean annual converted compensation values?]*

## Q13 - Compensation: Does annual converted compensation vary by country, role, or work experience?

Yes, strongly by country: among countries with at least 50 salary answers the highest median is $150,000 (United States of America), about 11.0 times the lowest (Kruskal-Wallis p = 1e-239). It also varies by role (top: Engineering manager, median $136,722) and rises with experience (Spearman rho = 0.41, p = 2.5e-151).

| Country | count | median | mean |
|---|---|---|---|
| United States of America | 921 | 150,000 | 174,902 |
| Switzerland | 76 | 146,591 | 155,096 |
| Australia | 99 | 105,247 | 114,868 |
| United Kingdom of Great Britain and Northern Ireland | 255 | 94,428 | 114,377 |
| Canada | 175 | 92,188 | 111,500 |
| Germany | 408 | 85,296 | 86,911 |
| Netherlands | 109 | 75,061 | 86,965 |
| Sweden | 75 | 67,853 | 72,875 |
| Poland | 91 | 65,733 | 74,118 |
| Spain | 111 | 61,413 | 72,069 |

*[Figure: Does annual converted compensation vary by country, role, or work experience?]*

## Q13 - By role (top 10, n >= 50)

| Role | count | median | mean |
|---|---|---|---|
| Engineering manager | 122 | 136,722 | 149,793 |
| Senior executive (C-suite, VP, etc.) | 52 | 127,550 | 180,854 |
| AI/ML engineer | 59 | 113,728 | 108,208 |
| Architect, software or solutions | 308 | 103,904 | 125,082 |
| Data engineer | 71 | 90,982 | 106,879 |
| Developer, embedded applications or devices | 135 | 85,805 | 117,891 |
| Developer, desktop or enterprise applications | 153 | 85,296 | 100,296 |
| Developer, back-end | 575 | 81,884 | 115,417 |
| DevOps engineer or professional | 77 | 79,610 | 94,138 |
| Developer, full-stack | 1182 | 73,625 | 86,095 |

## Q13 - By work experience band

| band | count | median | mean |
|---|---|---|---|
| 0-2 | 300 | 25,692 | 40,040 |
| 3-5 | 534 | 43,118 | 53,805 |
| 6-10 | 782 | 71,734 | 93,856 |
| 11-20 | 1227 | 95,000 | 118,390 |
| 21-30 | 647 | 103,960 | 137,762 |
| 31+ | 304 | 112,815 | 117,897 |

## Q14 - Programming languages: Which programming languages are most commonly used, and which are most desired?

Most used: JavaScript, Python, HTML/CSS (top: JavaScript, 62.14% of respondents). Most desired: Python, SQL, HTML/CSS. The largest gain in demand over current use is Rust (+16.2 percentage points).

| value | count used | % of respondents used | count desired | % of respondents desired | gap (desired - used) % |
|---|---|---|---|---|---|
| JavaScript | 2,702 | 62.14 | 1,234 | 36 | -26.14 |
| Python | 2,615 | 60.14 | 1,509 | 44.02 | -16.12 |
| HTML/CSS | 2,564 | 58.97 | 1,289 | 37.6 | -21.37 |
| SQL | 2,535 | 58.3 | 1,402 | 40.9 | -17.4 |
| Bash/Shell (all shells) | 2,238 | 51.47 | 1,128 | 32.91 | -18.56 |
| TypeScript | 1,957 | 45.01 | 1,245 | 36.32 | -8.69 |
| Java | 1,212 | 27.87 | 565 | 16.48 | -11.39 |
| C# | 1,200 | 27.6 | 719 | 20.97 | -6.63 |
| PowerShell | 1,079 | 24.82 | 376 | 10.97 | -13.85 |
| C++ | 1,070 | 24.61 | 677 | 19.75 | -4.86 |
| C | 950 | 21.85 | 625 | 18.23 | -3.62 |
| Rust | 775 | 17.82 | 1,165 | 33.98 | 16.16 |
| PHP | 774 | 17.8 | 0 | 0 | -17.8 |
| Go | 744 | 17.11 | 798 | 23.28 | 6.17 |
| Kotlin | 485 | 11.15 | 413 | 12.05 | 0.9 |
| Zig | 0 | 0 | 360 | 10.5 | 10.5 |

*[Figure: Which programming languages are most commonly used, and which are most desired?]*

## Q15 - Technology stack: Which databases, cloud platforms, web frameworks, and IDEs are most frequently used?

Most frequently used - Databases: PostgreSQL (58.83%); Cloud platforms: Docker / Docker Compose (59.52%); Web frameworks: Node.js (48.16%); IDEs: Visual Studio Code (72.14%). Percentages are the share of respondents who answered the question and selected the option.

| value | count | % of respondents |
|---|---|---|
| PostgreSQL | 2162 | 58.83 |
| SQLite | 1575 | 42.86 |
| MySQL | 1291 | 35.13 |
| Redis | 1039 | 28.27 |
| Microsoft SQL Server | 1005 | 27.35 |
| MariaDB | 743 | 20.22 |
| MongoDB | 712 | 19.37 |
| Elasticsearch | 537 | 14.61 |

*[Figure: Which databases, cloud platforms, web frameworks, and IDEs are most frequently used?]*

## Q15 - Top 8 - Cloud platforms

| value | count | % of respondents |
|---|---|---|
| Docker / Docker Compose | 1988 | 59.52 |
| npm | 1799 | 53.86 |
| pip | 1413 | 42.31 |
| Amazon Web Services (AWS) | 1407 | 42.13 |
| Vite | 951 | 28.47 |
| Homebrew | 892 | 26.71 |
| Kubernetes | 877 | 26.26 |
| Microsoft Azure | 835 | 25 |

## Q15 - Top 8 - Web frameworks

| value | count | % of respondents |
|---|---|---|
| Node.js | 1489 | 48.16 |
| React | 1322 | 42.76 |
| Next.js | 706 | 22.83 |
| jQuery | 628 | 20.31 |
| ASP.NET Core | 622 | 20.12 |
| FastAPI | 582 | 18.82 |
| Vue.js | 552 | 17.85 |
| Express | 521 | 16.85 |

## Q15 - Top 8 - IDEs

| value | count | % of respondents |
|---|---|---|
| Visual Studio Code | 2939 | 72.14 |
| Notepad++ | 1131 | 27.76 |
| Visual Studio | 1106 | 27.15 |
| Vim | 1102 | 27.05 |
| IntelliJ IDEA | 979 | 24.03 |
| Cursor | 631 | 15.49 |
| Android Studio | 618 | 15.17 |
| Neovim | 613 | 15.05 |

## Q16 - AI adoption: What AI tool usage/selection responses are most common?

Most respondents use AI: 17.33% say they do not use AI tools. The most selected option is 'AI coding assistants or coding agents' (66.52% of respondents), followed by 'General-purpose AI chat tools' (62.25%). The most common exact combination is 'AI coding assistants or coding agents;General-purpose AI chat tools'.

| value | count | % of respondents |
|---|---|---|
| AI coding assistants or coding agents | 3566 | 66.52 |
| General-purpose AI chat tools | 3337 | 62.25 |
| AI agents or automated workflows | 1401 | 26.13 |
| I don’t use AI tools | 929 | 17.33 |
| Internal AI tools built by my company | 927 | 17.29 |

*[Figure: What AI tool usage/selection responses are most common?]*

## Q16 - Most common exact answers

| value | count | % |
|---|---|---|
| AI coding assistants or coding agents;General-purpose AI chat tools | 1262 | 23.5 |
| I don’t use AI tools | 896 | 16.7 |
| AI coding assistants or coding agents | 709 | 13.2 |
| General-purpose AI chat tools | 694 | 12.9 |
| AI agents or automated workflows;AI coding assistants or coding agents;General-purpose AI chat tools | 606 | 11.3 |
| AI agents or automated workflows;AI coding assistants or coding agents;General-purpose AI chat tools;Internal AI tools built by my company | 468 | 8.7 |
| AI coding assistants or coding agents;General-purpose AI chat tools;Internal AI tools built by my company | 179 | 3.3 |
| AI agents or automated workflows;AI coding assistants or coding agents | 177 | 3.3 |

## Q17 - AI adoption: How frequently do respondents report daily AI use?

The most common answer is '4+ hours/day' (30.7%). 54.7% of respondents use AI at least 2 hours a day.

| value | count | % |
|---|---|---|
| <1 hour and not every day | 233 | 7.1 |
| <1 hour every day | 412 | 12.5 |
| 1-2 hours/day | 850 | 25.8 |
| 2-4 hours/day | 791 | 24 |
| 4+ hours/day | 1011 | 30.7 |

*[Figure: How frequently do respondents report daily AI use?]*

## Q18 - AI sentiment & trust: What is the distribution of sentiment toward AI and trust in AI?

Sentiment is mostly positive: 62.3% favorable versus 20.1% unfavorable. Trust is conditional - the most common answer is 'I trust it when I can easily verify the output' (47.7%), while only 6.7% trust AI for many tasks including important work decisions.

| value | count | % |
|---|---|---|
| Very unfavorable | 291 | 6.7 |
| Somewhat unfavorable | 588 | 13.5 |
| Neutral | 714 | 16.3 |
| Somewhat favorable | 1354 | 31 |
| Very favorable | 1367 | 31.3 |
| Not sure | 54 | 1.2 |

*[Figure: What is the distribution of sentiment toward AI and trust in AI?]*

## Q18 - Trust in AI

| value | count | % |
|---|---|---|
| I trust it when I can easily verify the output | 2039 | 47.7 |
| I trust it for many tasks, but not important work decisions | 716 | 16.7 |
| I trust it for low-risk work tasks only | 710 | 16.6 |
| I do not trust it for most work tasks | 506 | 11.8 |
| I trust it for many tasks, including important work decisions | 285 | 6.7 |
| Not sure / I do not use AI tools | 20 | 0.5 |

## Q19 - AI at work: What AI tools or use cases are currently used at work most often?

The most frequent work use cases are 'Generating code in a familiar area' (76.74% of respondents), 'Debugging, troubleshooting, or refactoring code' (69.36%) and 'Answering straightforward technical questions' (62.74%).

| value | count | % of respondents |
|---|---|---|
| Generating code in a familiar area | 2560 | 76.74 |
| Debugging, troubleshooting, or refactoring code | 2314 | 69.36 |
| Answering straightforward technical questions | 2093 | 62.74 |
| Writing or improving tests | 2062 | 61.81 |
| Generating code in an unfamiliar area | 2022 | 60.61 |
| Writing documentation, comments, or knowledge base content | 1816 | 54.44 |
| Answering complex or ambiguous technical questions | 1792 | 53.72 |
| Understanding or onboarding to a new codebase | 1789 | 53.63 |
| Searching, summarizing, or interpreting internal knowledge | 1776 | 53.24 |
| Architecture or technical design exploration | 1729 | 51.83 |
| Analyzing data, logs, metrics, or query results | 1463 | 43.85 |
| Reviewing code, pull requests, or design decisions | 1439 | 43.14 |

*[Figure: What AI tools or use cases are currently used at work most often?]*

## Q20 - Relationships: Is job satisfaction associated with work experience, employment status, or country?

Work experience: Spearman rho = 0.122 (p = 8.3e-19), statistically significant but very weak. Employment status: median satisfaction ranges from 5.0 to 8.0 across groups with at least 30 answers (Kruskal-Wallis p = 8.1e-13, statistically significant). Country: mean satisfaction differs between countries (Kruskal-Wallis p = 6.6e-05, statistically significant). With this many respondents even small differences are significant, so the practical size of each effect is small.

| Employment | count | median | mean |
|---|---|---|---|
| Independent contractor, freelancer, or self-employed | 941 | 8 | 7.2 |
| Employed | 4275 | 7 | 6.9 |
| Student | 143 | 7 | 6.3 |
| Not employed | 36 | 5 | 5.1 |

*[Figure: Is job satisfaction associated with work experience, employment status, or country?]*

## Q20 - Job satisfaction by country (top 10 by mean median, n >= 50)

| Country | count | median | mean |
|---|---|---|---|
| Australia | 112 | 8 | 7.2 |
| Belgium | 50 | 8 | 7.5 |
| Brazil | 91 | 8 | 7.3 |
| Spain | 120 | 8 | 7.2 |
| Sweden | 108 | 8 | 7.6 |
| Portugal | 53 | 8 | 7.5 |
| Austria | 70 | 7 | 6.7 |
| Germany | 516 | 7 | 6.8 |
| Canada | 211 | 7 | 7.3 |
| Czech Republic | 72 | 7 | 7 |

## Q21 - Relationships: How does AI trust or sentiment differ across employment status or professional roles?

Favorable sentiment ranges from 47.2% to 74.1% across employment statuses and from 61.5% to 78.0% across the top roles. Chi-square tests: sentiment vs employment p = 1.9e-18 (V = 0.08), sentiment vs role p = 6.1e-06 (V = 0.08), trust vs employment p = 2.1e-08, trust vs role p = 0.00026. Cramer's V values close to 0 mean the differences exist but are small.

| Employment | count | favorable_% |
|---|---|---|
| Retired | 81 | 74.1 |
| Independent contractor, freelancer, or self-employed | 604 | 68.9 |
| Employed | 2937 | 62.2 |
| Not employed | 207 | 60.9 |
| I prefer not to say | 36 | 58.3 |
| Student | 322 | 47.2 |

*[Figure: How does AI trust or sentiment differ across employment status or professional roles?]*

## Q21 - Favorable sentiment by role (top 10, n >= 50)

| Role | count | favorable_% |
|---|---|---|
| Founder or entrepreneur | 50 | 78 |
| Senior executive (C-suite, VP, etc.) | 65 | 76.9 |
| Engineering manager | 105 | 76.2 |
| Architect, software or solutions | 320 | 75.3 |
| AI/ML engineer | 59 | 72.9 |
| Developer, mobile | 112 | 65.2 |
| Developer, front-end | 149 | 64.4 |
| Data engineer | 68 | 63.2 |
| Developer, full-stack | 1214 | 61.6 |
| Developer, embedded applications or devices | 109 | 61.5 |

## Q21 - Statistical tests

| relationship | chi-square p-value | Cramer's V |
|---|---|---|
| Sentiment vs Employment | 1.95e-18 | 0.083 |
| Sentiment vs Role | 6.1e-06 | 0.084 |
| Trust vs Employment | 2.08e-08 | 0.064 |
| Trust vs Role | 0.000265 | 0.079 |

## Q22 - Summary: What are the three most important insights from the cleaned dataset?

1) AI is mainstream but trusted with care: 83% of respondents use AI tools, 62.3% view AI favorably, and the most common trust stance is 'I trust it when I can easily verify the output' (47.7%). 54.7% use AI 2+ hours a day.  2) Pay is highly skewed and depends on geography: the median compensation is $79,610 versus a mean of $100,208, and the top country median (United States of America, $150,000) is about 11.0x the lowest among countries with enough data.  3) The stack leans on a few tools while demand is shifting: JavaScript is the most used language (62.14%), Rust shows the biggest rise in desire over use (+16.2 points). Note that 42.6% of the cells were missing before cleaning, so every result describes the respondents who answered each question.

| # | insight |
|---|---|
| 1 | AI is mainstream but trusted with care: 83% of respondents use AI tools, 62.3% view AI favorably, and the most common trust stance is 'I trust it when I can easily verify the output' (47.7%). 54.7% use AI 2+ hours a day. |
| 2 | Pay is highly skewed and depends on geography: the median compensation is $79,610 versus a mean of $100,208, and the top country median (United States of America, $150,000) is about 11.0x the lowest among countries with enough data. |
| 3 | The stack leans on a few tools while demand is shifting: JavaScript is the most used language (62.14%), Rust shows the biggest rise in desire over use (+16.2 points). Note that 42.6% of the cells were missing before cleaning, so every result describes the respondents who answered each question. |
