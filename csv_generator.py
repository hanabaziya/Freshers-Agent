import pandas as pd


def create_csv(jobs):

    columns = [
        "Serial No",
        "Company Name",
        "Job Role",
        "Email ID",
        "Experience",
        "Deadline",
        "Phone Number"
    ]

    records = []

    for number, job in enumerate(jobs, start=1):
        phone_number = str(job.get("Phone Number", "")).strip()
        if phone_number:
            phone_number = "'" + phone_number

        records.append({
            "Serial No": number,
            "Company Name": job["Company Name"],
            "Job Role": job["Job Role"],
            "Email ID": job["Email ID"],
            "Experience": job["Experience"],
            "Deadline": job["Deadline"],
            "Phone Number": phone_number
        })

    dataframe = pd.DataFrame(records, columns=columns)

    return dataframe.to_csv(index=False).encode("utf-8-sig")
