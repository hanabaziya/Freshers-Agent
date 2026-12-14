import requests
from bs4 import BeautifulSoup
import re

headers = {
    "User-Agent": "Mozilla/5.0"
}


def read_job_details(url):
    details = {
        "Experience": "Not mentioned",
        "Email ID": "",
        "Phone Number": ""
    }

    response = requests.get(
        url, headers=headers, timeout=20
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    page_text = soup.get_text(" ", strip=True)

    emails = re.findall(
        r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}',
        page_text
    )

    phones = re.findall(
        r'(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)',
        page_text
    )

    details["Email ID"] = "; ".join(sorted(set(emails)))
    normalized_phones = {
        _normalize_phone_number(phone) for phone in phones
    }
    details["Phone Number"] = "; ".join(sorted(normalized_phones))

    experience_words = [
        "fresher",
        "freshers",
        "no experience",
        "0 years",
        "0-1 years",
        "0-2 years",
        "internship",
        "intern",
        "trainee"
    ]

    for word in experience_words:
        if word in page_text.lower():
            details["Experience"] = word.title()
            break

    if details["Experience"] == "Not mentioned":
        if "years of experience" in page_text.lower():
            details["Experience"] = "Experience required"

    return details


def _normalize_phone_number(phone):
    digits = re.sub(r"\D", "", phone)

    if len(digits) == 10:
        return "+91" + digits

    if len(digits) == 12 and digits.startswith("91"):
        return "+" + digits

    return phone
