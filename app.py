import streamlit as st
import pandas as pd
import time
import requests

from datetime import date, timedelta

from agent import collect_jobs, parse_posted_date
from job_details import read_job_details
from filter_jobs import filter_jobs
from csv_generator import create_csv
from database import create_database, save_job


st.set_page_config(
    page_title="Freshers Job Tracker",
    page_icon="💼",
    layout="wide"
)

create_database()

st.title("💼 Freshers Job Tracker")
st.write("InfoPark Job Notification Dashboard")

st.divider()

st.subheader("Select Notification Date Range")

today = date.today()

start_date = st.date_input(
    "From Date",
    value=today - timedelta(days=30)
)

end_date = st.date_input(
    "To Date",
    value=today
)

if start_date > end_date:
    st.error("Start date must be before end date.")

else:

    st.info(
        "Only jobs posted within the selected dates "
        "will be processed."
    )

    if st.button("🚀 Collect Freshers Jobs", type="primary"):

        with st.spinner("Collecting jobs from InfoPark..."):

            try:
                jobs = collect_jobs()
            except (requests.RequestException, RuntimeError) as error:
                st.error(f"Job collection failed: {error}")
                st.stop()

            st.write("Total jobs found:", len(jobs))

            selected_dates = []
            unparsed_dates = 0

            for job in jobs:

                try:
                    posted = parse_posted_date(job["Posted Date"])

                    if start_date <= posted <= end_date:
                        selected_dates.append(job)

                except ValueError:
                    unparsed_dates += 1

            if unparsed_dates:
                st.warning(
                    f"{unparsed_dates} job dates were not recognized and "
                    "were excluded. The portal may have changed its date format."
                )

            st.write(
                "Jobs within selected date range:",
                len(selected_dates)
            )

            detailed_jobs = []
            detail_errors = []

            progress = st.progress(0)

            for number, job in enumerate(selected_dates, start=1):
                try:
                    details = read_job_details(job["Job Link"])
                except requests.RequestException as error:
                    detail_errors.append((job["Job Role"], str(error)))
                else:
                    job.update(details)
                    detailed_jobs.append(job)

                progress.progress(number / len(selected_dates))
                time.sleep(0.3)

            if detail_errors:
                st.warning(
                    f"Details could not be loaded for {len(detail_errors)} "
                    "jobs; those listings were excluded from matching."
                )
                with st.expander("Show jobs with detail errors"):
                    for role, error in detail_errors:
                        st.write(f"{role}: {error}")

            # Filter fresher IT, CS and AI jobs
            final_jobs = filter_jobs(detailed_jobs)

            for job in final_jobs:
                save_job(job)

            st.session_state["final_jobs"] = final_jobs

            st.success("Job collection completed!")

    if "final_jobs" in st.session_state:

        final_jobs = st.session_state["final_jobs"]

        st.divider()

        st.subheader("Collection Results")

        col1, col2, col3 = st.columns(3)

        col1.metric("Matching Jobs", len(final_jobs))

        col2.metric(
            "Companies",
            len(set(job["Company Name"] for job in final_jobs))
        )

        col3.metric(
            "IT / CS / AI Jobs",
            len(final_jobs)
        )

        if final_jobs:
            st.subheader("Freshers Job Notifications")

            dataframe = pd.DataFrame(final_jobs)
            st.dataframe(
                dataframe[
                    [
                        "Posted Date",
                        "Company Name",
                        "Job Role",
                        "Experience",
                        "Deadline",
                        "Email ID",
                        "Phone Number"
                    ]
                ],
                hide_index=True,
                alt="Freshers IT, CS and AI job notifications"
            )

            csv_data = create_csv(final_jobs)

            st.download_button(
                label="⬇️ Download CSV File",
                data=csv_data,
                file_name="InfoPark_Freshers_Jobs.csv",
                mime="text/csv",
                width="stretch"
            )

        else:
            st.warning("No matching fresher jobs found.")
