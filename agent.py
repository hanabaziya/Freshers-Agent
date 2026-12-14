import json
import re
from datetime import datetime
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

PORTAL_URL = "https://infopark.in/companies-job"
HEADERS = {"User-Agent": "Mozilla/5.0"}

DATE_PATTERN = (
    r"(?:\d{4}-\d{1,2}-\d{1,2}"
    r"|\d{1,2}[-/][A-Za-z]{3}[-/]\d{4}"
    r"|\d{1,2}[-/]\d{1,2}[-/]\d{4})"
)


def get_page(url):
    response = requests.get(url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def _normalise_job(role, company, posted_date, deadline, link):
    role = str(role or "").strip()
    company = str(company or "").strip()
    posted_date = str(posted_date or "").strip()
    deadline = str(deadline or "").strip()
    job_url = urljoin(PORTAL_URL, str(link or "").strip())
    parsed_url = urlparse(job_url)

    if not role or not company or not posted_date:
        return None

    if (
        parsed_url.scheme != "https"
        or not (
            parsed_url.hostname == "infopark.in"
            or (parsed_url.hostname or "").endswith(".infopark.in")
        )
    ):
        return None

    return {
        "Posted Date": posted_date,
        "Company Name": company,
        "Job Role": role,
        "Deadline": deadline,
        "Job Link": job_url
    }


def _text_for_selectors(element, selectors):
    for selector in selectors:
        match = element.select_one(selector)
        if match:
            value = match.get("content") or match.get("datetime")
            return value or match.get_text(" ", strip=True)
    return ""


def _labelled_date(text, labels):
    label_pattern = "|".join(labels)
    match = re.search(
        rf"(?:{label_pattern})\s*[:\-]\s*({DATE_PATTERN})",
        text,
        re.IGNORECASE
    )
    return match.group(1) if match else ""


def _job_from_card(card):
    role = _text_for_selectors(card, (
        ".comp-name",
        "[itemprop='title']",
        "[class*='job-title']",
        "h1", "h2", "h3", "h4", "h5", "h6"
    ))
    company = _text_for_selectors(card, (
        ".job-comp-name",
        "[itemprop='hiringOrganization'] [itemprop='name']",
        "[itemprop='hiringOrganization']",
        "[class*='company-name']"
    ))
    details_link = card.select_one("a.job-apply[href]")
    if details_link is None:
        action_links = _job_action_links(card)
        details_link = action_links[0] if action_links else None

    paragraphs = [
        item.get_text(" ", strip=True)
        for item in card.find_all(["p", "h1", "h2", "h3", "h4", "h5", "h6"])
        if item.get_text(" ", strip=True)
    ]
    if not role and paragraphs:
        role = paragraphs[0]
    if not company and len(paragraphs) > 1:
        company = paragraphs[1]

    posted_date = _text_for_selectors(card, (
        "[itemprop='datePosted']",
        "time[datetime]"
    ))
    if not posted_date:
        posted_date = _labelled_date(
            card.get_text(" ", strip=True),
            ("Created\\s+Date", "Posted\\s+Date", "Date\\s+Posted", "Posted")
        )

    deadline = _text_for_selectors(card, (
        "[itemprop='validThrough']",
        "[class*='deadline']"
    ))
    if not deadline:
        deadline = _labelled_date(
            card.get_text(" ", strip=True),
            ("End\\s+Date", "Deadline", "Valid\\s+Through")
        )

    return _normalise_job(
        role,
        company,
        posted_date,
        deadline,
        details_link.get("href") if details_link else ""
    )


def _job_action_links(element):
    action_labels = (
        "apply now", "apply", "details", "view job", "view details",
        "read more"
    )
    matches = []
    for link in element.find_all("a", href=True):
        label = link.get_text(" ", strip=True).lower()
        path = urlparse(urljoin(PORTAL_URL, link["href"])).path.lower()
        if any(action in label for action in action_labels) or (
            "/company-jobs/" in path or "/jobs/" in path
        ):
            matches.append(link)
    return matches


def _jobs_from_json_ld(soup):
    def job_postings(value):
        if isinstance(value, list):
            for item in value:
                yield from job_postings(item)
        elif isinstance(value, dict):
            job_type = value.get("@type", [])
            if isinstance(job_type, str):
                job_type = [job_type]
            if "JobPosting" in job_type:
                yield value
            for key, child in value.items():
                if key not in ("@context", "@type"):
                    yield from job_postings(child)

    jobs = []
    for script in soup.select("script[type='application/ld+json']"):
        try:
            data = json.loads(script.string or script.get_text())
        except json.JSONDecodeError:
            continue

        for posting in job_postings(data):
            organization = posting.get("hiringOrganization", {})
            if isinstance(organization, dict):
                company = organization.get("name", "")
            else:
                company = organization

            link = posting.get("url") or posting.get("@id", "")
            if isinstance(link, dict):
                link = link.get("@id", "")

            job = _normalise_job(
                posting.get("title") or posting.get("name"),
                company,
                posting.get("datePosted"),
                posting.get("validThrough"),
                link
            )
            if job:
                jobs.append(job)

    return jobs


def _jobs_from_table(soup):
    jobs = []
    for row in soup.find_all("tr"):
        columns = row.find_all("td")
        if len(columns) < 4:
            continue

        link = next(
            (
                anchor for anchor in row.find_all("a", href=True)
                if "detail" in anchor.get_text(" ", strip=True).lower()
            ),
            None
        )
        if not link:
            continue

        job = _normalise_job(
            columns[1].get_text(" ", strip=True),
            columns[2].get_text(" ", strip=True),
            columns[0].get_text(" ", strip=True),
            columns[3].get_text(" ", strip=True),
            link["href"]
        )
        if job:
            jobs.append(job)
    return jobs


def _jobs_from_semantic_links(soup):
    jobs = []
    seen_links = set()

    for link in _job_action_links(soup):
        url = urljoin(PORTAL_URL, link["href"])
        if url in seen_links:
            continue
        seen_links.add(url)

        for card in link.parents:
            if card.name in ("body", "html", "[document]"):
                break

            if not _labelled_date(
                card.get_text(" ", strip=True),
                ("Created\\s+Date", "Posted\\s+Date", "Date\\s+Posted", "Posted")
            ) and not card.select_one("[itemprop='datePosted'], time[datetime]"):
                continue

            card_links = _job_action_links(card)
            if len(card_links) != 1:
                continue

            job = _job_from_card(card)
            if job:
                jobs.append(job)
                break

    return jobs


def parse_jobs(soup):
    structured_jobs = _jobs_from_json_ld(soup)
    cards = soup.select(".company-area.job-area")
    if cards:
        jobs = [job for card in cards if (job := _job_from_card(card))]
        if len(jobs) == len(cards):
            return _deduplicate_jobs(jobs)

        semantic_jobs = _jobs_from_semantic_links(soup)
        if len(semantic_jobs) >= len(cards):
            return _deduplicate_jobs(semantic_jobs)
        if len(structured_jobs) >= len(cards):
            return _deduplicate_jobs(structured_jobs)
        raise RuntimeError(
            "InfoPark job cards were found, but some could not be parsed. "
            "The listing layout may have changed."
        )

    table_jobs = _jobs_from_table(soup)
    if table_jobs:
        return _deduplicate_jobs(table_jobs)

    if structured_jobs:
        return _deduplicate_jobs(structured_jobs)

    return _deduplicate_jobs(_jobs_from_semantic_links(soup))


def _deduplicate_jobs(jobs):
    unique_jobs = {}
    for job in jobs:
        unique_jobs[job["Job Link"]] = job
    return list(unique_jobs.values())


def _page_number(url):
    parsed_url = urlparse(url)
    query = parse_qs(parsed_url.query)
    for key in ("page", "p"):
        page = query.get(key, [""])[0]
        if page.isdigit():
            return int(page)

    path_match = re.search(r"/(?:page/)?(\d+)/?$", parsed_url.path)
    return int(path_match.group(1)) if path_match else None


def _is_portal_url(url):
    host = urlparse(url).hostname or ""
    return host == "infopark.in" or host.endswith(".infopark.in")


def _get_next_page_url(soup, current_url):
    current_page = _page_number(current_url) or 1
    for link in soup.find_all(["a", "link"], href=True):
        rel = link.get("rel", [])
        if isinstance(rel, str):
            rel = rel.split()
        label = " ".join((
            link.get_text(" ", strip=True),
            link.get("aria-label", ""),
            link.get("title", ""),
            " ".join(link.get("class", []))
        )).lower()
        if "next" not in label and "next" not in rel:
            continue

        next_url = urljoin(current_url, link["href"])
        next_page = _page_number(next_url)
        if (
            _is_portal_url(next_url)
            and next_url != current_url
            and (next_page is None or next_page > current_page)
        ):
            return next_url

    page_urls = []
    for link in soup.find_all("a", href=True):
        page_url = urljoin(current_url, link["href"])
        if (
            _is_portal_url(page_url)
            and "/companies-job" in urlparse(page_url).path
        ):
            page = _page_number(page_url)
            if page is not None and page > current_page:
                page_urls.append((page, page_url))

    return min(page_urls, default=(None, None))[1]


def parse_posted_date(value):
    value = str(value).strip()
    if "T" in value:
        value = value.split("T", 1)[0]

    for date_format in (
        "%d-%m-%Y",
        "%d-%b-%Y",
        "%d/%m/%Y",
        "%Y-%m-%d"
    ):
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    raise ValueError("Unrecognized posted date: " + value)


def collect_jobs():
    jobs = []
    page_url = PORTAL_URL
    visited_urls = set()

    while page_url:
        if page_url in visited_urls:
            raise RuntimeError("The InfoPark pagination loop repeated a page.")
        visited_urls.add(page_url)

        soup = get_page(page_url)
        page_jobs = parse_jobs(soup)
        if not page_jobs:
            raise RuntimeError(
                "No supported job listings were found on an InfoPark page. "
                "The page layout may have changed or the listing is empty."
            )

        jobs.extend(page_jobs)
        print("Page completed:", _page_number(page_url) or "unknown")
        page_url = _get_next_page_url(soup, page_url)

    if not jobs:
        raise RuntimeError("No jobs were collected from InfoPark.")

    return _deduplicate_jobs(jobs)


if __name__ == "__main__":
    results = collect_jobs()
    print("Total jobs collected:", len(results))
