# whatsapp Bulk SMM Social Media for College of OAG
# Project 182 - Assignment 295 - Semester 3 - 2026
#
# How a number is checked (two REAL stages, no fake data):
#
#   Stage 1 - phonenumbers (Google libphonenumber, runs offline)
#             Is this a real, dialable number? Normalises it to E.164 and adds
#             country / carrier / line type.
#
#   Stage 2 - WhatsApp click-to-chat page (https://api.whatsapp.com/send?phone=)
#             This is a real public WhatsApp page. When the number belongs to a
#             WhatsApp account that WhatsApp shows publicly (e.g. a Business
#             Account) the page carries the profile name in its <meta og:title>
#             tag and "Business Account" in <meta name="description">.
#             We read those tags. Nothing is invented.
#
# NOTE: the old code called "https://api.whatsapp.com/v16/contacts" - that URL
# never existed (it answers HTTP 404), which is why every number came back as
# "Unverified (API unavailable)". It has been replaced with the two stages above.
#
# SAVING RESULTS
#   Numbers that are real and dialable but have NO public WhatsApp profile
#   (status 'no_public_profile') can be written to a plain .txt file, one number
#   per line. They are saved when a run finishes and from the "Save to .txt"
#   button. The file goes to the results/ folder next to this script, and the
#   '#' header lines are ignored if the file is pasted back into the input box.


import os
import re
import time
import html as htmllib
from datetime import datetime

import requests
import json
from typing import List, Dict, Tuple
from urllib.parse import urljoin

try:
    import phonenumbers
    from phonenumbers import carrier, geocoder, number_type, PhoneNumberType
    HAVE_PHONENUMBERS = True
except ImportError:  # keep the app usable even if the package is missing
    phonenumbers = None
    HAVE_PHONENUMBERS = False

try:
    from PyQt5.QtCore import Qt
except ImportError:
    from PyQt5.QtGui import Qt

# --- Configuration ---

# Public WhatsApp click-to-chat page (this one really exists)
WHATSAPP_CHAT_URL = "https://api.whatsapp.com/send"

# Numbers typed without a country code are read as UAE numbers (e.g. 50-123-4567)
DEFAULT_REGION = "AE"

REQUEST_TIMEOUT = 20
RETRY_AFTER_SECONDS = 60          # what to tell the user on HTTP 429
PAUSE_BETWEEN_REQUESTS = 0.4      # be polite to whatsapp.com

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Number format handling
PHONE_PATTERN = r'\d{3,4}[-.\s]?\d{2,3}[-.\s]?\d{2,9}'

# A usable number needs at least this many digits (E.164 allows 15 at most)
MIN_DIGITS = 7
MAX_DIGITS = 15

# Where the saved .txt files go (created automatically on first save)
SAVE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# Only results in this state are written to the .txt file:
# a real, dialable number for which WhatsApp shows NO public profile.
SAVEABLE_STATUS = "no_public_profile"

# Write the .txt file automatically when a run finishes (set False to only save
# from the button)
AUTO_SAVE_AFTER_RUN = True

LINE_TYPES = {
    PhoneNumberType.MOBILE: "mobile",
    PhoneNumberType.FIXED_LINE: "landline",
    PhoneNumberType.FIXED_LINE_OR_MOBILE: "mobile/landline",
    PhoneNumberType.TOLL_FREE: "toll-free",
    PhoneNumberType.PREMIUM_RATE: "premium",
    PhoneNumberType.SHARED_COST: "shared cost",
    PhoneNumberType.VOIP: "VoIP",
    PhoneNumberType.PERSONAL_NUMBER: "personal",
    PhoneNumberType.PAGER: "pager",
    PhoneNumberType.UAN: "uan",
    PhoneNumberType.VOICEMAIL: "voicemail",
    PhoneNumberType.UNKNOWN: "unknown",
}

# --- Utility Functions ---


def sanitize_phone(phone: str) -> str:
    """Sanitize phone number, keeping digits and a leading +."""
    cleaned = ''.join(character for character in phone if character.isdigit())
    return '+' + cleaned if phone.strip().startswith('+') else cleaned


def clean_error_text(text: str, limit: int = 120) -> str:
    """Turn a raw (possibly HTML) error body into one short readable line."""
    if not text:
        return ''
    body = str(text).strip()
    if body.lstrip().lower().startswith('<'):
        title = re.search(r'<title[^>]*>(.*?)</title>', body, re.S | re.I)
        if title:
            body = 'HTTP page: ' + title.group(1)
        else:
            body = re.sub(r'<[^>]+>', ' ', body)
    body = ' '.join(body.split())
    if len(body) > limit:
        body = body[:limit].rstrip() + '...'
    return body


