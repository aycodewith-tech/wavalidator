# WhatsApp Bulk Number Verifier

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-PyQt5-41CD52?logo=qt&logoColor=white)](https://pypi.org/project/PyQt5/)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey)]()
[![License](https://img.shields.io/badge/License-Educational%20use%20only-red)]()
[![PRs](https://img.shields.io/badge/PRs-welcome%20for%20learning-blueviolet)]()

A small Python + PyQt5 desktop tool that takes a list of phone numbers and tells you, one by one, whether each number is a **real, dialable number** and whether WhatsApp publishes a **public profile** for it.

> ### ⚠️ EDUCATIONAL USE ONLY
>
> **This project was written as a college assignment and is published for educational and learning purposes only.**
>
> It is **not** a marketing tool, **not** a mass-messaging tool and **not** a data-collection tool. It sends **no messages**, creates **no accounts**, stores **no data** and bypasses **no security control**. It only reads publicly available information that WhatsApp itself serves on its public click-to-chat page, at a deliberately slow pace (one request every 0.4 s).
>
> **Do not** use it to build contact lists, to harvest phone numbers, to profile people, to send unsolicited messages, or for any purpose that breaks WhatsApp's Terms of Service or the privacy laws of your country (GDPR, UAE PDPL, CCPA, etc.).
>
> The author accepts **no responsibility** for any misuse or damage caused by this software. **Use at your own risk.**

---

## Table of Contents

- [About the Project](#about-the-project)
- [Features](#features)
- [Screenshot](#screenshot)
- [How It Works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Understanding the Output](#understanding-the-output)
- [Saving the Results](#saving-the-results)
- [Configuration](#configuration)
- [Limitations](#limitations)
- [Troubleshooting](#troubleshooting)
- [Project Structure](#project-structure)
- [Ethical and Legal Notice](#ethical-and-legal-notice)
- [License](#license)
- [Author and Credits](#author-and-credits)

---

## About the Project

Manually checking whether a phone number is on WhatsApp is slow: you have to open WhatsApp, paste the number, watch for a profile name, then go back and do it again. This project automates that loop for a **list of numbers typed by hand**, and presents the answer in a simple desktop window.

The project was built as **Project 182 – Assignment 295, Semester 3, 2026** (College of OAG).

Two things guide the design:

- **No fake results.** If the tool cannot confirm something, it says so instead of inventing an answer.
- **No aggressive scraping.** Requests are throttled, timeouts are short and the whole run can be stopped with one click.

---

## Features

- **Bulk input** — paste or type as many numbers as you like, one per line.
- **Flexible formats** — `+971501234567`, `971501234567`, `0501234567` and `50-123-4567` are all accepted. Numbers typed without a country code are read as UAE numbers.
- **Offline validation first** — obviously wrong input (too short, too long, not a real number) is rejected locally before any network request is made.
- **Real number intelligence** — for valid numbers the tool reports country, carrier and line type (mobile, landline, VoIP, toll-free, …) using Google's libphonenumber database.
- **Public WhatsApp profile lookup** — reads the profile name and account type that WhatsApp itself publishes.
- **Live progress** — a status line shows `Checking 3 of 12: +971501234567` while the run is in progress.
- **Stop button** — ends the run after the number currently being checked.
- **Clear Results** — resets the window to a clean `Ready.` state.
- **Save to `.txt`** — writes only the valid numbers that have *no* public WhatsApp profile to a plain text file, one number per line, so the shortlist can be reused.
- **Honest error reporting** — HTML error pages are stripped down to one readable line; HTTP 429 (rate limit) is reported with a retry hint.
- **Resilient** — if the `phonenumbers` package is missing the app still starts and falls back to a simple local digit check.
- **Graceful degradation** — if WhatsApp does not answer, results are marked *unreachable*, never *invalid*.

---

## Screenshot

![Main window of the WhatsApp Bulk Number Verifier](docs/screenshot.png)

---

## How It Works

Every number goes through two independent stages. Nothing is invented: if a stage fails or has no answer, the tool says so.

```mermaid
flowchart TD
    A[Number typed by the user] --> B[Local sanity check: 7 to 15 digits?]
    B -- no --> X[Invalid number]
    B -- yes --> C[Stage 1: phonenumbers / libphonenumber, offline]
    C --> D{Possible and valid for its country?}
    D -- no --> X
    D -- yes --> E[E.164 format + country + carrier + line type]
    E --> F[Stage 2: GET api.whatsapp.com/send?phone=digits]
    F --> G{HTTP 200?}
    G -- no --> H[Unverified - WhatsApp page unreachable]
    G -- yes --> I[Read meta og:title and meta description]
    I --> J{Profile published?}
    J -- yes --> K[On WhatsApp: name + account type]
    J -- no --> L[Valid number - no WhatsApp profile shown]
```

### Stage 1 — Is it a real number? (offline)

`phonenumbers` is a Python port of Google's **libphonenumber**. It parses the text you typed, decides whether the number is *possible* and *valid* for the country it belongs to, and then normalises it to **E.164** (`+971501234567`). From the same library we also take:

- the country / region name
- the carrier name
- the line type (mobile, landline, VoIP, toll-free, premium, …)

No network connection is used in this stage.

### Stage 2 — Does WhatsApp show a profile? (public page)

The tool requests WhatsApp's public click-to-chat page:

```
https://api.whatsapp.com/send?phone=<digits>
```

When WhatsApp recognises the number and the account is publicly visible (for example a **Business Account**), the page carries the display name in `<meta property="og:title">` and the account kind in `<meta name="description">`. Those two tags are read and reported.

If the page loads but contains the generic title *"Share on WhatsApp"*, that means WhatsApp simply does not publish a profile for that number — a real personal account behaves exactly like this. In that case the result is reported as **valid number, no public profile shown**, **not** as *invalid*.

### Notes for the curious

The earlier version of this project requested `https://api.whatsapp.com/v16/contacts`. That endpoint **never existed** — it answers `HTTP 404`, which is why every number previously came back as *"Unverified (API unavailable)"*. It has been replaced with the two stages described above. Confirm numbers through the official **WhatsApp Business Cloud API** (requires your own Meta app and token).

---

## Requirements

- **Python** 3.8 or newer (tested on Python 3.11)
- **Operating system** — macOS, Windows or Linux with a graphical desktop session
- **Internet connection** — needed for Stage 2 only

Python packages (see `requirements.txt`):

- `requests` — HTTP requests
- `PyQt5` — the desktop interface
- `phonenumbers` — libphonenumber port for number validation

---

## Installation

1. Clone or download the project:

   ```bash
   git clone https://github.com/your-username/whatsapp-bulk-number-verifier.git
   cd whatsapp-bulk-number-verifier
   ```

2. Create and activate a virtual environment (recommended):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # macOS / Linux
   .venv\Scripts\activate           # Windows
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

---

## Usage

Run the application:

```bash
python main.py
```

Then, in the window that opens:

1. Type or paste your numbers into the input box, **one per line**:

   ```
   +971501234567
   50-123-4567
   971528247893
   ```

2. Press **Validate Numbers**.
3. Watch the status line as each number is checked. Press **Stop** at any time to end the run after the current number.
4. Read the results in the text area, or press **Clear Results** to start over.

Results are displayed immediately and are **not** written to disk. Closing the window ends the session.

---

## Understanding the Output

Each line in the results area follows this shape:

```
[STATUS] NUMBER | Name: ... | Account: ... | Carrier: ... | Error: ... | Retry After: 0s
```

The possible status labels are:

- **`✓ On WhatsApp`** — WhatsApp publishes a public profile for the number; the name and account type are shown.
- **`• Valid number - no WhatsApp profile shown`** — the number is real and dialable, but WhatsApp publishes no profile for it (typical for private personal accounts).
- **`✗ Invalid number`** — the number is not a possible or not a valid number for its country. No network request is made.
- **`⚠ Unverified - WhatsApp page unreachable`** — the number itself was fine, but WhatsApp could not be reached (timeout, connection error, HTTP 429 rate limit, or another HTTP error). The reason is shown in the `Error:` field.

The `Retry After` field is only meaningful for HTTP 429 responses and holds the number of seconds the tool suggests waiting.

---

## Saving the Results

The interesting output of this tool is the middle group: numbers that are **real and dialable but have no public WhatsApp profile**. Those numbers can be saved to a plain text file.

There are two ways to save them:

- **Automatically** — when a run finishes, the file is written and the path appears in the status line. Turn this off by setting `AUTO_SAVE_AFTER_RUN = False`.
- **On demand** — press the **Save to .txt** button at any time.

What is saved, and what is not:

| Result status | Saved? |
| --- | --- |
| `• Valid number - no WhatsApp profile shown` | **Yes** |
| `✓ On WhatsApp` (public profile) | No |
| `✗ Invalid number` | No |
| `⚠ Unverified - WhatsApp page unreachable` | No |

Files are written to `results/valid_no_public_profile_<date>-<time>.txt` next to `main.py`. A second save in the same second gets a `-2`, `-3` … suffix, so earlier saves are never overwritten.

The file looks like this — `#` lines are a comment header, everything after them is one E.164 number per line:

```
# WhatsApp Bulk Number Verifier - valid numbers with NO public WhatsApp profile
# Saved: 2026-12-31 04:04:46
# Kept: real, dialable numbers (Google libphonenumber) for which the public
#       WhatsApp click-to-chat page showed no profile name.
# Left out: numbers that DO show a public profile, invalid numbers, and
#           numbers that could not be checked at all.
# NOTE: 'no public profile' does not prove the number is on WhatsApp -
#       WhatsApp simply does not publish a name for private accounts.
# Count: 2
#
+971501234567
+971509876543
```

Because `#` lines are ignored when the input box is read, a saved file can be pasted straight back into the app and re-checked later.

> **Be honest about what this list means.** "No public profile" is *not* the same as "on WhatsApp". WhatsApp only publishes a name for accounts that choose to show one (typically Business accounts). A private personal account looks exactly the same as a number that is not registered at all, so the saved file may contain both.

---

## Configuration

All tunable values sit near the top of `main.py`:

- `WHATSAPP_CHAT_URL` — the public click-to-chat endpoint (default `https://api.whatsapp.com/send`)
- `DEFAULT_REGION` — country used for numbers typed without a country code (default `"AE"`, United Arab Emirates)
- `REQUEST_TIMEOUT` — seconds to wait for WhatsApp to answer (default `20`)
- `PAUSE_BETWEEN_REQUESTS` — delay between two numbers (default `0.4` seconds; please do not lower this)
- `RETRY_AFTER_SECONDS` — wait time reported after an HTTP 429 (default `60`)
- `MIN_DIGITS` / `MAX_DIGITS` — local sanity limits (default `7` / `15`, matching E.164)
- `SAVE_DIR` — folder the `.txt` files are written to (default `results/` next to `main.py`, created on first save)
- `SAVEABLE_STATUS` — the only result status that gets saved (default `"no_public_profile"`)
- `AUTO_SAVE_AFTER_RUN` — save automatically when a run finishes (default `True`; set `False` to save only from the button)

---

## Limitations

This project is deliberately honest about what it cannot do:

- **Private personal accounts cannot be detected.** WhatsApp only publishes a name for accounts that expose a public profile, such as Business Accounts. A private personal number will always come back as *valid number, no public profile shown*.
- **A "no profile" result is not proof of absence.** It only means WhatsApp did not publish anything for the number at the time of asking.
- **Online status is never real.** The tool cannot know whether someone is online. The `is_online` flag in the result data simply means *"a public profile exists"*.
- **No official API is used.** The second stage reads a public web page. If WhatsApp changes its markup, Stage 2 may stop finding names. Confirming numbers reliably requires the official **WhatsApp Business Cloud API** with your own Meta token.
- **Rate limits apply.** WhatsApp throttles automated traffic (HTTP 429). Large lists will be slow, and aggressive use may get your IP temporarily blocked — which is one more reason this project stays small and educational.
- **One request per number.** There is no parallelism by design, to stay polite to the server.
- **UAE default region.** A number typed without a country code is interpreted as a UAE number; other countries must include their country code.

---

## Troubleshooting

**Every result says "⚠ Unverified - WhatsApp page unreachable"**
Your internet connection is down, WhatsApp is rate limiting you, or the page markup changed. Check the `Error:` field: `Timeout` means no answer, `429` means slow down, `403`/`404` means the page is no longer where the code expects it.

**Every result says "✗ Invalid number"**
The number is probably missing its country code, or you are entering numbers for a country other than UAE. Change `DEFAULT_REGION` in `main.py`, or type the full international format (`+44…`, `+1…`, `+20…`).

**Nothing happens when I press Validate Numbers**
Check the status line under the buttons — it will say *"Enter at least one phone number first."* if the input box is empty.

**The window does not open / `PyQt5 is not available`**
PyQt5 is missing or your Python has no graphical session. Install it with `pip install PyQt5` and run the app from a desktop terminal, not from a headless session.

**The window freezes while checking**
Each request can take several seconds. The interface stays responsive between numbers, and the **Stop** button is honoured after the number currently in progress.

**`pip install PyQt5` fails**
Try upgrading pip first (`pip install --upgrade pip`), or install PyQt5 from your system package manager.

---

## Project Structure

```
.
├── main.py        # the whole application: validation logic + PyQt5 interface
├── requirements.txt   # requests, PyQt5, phonenumbers
├── README.md      # this file
├── results/       # saved .txt files (created on first save)
│   └── valid_no_public_profile_<date>-<time>.txt
└── docs/
    └── screenshot.png  # screenshot of the application window
```

Inside `main.py` the code is organised in four parts:

- **Utilities** — `sanitize_phone`, `normalize_number`, `number_details`, `clean_error_text`
- **WhatsApp lookup** — `parse_whatsapp_page`, `lookup_whatsapp`, `validate_number`
- **Saving** — `select_saveable`, `build_save_text`, `save_valid_numbers`
- **Interface** — the `WhatsAppBulkVerifier` class and the `main()` entry point

---

## Ethical and Legal Notice

This software is provided **strictly for educational purposes** — to demonstrate how phone number parsing, E.164 normalisation and respectful HTTP requests work in Python.

By using it you agree that:

- You will only check numbers **you are authorised to check**.
- You will **not** use it for bulk data collection, lead generation, marketing, harassment, stalking, doxing or profiling.
- You will **not** use the results to contact people without their consent.
- You accept full responsibility for compliance with **WhatsApp's Terms of Service** and with the data protection and privacy laws that apply to you (for example GDPR, UAE PDPL, CCPA).

This project sends **no messages**, stores **no data**, and contains **no bypass or exploitation** of any WhatsApp security mechanism.

---

## License

This project was created for **academic coursework and educational use only**.

No open-source license file is currently included in this repository, which means **all rights are reserved by the author**. If you intend to publish or redistribute the code, add a `LICENSE` file (for example the MIT License) — and keep the educational-use notice above it.

You are welcome to read the code, learn from it and ask questions about it.

---

## Author and Credits

**Project 182 – Assignment 295 – Semester 3 – 2026**
College of OAG

Built with:

- [PyQt5](https://pypi.org/project/PyQt5/) — desktop interface
- [requests](https://pypi.org/project/requests/) — HTTP client
- [phonenumbers](https://pypi.org/project/phonenumbers/) — port of Google's libphonenumber

---

<div align="center">

**⚠️ EDUCATIONAL USE ONLY — NOT FOR MARKETING, HARVESTING OR UNSOLICITED CONTACT ⚠️**

</div>
