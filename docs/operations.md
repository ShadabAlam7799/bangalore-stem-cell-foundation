# Site administration

## Editing and review

Editors can work directly in Git or connect the repository to [Pages CMS](https://pagescms.org/). The repository owner must grant the CMS access before using the hosted editor. Restrict access to this repository, enable multi-factor authentication and require a second reviewer for releases. CMS users do not need D1 access.

1. Edit the matching JSON records under `content/en` and `content/ar` or select the corresponding collection in Pages CMS. Keep the file names, question and section arrays, and ISO dates. The page ID maps to a stable URL in `content/routes.json`.
2. Use plain text. Titles and introductions supply default SEO text. Set `seo_title` or `description` to override it. The image field selects a reviewed asset name. Include a matching translated alt description in `ALTS` in `build.py` when adding images.
3. General detail pages render sections and FAQ entries in order. The homepage, indexes and contact page use curated layouts. Edit their layout and action labels in `templates/`. Keep the first overview sections on About, Travel and International Patients because other templates reference them. The Research and Insights indexes collect their child pages from `build.py`. Add citations in `REFS` and `CITATIONS`.
4. Record approval, attribution and actual publication dates in a release review. Dates currently reflect the draft build date. Confirm translation and content parity, rebuild, run the tests and preview both languages. Merging to main triggers Cloudflare Workers Builds. Check the [patient assistant catalogue](assistant.md) when editing international guidance.
5. To add an article, create matching records in both collections, add a route and an entry under `ARTICLES`, check category filtering and specify a reference set. Update the approved sitemap in the blueprint and verify the sitemap test.

## Handling enquiries

The JSON endpoint accepts explicit consent and bounded contact fields only. It rejects cross-site browser requests, unexpected keys, populated honeypots and oversized messages. The Worker applies a per-IP rate limit of five submissions per minute. There is no file upload or public read endpoint. The site does not send email. Assign a named administrator to monitor new entries and respond through the requested channel.

Inspect production data only from an authorised Cloudflare D1 session. In the D1 console, use a minimal query first.

```sql
SELECT id, received_utc, kind, language, method
FROM enquiries ORDER BY id DESC LIMIT 30;
```

Use the row ID to inspect an individual message in private. Do not paste personal data into tickets, source files or public logs. Use an approved external system for any medical records. Establish a handling procedure for accidental disclosures, identity checks, deletion requests and emergencies before opening the form. Document the retention period and remove expired rows on schedule.

## Recovery

- Git records templates, images and content. Restore a reviewed commit and rebuild to roll back the website. Preserve any newer D1 schema compatibility.
- Enable and verify D1 recovery in the production account. Review [D1 Time Travel](https://developers.cloudflare.com/d1/reference/time-travel/), define the retention window and test recovery with an isolated database. For additional backups use [D1 export](https://developers.cloudflare.com/d1/reference/import-export-data/) to approved encrypted storage with restricted access. Never place database exports in the repository.
- For local test data, stop Uvicorn before copying the database or use SQLite's backup feature.

## Before public launch

- Obtain qualified scientific, clinical, regulatory, Arabic and legal review. Verify all sources, local travel guidance, publication dates, authorship, wording, privacy practices, consent, hosting location and image rights. Confirm the foundation identity, domain and ownership of the draft mark.
- Publish verified leadership profiles, affiliations and corresponding Person data only after individual approval. Add approved contact details, map and official social profiles to the contact page and footer. Do not present illustrative scenes as actual facilities. No foundation trials, outcomes or treatments are advertised.
- Confirm CMS permissions and database responsibilities. Validate a real test submission in the deployment environment. Review security headers, rate limits, HTTPS, keyboard access, zoom, contrast and mobile devices.
- Inventory old URLs and map approved permanent redirects in a Cloudflare `_redirects` file copied to the build root. No historical URL list was supplied. Test redirects before changing DNS.
- Verify the domain in Search Console and submit `/sitemap.xml`. Before enabling visitor statistics, review the bilingual privacy notices, the opt-in controls and the retention period for `visitor_days`. The app does not automatically purge these records. Apply `0003_visitors.sql` before deploying. Verify that declining generates no requests to `/api/visit`. Monitor Worker and D1 usage, since each counted page load adds one request and a database write.