def looks_like_a_number(phone: str) -> Tuple[bool, str]:
    """Cheap local sanity check so obviously bad input never hits the network."""
    digits = sanitize_phone(phone).lstrip('+')
    if not digits:
        return False, 'No digits found'
    if len(digits) < MIN_DIGITS:
        return False, f'Too short - only {len(digits)} digit(s)'
    if len(digits) > MAX_DIGITS:
        return False, f'Too long - {len(digits)} digits (max {MAX_DIGITS})'
    return True, ''


def normalize_number(phone: str) -> Tuple[str, str]:
    """
    Stage 1. Turn whatever the user typed into a real E.164 number.

    Returns (e164, error_message). e164 is '' when the number is not real.
    """
    raw = (phone or '').strip()
    if not raw:
        return '', 'Empty input'

    if not HAVE_PHONENUMBERS:
        ok, reason = looks_like_a_number(raw)
        if not ok:
            return '', reason
        return sanitize_phone(raw), ''

    try:
        parsed = phonenumbers.parse(raw, DEFAULT_REGION)
    except phonenumbers.NumberParseException as exc:
        return '', str(exc)

    if not phonenumbers.is_possible_number(parsed):
        return '', 'Not a possible phone number'
    if not phonenumbers.is_valid_number(parsed):
        return '', 'Not a valid phone number for that country'

    return phonenumbers.format_number(
        parsed, phonenumbers.PhoneNumberFormat.E164), ''


def number_details(e164: str) -> Dict[str, str]:
    """Country / carrier / line type for an E.164 number (offline, real data)."""
    details = {'region': '', 'carrier': '', 'line_type': ''}
    if not HAVE_PHONENUMBERS or not e164:
        return details
    try:
        parsed = phonenumbers.parse(e164, None)
    except phonenumbers.NumberParseException:
        return details
    details['region'] = geocoder.description_for_number(parsed, 'en') or ''
    details['carrier'] = carrier.name_for_number(parsed, 'en') or ''
    details['line_type'] = LINE_TYPES.get(number_type(parsed), 'unknown')
    return details


def parse_whatsapp_page(page_html: str) -> Dict[str, str]:
    """
    Stage 2 helper. Pull the public profile info out of the click-to-chat page.

    WhatsApp puts the display name in <meta property="og:title"> and the account
    kind in <meta name="description">. When it does not know the number those
    tags just hold the generic site title "Share on WhatsApp".
    """
    info = {'name': '', 'account_type': '', 'headline': ''}

    og_title = re.search(r'<meta\s+property="og:title"\s+content="([^"]*)"', page_html, re.I)
    if og_title:
        value = htmllib.unescape(og_title.group(1)).strip()
        if value and value.lower() != 'share on whatsapp':
            info['name'] = value

    description = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', page_html, re.I)
    if description:
        value = htmllib.unescape(description.group(1)).strip()
        if value and value.lower() == 'business account':
            info['account_type'] = 'Business Account'
            if not info['name']:
                info['name'] = 'Business Account'

    headline = re.search(r'<h3[^>]*>(.*?)</h3>', page_html, re.S | re.I)
    if headline:
        info['headline'] = ' '.join(
            htmllib.unescape(re.sub(r'<[^>]+>', ' ', headline.group(1))).split())

    return info


def lookup_whatsapp(e164: str) -> Dict:
    """
    Stage 2. Ask whatsapp.com's public click-to-chat page about this number.

    Returns a dict with either:
        {'ok': True,  'name': ..., 'account_type': ...}
    or
        {'ok': False, 'error': ..., 'status_code': ..., 'retry_after': ...,
         'api_unavailable': True}
    """
    digits = (e164 or '').lstrip('+')

    try:
        response = requests.get(
            WHATSAPP_CHAT_URL,
            params={'phone': digits},
            headers=BROWSER_HEADERS,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True,
        )
    except requests.exceptions.Timeout:
        return {'ok': False, 'error': 'Timeout - WhatsApp did not answer',
                'status_code': 0, 'api_unavailable': True}
    except requests.exceptions.ConnectionError:
        return {'ok': False, 'error': 'Connection error - no internet?',
                'status_code': 0, 'api_unavailable': True}
    except requests.exceptions.RequestException as exc:
        return {'ok': False, 'error': clean_error_text(str(exc)),
                'status_code': 0, 'api_unavailable': True}

    if response.status_code == 429:
        return {'ok': False, 'error': 'Rate limited by WhatsApp - slow down',
                'status_code': 429, 'retry_after': RETRY_AFTER_SECONDS,
                'api_unavailable': True}

    if response.status_code != 200:
        return {'ok': False,
                'error': clean_error_text(response.text) or f'HTTP {response.status_code}',
                'status_code': response.status_code, 'api_unavailable': True}

    page = parse_whatsapp_page(response.text or '')
    return {'ok': True, 'name': page['name'], 'account_type': page['account_type'],
            'headline': page['headline']}


