import unittest
import requests
from unittest.mock import patch

from bs4 import BeautifulSoup

from agent import _get_next_page_url, parse_jobs, parse_posted_date
from job_details import read_job_details


class ParseJobsTests(unittest.TestCase):
    def test_parse_current_job_card_markup(self):
        soup = BeautifulSoup("""
            <div class="company-area job-area">
                <p class="comp-name">Junior Python Developer</p>
                <p class="job-comp-name">Example Technologies</p>
                <div>Created Date: 09-Dec-2026</div>
                <div>End Date: 31-Dec-2026</div>
                <a class="job-apply" href="/company-jobs/details/1/2">
                    Apply Now
                </a>
            </div>
        """, "html.parser")

        self.assertEqual(parse_jobs(soup), [{
            "Posted Date": "09-Dec-2026",
            "Company Name": "Example Technologies",
            "Job Role": "Junior Python Developer",
            "Deadline": "31-Dec-2026",
            "Job Link": "https://infopark.in/company-jobs/details/1/2"
        }])

    def test_parse_legacy_job_table_markup(self):
        soup = BeautifulSoup("""
            <table><tr>
                <td>09-12-2026</td>
                <td>Python Developer</td>
                <td>Example Technologies</td>
                <td>31-12-2026</td>
                <td><a href="/jobs/2">Details</a></td>
            </tr></table>
        """, "html.parser")

        self.assertEqual(parse_jobs(soup)[0]["Job Role"], "Python Developer")
        self.assertEqual(parse_jobs(soup)[0]["Job Link"],
                         "https://infopark.in/jobs/2")

    def test_follow_pagination_next_link(self):
        soup = BeautifulSoup("""
            <a class="page-link next"
               href="https://infopark.in/companies-job?page=2">Next</a>
        """, "html.parser")

        self.assertEqual(
            _get_next_page_url(soup, "https://infopark.in/companies-job"),
            "https://infopark.in/companies-job?page=2"
        )

    def test_parse_both_portal_date_formats(self):
        self.assertEqual(
            str(parse_posted_date("09-12-2026")),
            "2026-12-09"
        )
        self.assertEqual(
            str(parse_posted_date("09-Dec-2026")),
            "2026-12-09"
        )

    def test_parse_semantic_job_card_with_changed_classes(self):
        soup = BeautifulSoup("""
            <article>
                <h2>Junior Python Developer</h2>
                <p>Example Technologies</p>
                <p>Posted: 2026-12-09</p>
                <a href="/company-jobs/details/1/2">Apply now</a>
            </article>
        """, "html.parser")

        jobs = parse_jobs(soup)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["Job Role"], "Junior Python Developer")
        self.assertEqual(jobs[0]["Company Name"], "Example Technologies")
        self.assertEqual(
            parse_posted_date(jobs[0]["Posted Date"]).isoformat(),
            "2026-12-09"
        )

    def test_parse_jobposting_json_ld(self):
        soup = BeautifulSoup("""
            <script type="application/ld+json">
            {
                "@type": "JobPosting",
                "title": "AI Engineer",
                "datePosted": "2026-12-09T08:30:00+05:30",
                "hiringOrganization": {"name": "Example AI"},
                "url": "https://infopark.in/company-jobs/details/1/2"
            }
            </script>
        """, "html.parser")

        jobs = parse_jobs(soup)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["Job Role"], "AI Engineer")

    def test_reject_external_posting_links(self):
        soup = BeautifulSoup("""
            <div class="company-area job-area">
                <p class="comp-name">Developer</p>
                <p class="job-comp-name">Example</p>
                <div>Created Date: 09-Dec-2026</div>
                <a class="job-apply" href="https://elsewhere.example/job">
                    Apply Now
                </a>
            </div>
        """, "html.parser")

        with self.assertRaises(RuntimeError):
            parse_jobs(soup)

    def test_job_detail_request_errors_are_not_hidden(self):
        with patch("job_details.requests.get", side_effect=requests.Timeout):
            with self.assertRaises(requests.Timeout):
                read_job_details("https://infopark.in/job")


if __name__ == "__main__":
    unittest.main()
