# Anonymization review (mandatory before publishing anything)

Every task, solution, trace and doc change must pass this checklist before it
is committed to a release. The review is recorded in `anonymization_review`
inside `task.json` (status `passed`, reviewer, date).

## Checklist

1. **No real-world identifiers**: no personal names, usernames, emails, phone
   numbers, addresses, company names of real people or employers.
2. **No secrets**: no passwords, tokens, API keys, connection strings, URLs
   with credentials, IPs of real hosts.
3. **No project internals**: no internal product, project, customer, tenant,
   or repository names; no private paths; no internal IDs that exist in any
   real system.
4. **Invented everything**: domains, namespaces, types, values, UUIDs used in
   examples are freshly invented for the corpus and appear nowhere else.
5. **Production-near, not production**: the task must feel realistic, but must
   not be a recognizable rewrite of a real codebase.
6. **Trace hygiene**: traces are stripped of environment details (paths,
   hostnames, timestamps that identify a machine, absolute directories).
7. **Derivative content**: any text borrowed from Vernac documentation or
   examples is either rewritten or clearly attributed; Apache 2.0 NOTICE
   requirements are respected.

If any box cannot be checked, the item does not go in, no exceptions.
