# Learnings

Significant problems, their causes, and how they were resolved.

## 1. Most corpus repositories no longer contained documentation

**Date:** 2026-12-28 | **Phase:** 0

- **Issue:** The planned shallow clones would have downloaded almost no documentation. Of the 20 Tier 1 and Tier 2 repositories, 18 held only two to four small Markdown files. The Lambda repository held sample code but no guide.
- **Root cause:** AWS retired its documentation on GitHub in 2023 and deleted the content from the latest commits. A clone would still have succeeded, so the failure would have been silent.
- **First fix:** Located the last commit of each repository that still contained the documentation and pinned the download to it. This worked, but most of the content dated from 2023.
- **Final fix:** Found that the live AWS documentation site publishes a table of contents for each guide and serves every page as Markdown. `scripts/fetch_data.py` now downloads the current guides from there.
- **Outcome:** The first run downloaded all 1,554 pages of the S3 and IAM guides in 40 seconds with no failures. The change also covers services that the repositories lacked and removes the need for an AsciiDoc parser.
- **Lesson:** Check that a data source contains the expected content, not only that it can be downloaded. The live site was first rejected on the untested assumption that it required HTML parsing.