def validate_number(phone: str) -> Tuple[bool, Dict]:
    """
    Check one phone number.

    Returns:
        tuple: (is_valid, result_dict)
            is_valid      - True only when WhatsApp actually showed a profile
            result_dict   - everything the UI needs
    """
    result = {
        'phone': sanitize_phone(phone) or (phone or '').strip(),
        'is_valid': False,
        'is_online': False,
        'contact_name': '',
        'account_type': '',
        'region': '',
        'carrier': '',
        'line_type': '',
        'raw_data': {},
        'status': 'invalid_number',
    }

    # --- Stage 1: is it a real number at all? -------------------------------
    e164, error = normalize_number(phone)
    if not e164:
        result['raw_data'] = {'error': error or 'Not a valid phone number'}
        return False, result

    result['phone'] = e164
    result.update(number_details(e164))

    # --- Stage 2: does WhatsApp show a profile for it? ---------------------
    lookup = lookup_whatsapp(e164)

    if not lookup.get('ok'):
        result['status'] = 'api_error'
        result['status_code'] = lookup.get('status_code', 0)
        result['raw_data'] = {'error': lookup.get('error', 'Unknown error')}
        if lookup.get('retry_after'):
            result['retry_after'] = lookup['retry_after']
        if lookup.get('api_unavailable'):
            result['api_unavailable'] = True
        return False, result

    if lookup.get('name'):
        result['is_valid'] = True
        result['is_online'] = True
        result['contact_name'] = lookup['name']
        result['account_type'] = lookup.get('account_type', '')
        result['status'] = 'on_whatsapp'
        result['raw_data'] = {}
        return True, result

    # Real, dialable number - WhatsApp just does not publish a profile for it.
    result['status'] = 'no_public_profile'
    result['raw_data'] = {'error': 'Real number, but WhatsApp shows no public profile'}
    return False, result


# --- Saving results ---


def select_saveable(results: List[Dict]) -> List[Dict]:
    """
    Keep only the numbers worth saving: a real, dialable number for which
    WhatsApp publishes NO public profile.

    Numbers that already show a public profile ('on_whatsapp') are left out,
    and so are invalid numbers and numbers whose lookup failed.
    """
    return [r for r in results
            if r.get("status") == SAVEABLE_STATUS and r.get("phone")]


def build_save_text(rows: List[Dict], when: str = "") -> str:
    """Build the contents of the .txt file: a '#' header then one number a line."""
    when = when or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# WhatsApp Bulk Number Verifier - valid numbers with NO public WhatsApp profile",
        "# Saved: %s" % when,
        "# Kept: real, dialable numbers (Google libphonenumber) for which the public",
        "#       WhatsApp click-to-chat page showed no profile name.",
        "# Left out: numbers that DO show a public profile, invalid numbers, and",
        "#           numbers that could not be checked at all.",
        "# NOTE: 'no public profile' does not prove the number is on WhatsApp -",
        "#       WhatsApp simply does not publish a name for private accounts.",
        "# Count: %d" % len(rows),
        "#",
    ]
    lines += [r.get("phone", "") for r in rows]
    return "\n".join(lines) + "\n"


def save_valid_numbers(results: List[Dict], path: str = "") -> Dict:
    """
    Write the saveable numbers to a .txt file, one number per line.

    Returns {'ok': True, 'path': ..., 'count': ...}
    or      {'ok': False, 'error': ..., 'path': ..., 'count': 0}
    """
    rows = select_saveable(results)
    if not rows:
        return {"ok": False, "count": 0, "path": "",
                "error": "no valid numbers without a public profile to save"}

    if not path:
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
        except OSError as exc:
            return {"ok": False, "count": 0, "path": "",
                    "error": "could not create %s: %s" % (SAVE_DIR, exc)}
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.join(SAVE_DIR, "valid_no_public_profile_%s.txt" % stamp)
        # never overwrite an earlier save made in the same second
        counter = 2
        while os.path.exists(path):
            path = os.path.join(
                SAVE_DIR, "valid_no_public_profile_%s-%d.txt" % (stamp, counter))
            counter += 1

    try:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(build_save_text(rows))
    except OSError as exc:
        return {"ok": False, "count": 0, "path": path,
                "error": "could not write %s: %s" % (path, exc)}

    return {"ok": True, "count": len(rows), "path": path, "error": ""}


