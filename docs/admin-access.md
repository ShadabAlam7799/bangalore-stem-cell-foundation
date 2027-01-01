# BSCF dashboard setup

Open `/admin` on the primary HTTPS hostname after setup. The dashboard has one approved administrator. Public pages, chat and the enquiry form remain public. No dashboard link appears in the site navigation.

## Configure Zero Trust Free

1. In the Cloudflare account serving the website, choose Zero Trust Free and create a team. Record the full team domain ending in `.cloudflareaccess.com`.
2. Open **Zero Trust → Access controls → Applications → Create new application → Self-hosted and private**. Name the application **BSCF Admin**. Set the session duration to eight hours and keep the default RS256 signing algorithm.
3. In that **same application**, select **Add public hostname** twice. Copy the production `workers.dev` hostname from Workers & Pages and replace `<account>` below with the account subdomain. If the hostname is missing from the dropdown, choose **Switch to custom input**. Use [hostname and path protection](https://developers.cloudflare.com/workers/configuration/cloudflare-access/) to keep the public website available. Avoid Worker-wide protection and blank paths, which would cover public pages. A trailing wildcard alone misses the parent path.

   | Hostname | Path |
   | --- | --- |
   | bangalore-stem-cell-foundation.<account>.workers.dev | admin |
   | bangalore-stem-cell-foundation.<account>.workers.dev | api/admin |

4. Create an **Allow** policy. Under **Include → Emails**, enter only the approved administrator's exact address. Check for broader policies, Bypass rules and public overrides. Use Google if configured, or one-time PIN with a separate second factor. Require MFA through Access or the identity provider and verify it on a new sign-in. Email PIN alone is insufficient. Check that the policy duration does not override the intended eight hours.
5. Save and copy the application audience (AUD) tag from the application's details. The application ID is different. Record the account recovery procedure before relying on the new login.

See Cloudflare's [application setup](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/), [path matching](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/app-paths/), [token validation](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/) and [session management](https://developers.cloudflare.com/cloudflare-one/access-controls/access-settings/session-management/) guides.

## Configure the Worker and D1

In **Workers & Pages → bangalore-stem-cell-foundation → Settings → Variables and Secrets**, add these four bindings as **Secrets** to the production Worker so Wrangler deployments preserve them. Do not paste tokens or passwords into source files.

| Name | Value |
| --- | --- |
| `ADMIN_HOST` | Primary lowercase website hostname only, without a scheme, port or path |
| `ACCESS_TEAM_DOMAIN` | Full lowercase team domain, such as `example.cloudflareaccess.com`, without https:// |
| `ACCESS_AUD` | AUD tag of the one Access application covering both paths |
| `ADMIN_EMAIL` | Same single email address as the Allow policy |

Set `ADMIN_HOST` to the same production `workers.dev` hostname used above. The Worker rejects missing configuration, any other hostname, invalid or expired signatures, other audiences and other users. Disable unused preview endpoints in the Worker settings and exclude both admin paths from any custom caching rules.

The [local development server](../README.md#run-locally) grants a local administrator identity to direct loopback requests. Anyone on the machine can open it while it runs. Keep it off public tunnels and use test data only. It uses the same local SQLite file as the public forms. The Worker uses its own application instance and always checks Cloudflare Access.

Before releasing, check that D1 recovery is available and record the enquiry count. Use the [release steps](../README.md#production-setup) from the Linux checkout. Apply pending migrations including `0002_admin.sql` and `0003_visitors.sql` to the intended D1 database before deploying through Workers Builds. Compare the enquiry count after migration. The admin migration leaves original submissions intact and labels prior records **Existing**, unread. New records start **New**, unread. A read flag is independent of workflow status.

## Verify before handling real enquiries

- In a private window, confirm that `/admin`, `/admin/enquiries` and `/api/admin/session` are challenged by Access. A direct unauthenticated request must never return private data. Check that an unapproved account is refused.
- Sign in using the approved address and MFA. Check **System health** and confirm D1 is online. Verify `/`, `/ar/`, `/api/health`, chat and form submission still work without signing in.
- Submit a synthetic enquiry. Mark it read, schedule a follow-up in IST, add a test note, then archive it. Check the activity log. Stale edits require reopening the record.
- Test the assistant with synthetic text only. Connection checks can incur provider charges. A guide response can still work when the provider is unavailable.
- Select **Sign out** and verify the previous page and API require authentication again. The browser initiates Access logout after 30 minutes without interaction. This timer is a convenience. Access enforces the configured session lifetime. Sign-in attempts are recorded in Cloudflare Access. The D1 log records dashboard actions and sign-out requests.
- Review access, audit retention, backups and handling of private notes under the [operations guide](operations.md). Keep clinical records out of notes. Archiving preserves records and clears pending follow-ups. It does not delete personal information.

To suspend administration, revoke the user's Access session, remove the Allow policy and unset `ADMIN_EMAIL`. Keep the Access application in place. Do not drop the D1 tables.
