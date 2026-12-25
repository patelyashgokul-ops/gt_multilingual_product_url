# Phase 1 acceptance traceability

The brief supplies test IDs and an AC range without individual AC definitions. This working mapping uses the requested business outcomes. T numbers refer to P1-T01 through P1-T32 in tests/test_registry.py. The real transaction and upgrade comparisons run separately in the project harness. Passed applies to the specified backend scope.

| ID | Outcome | Status | Evidence or remaining work |
|---|---|---|---|
| AC-01 | Community installation | Passed | T01 and fresh install log |
| AC-02 | Product configuration | Passed | T02 |
| AC-03 | Public category configuration | Passed | T03 |
| AC-04 | Independent language scopes | Passed | T04–05 |
| AC-05 | Preserve translated names | Passed | T06 |
| AC-06 | Manual normalized ASCII and suggestions | Passed | T06–07 |
| AC-07 | Unsafe input rejection | Passed | T08 |
| AC-08 | Reserved words and numeric routing | Passed | T09–10 |
| AC-09 | Installed route, page and rewrite collision checks | Passed | T09 includes reload, translated page and redirect |
| AC-10 | Current, historical and case duplicates | Passed | T11–13 |
| AC-11 | Unique target identity | Passed | T14, T23 |
| AC-12 | Concurrent uniqueness | Passed | T15 and race.py with two database sessions |
| AC-13 | Atomic history and rollback | Passed | T16–17 |
| AC-14 | Retirement and same-owner reactivation | Passed | T18–19 |
| AC-15 | Website isolation | Passed | T20 |
| AC-16 | Company isolation | Passed | T21 |
| AC-17 | Language and archived target handling | Passed | T22–24 |
| AC-18 | Viewer and manager access | Passed | T25–26 |
| AC-19 | Unauthorized, public and portal denial | Passed | T27–28 |
| AC-20 | Protected ORM and import operations | Passed | T29 |
| AC-21 | Native views and smart actions | Passed | T30 and view loading |
| AC-22 | Native URL preservation | Passed | T31 |
| AC-23 | Upgrade integrity | Passed | T32 and race.py verify |
| AC-24 | ID-free storefront resolution and fallback | Partially implemented | Relative previews and registry only. Live HTTP deferred |
| AC-25 | Historical HTTP 301 redirects | Partially implemented | Reservations and pointer only. HTTP deferred |
| AC-26 | Storefront security, host and language handling | Deferred | Require request-user HTTP tests |
| AC-27 | Canonical URL integration | Deferred | Require canonical and redirect-loop tests |
| AC-28 | Hreflang and language switcher | Deferred | Require alternate-language tests |
| AC-29 | Sitemap integration | Deferred | Require XML and visibility tests |
| AC-30 | Bulk generation and conflict preview | Deferred | Require wizard and batch tests |

No failed or blocked backend criteria in the final run. The matrix does not certify public routing or release readiness.