# --- PyQt5 UI ---


class WhatsAppBulkVerifier:
    """Main class for the WhatsApp bulk number verifier."""

    STATUS_LABELS = {
        'on_whatsapp': '✓ On WhatsApp',
        'no_public_profile': '• Valid number - no WhatsApp profile shown',
        'invalid_number': '✗ Invalid number',
        'api_error': '⚠ Unverified - WhatsApp page unreachable',
    }

    def __init__(self):
        self.results = []
        self.is_validating = False
        self.stop_requested = False
        self.window = None
        self.last_save_path = ""

    @staticmethod
    def parse_results(data_list: List[Dict]) -> List[str]:
        """Convert result dictionaries to strings for display."""
        parsed = []
        for item in data_list:
            status = item.get('status')
            if status not in WhatsAppBulkVerifier.STATUS_LABELS:
                if item.get('is_valid'):
                    status = 'on_whatsapp'
                elif item.get('api_unavailable'):
                    status = 'api_error'
                else:
                    status = 'invalid_number'
            label = WhatsAppBulkVerifier.STATUS_LABELS[status]

            name = item.get('contact_name') or 'N/A'
            account = item.get('account_type') or 'N/A'
            carrier_name = item.get('carrier') or 'N/A'
            raw_data = item.get('raw_data', {})
            parsed.append(
                f"[{label}] {item.get('phone', '?')} | Name: {name} | "
                f"Account: {account} | Carrier: {carrier_name} | "
                f"Error: {raw_data.get('error', 'None')} | "
                f"Retry After: {item.get('retry_after', 0)}s\n"
            )
        return parsed

    def set_status(self, message: str):
        """Write a one-line status under the buttons (safe if not built yet)."""
        if hasattr(self, 'status_label'):
            self.status_label.setText(message)
        else:
            print(message)

    def clear_results(self):
        """Clear all results."""
        self.results = []
        self.stop_requested = False
        if hasattr(self, 'results_display'):
            self.results_display.clear()
        if hasattr(self, 'status_label'):
            self.status_label.setText("Ready.")

    def add_result(self, result_dict: Dict):
        """Add a validation result to the list."""
        self.results.append(result_dict)

    def show_all_results(self):
        """Display all results in the text area."""
        if not hasattr(self, 'results_display'):
            print(''.join(self.parse_results(self.results)))
            return
        self.results_display.setPlainText(''.join(self.parse_results(self.results)))

    def on_save_click(self):
        """Save only the valid numbers with no public WhatsApp profile to a .txt."""
        saved = save_valid_numbers(self.results)
        if not saved["ok"]:
            self.set_status("Nothing saved - %s." % saved["error"])
            return
        self.last_save_path = saved["path"]
        self.set_status("Saved %d number(s) to %s" % (saved["count"], saved["path"]))

    def stop_validation(self):
        """Ask the running validation loop to stop after the current number."""
        if self.is_validating:
            self.stop_requested = True
            self.set_status("Stopping after the current number...")

    @staticmethod
    def on_show():
        """Called when the window is shown."""
        pass

    @staticmethod
    def on_hide():
        """Called when the window is hidden."""
        pass

    def show_main_window(self, title: str = "WhatsApp Bulk Number Verifier"):
        """Open the main PyQt5 window with controls."""
        try:
            from PyQt5 import QtWidgets
            from PyQt5.QtWidgets import QApplication
        except ImportError:
            print("PyQt5 is not available - using basic text console")
            return

        app = QApplication.instance() or QApplication([])
        window = QtWidgets.QDialog()
        self.window = window
        window.setWindowTitle(title)
        window.setMinimumWidth(540)
        window.setMinimumHeight(300)

        input_layout = QtWidgets.QVBoxLayout()
        label1 = QtWidgets.QLabel("Enter Phone Numbers (one per line):")
        label2 = QtWidgets.QLabel("Format: Country code, area code, or international format")

        self.input_widget = QtWidgets.QTextEdit()
        self.input_widget.setMaximumHeight(100)
        self.input_widget.setPlaceholderText(
            "Enter phone numbers here...\nSupports: +971501234567, 50-123-4567, etc."
        )

        input_layout.addWidget(label1)
        input_layout.addWidget(label2)
        input_layout.addWidget(self.input_widget)

        button_layout = QtWidgets.QHBoxLayout()
        validate_btn = QtWidgets.QPushButton("Validate Numbers")
        validate_btn.setFixedWidth(120)
        validate_btn.clicked.connect(self.on_validate_click)

        clear_btn = QtWidgets.QPushButton("Clear Results")
        clear_btn.setFixedWidth(100)
        clear_btn.clicked.connect(self.clear_results)

        save_btn = QtWidgets.QPushButton("Save to .txt")
        save_btn.setFixedWidth(110)
        save_btn.setToolTip(
            "Save only the valid numbers that have no public WhatsApp profile")
        save_btn.clicked.connect(self.on_save_click)

        stop_btn = QtWidgets.QPushButton("Stop")
        stop_btn.setFixedWidth(80)
        stop_btn.setStyleSheet("""
            QPushButton {
                color: white;
                background-color: #c0392b;
                font-weight: bold;
            }
        """)
        stop_btn.clicked.connect(self.stop_validation)

        button_layout.addStretch()
        button_layout.addWidget(validate_btn)
        button_layout.addWidget(clear_btn)
        button_layout.addWidget(save_btn)
        button_layout.addWidget(stop_btn)
        button_layout.addStretch()
        input_layout.addLayout(button_layout)

        self.status_label = QtWidgets.QLabel("Ready.")
        input_layout.addWidget(self.status_label)

        results_label = QtWidgets.QLabel("Validation Results:")
        self.results_display = QtWidgets.QTextEdit()
        self.results_display.setMaximumHeight(200)
        self.results_display.setReadOnly(True)

        input_layout.addWidget(results_label)
        input_layout.addWidget(self.results_display)

        window.setLayout(input_layout)
        window.show()
        app.exec_()

    def on_validate_click(self):
        """Validate each phone number entered in the text area."""
        if self.is_validating:
            return

        from PyQt5.QtWidgets import QApplication

        numbers = [
            line.strip()
            for line in self.input_widget.toPlainText().splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

        if not numbers:
            self.set_status("Enter at least one phone number first.")
            return

        self.is_validating = True
        self.stop_requested = False
        self.results = []

        total = len(numbers)
        api_down = False
        stopped_early = False

        try:
            for index, phone in enumerate(numbers, start=1):
                if self.stop_requested:
                    stopped_early = True
                    break

                self.set_status(f"Checking {index} of {total}: {phone}")
                # keep the window alive so the Stop button can actually be clicked
                QApplication.processEvents()

                is_valid, result = validate_number(phone)
                result['is_valid'] = is_valid
                if result.get('api_unavailable'):
                    api_down = True
                self.add_result(result)
                self.show_all_results()
                QApplication.processEvents()

                if index < total and not self.stop_requested:
                    time.sleep(PAUSE_BETWEEN_REQUESTS)

        finally:
            self.is_validating = False
            self.stop_requested = False

        checked = len(self.results)
        on_wa = sum(1 for r in self.results if r.get('status') == 'on_whatsapp')
        valid_only = sum(1 for r in self.results if r.get('status') == 'no_public_profile')
        invalid = sum(1 for r in self.results if r.get('status') == 'invalid_number')
        errors = sum(1 for r in self.results if r.get('status') == 'api_error')

        saved_note = ""
        if AUTO_SAVE_AFTER_RUN:
            saved = save_valid_numbers(self.results)
            if saved["ok"]:
                self.last_save_path = saved["path"]
                saved_note = (" Saved %d number(s) to %s"
                              % (saved["count"], saved["path"]))

        if stopped_early:
            message = f"Stopped. Checked {checked} of {total} number(s)."
        elif api_down and not on_wa and not valid_only:
            message = (
                f"Checked {checked} of {total} - could not reach the WhatsApp page, "
                f"so nothing could be confirmed."
            )
        else:
            summary = (f"Done. {on_wa} on WhatsApp, {valid_only} valid but no profile, "
                       f"{invalid} invalid")
            if errors:
                summary += f", {errors} could not be checked"
            message = summary + f" - {checked} checked."

        self.set_status(message + saved_note)


# --- Main Execution ---

def main():
    """Main entry point."""
    verifier = WhatsAppBulkVerifier()
    verifier.show_main_window("WhatsApp Bulk Number Verifier")


if __name__ == "__main__":
    main()
