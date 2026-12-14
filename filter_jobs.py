import re


AI_ROLES = (
    "artificial intelligence",
    "machine learning",
    "data science",
    "data scientist",
    "deep learning",
    "computer vision",
    "natural language processing",
    "nlp",
    "llm",
    "generative ai",
    "data analyst",
    "data engineering",
    "data engineer",
    "prompt engineer",
)

IT_CS_ROLES = (
    "software",
    "developer",
    "programmer",
    "computer",
    "web",
    "database",
    "sql",
    "testing",
    "quality assurance",
    "devops",
    "cloud",
    "cybersecurity",
    "network",
    "system administrator",
    "systems administrator",
    "technical support",
    "it support",
    "help desk",
    "python",
    "java",
    "javascript",
    "typescript",
    "c++",
    "c#",
    "dotnet",
    ".net",
    "react",
    "angular",
    "node",
    "mobile",
    "android",
    "ios",
    "ui/ux",
    "frontend",
    "front end",
    "backend",
    "back end",
)


def check_field(job_role):
    role = str(job_role).lower()

    for keyword in AI_ROLES:
        if keyword in role:
            return "AI"

    if re.search(r"\bai\b", role):
        return "AI"

    if re.search(r"\bit\b", role):
        return "IT/CS"

    if re.search(r"\bqa\b", role):
        return "IT/CS"

    for keyword in IT_CS_ROLES:
        if keyword in role:
            return "IT/CS"

    return "Other"


def is_fresher(job_role, experience):

    role = job_role.lower()
    exp = experience.lower()

    fresher_words = [
        "fresher",
        "freshers",
        "intern",
        "internship",
        "trainee"
    ]

    for word in fresher_words:
        if word in role or word in exp:
            return True

    if "no experience" in exp:
        return True

    if "0 years" in exp or "0-1 years" in exp:
        return True

    return False


def filter_jobs(jobs):

    selected_jobs = []

    for job in jobs:

        field = check_field(job["Job Role"])

        fresher = is_fresher(
            job["Job Role"],
            job["Experience"]
        )

        if field != "Other" and fresher:

            job["Field"] = field
            selected_jobs.append(job)

    return selected_jobs
