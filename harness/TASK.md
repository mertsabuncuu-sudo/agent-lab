# Shared benchmark task: the glossary line

Every tool tested hands-on runs the same small job, taken from a pipeline that already runs in production three times a day.

## The job

Input: one marketing term (for example `ROAS`).
Output: one glossary page in Markdown with a definition under 60 words, one worked example with numbers, and three related terms.

## The pipeline to build

1. **Writer** drafts the page.
2. **Checker** compares the draft against the existing pages in `harness/fixtures/` and rejects it if it repeats one of them.
3. **Human gate**: the run pauses and shows the draft. Nothing is published without an approval.
4. **Publisher** writes the file.

## What gets measured

| Measure | How |
|---|---|
| Wall time | start of step 1 to end of step 4, gate time excluded |
| Model calls and tokens | as reported by the tool or the provider |
| Lines of glue code | code written by us to make the pipeline work |
| Recovery | kill the process during step 2, restart: does it resume or start over |
| Gate | can the run pause for a person without custom code |

## Milestones for our own harness

1. Run the job with plain scripts and a scheduler, as the production version does. This is the baseline.
2. Run it with three tools from the lab. Fill the table.
3. Write the smallest harness that matches the best column in each row. Publish it with the numbers.
