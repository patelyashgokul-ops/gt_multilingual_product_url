# Multilingual Product URL Manager

Golok Technology • Odoo 20 Community • 20.0.1.0.0 • OPL-1 • USD 59  
Support — patelyash.gokul@gmail.com

## Phase 1 scope

Install with `website_sale`. Assign **Multilingual URL Viewer** or **Multilingual URL Manager** to regular internal staff. Open **Website → Multilingual URLs**, or use **Localized URLs** on a product template or public eCommerce category. The standard Website Configuration submenu is restricted to system administrators.

Choose the website, enabled language and one target. Save a draft, enter a slug or choose **Suggest from Name**, then **Validate** and **Reserve or Change**. Only the last action changes the reservation. A draft or proposed value does not reserve a path. Retire removes the current pointer. Reserve the old slug on the same configuration to reuse its row. The native shop remains live at its usual URLs. No controller, redirect, SEO output, bulk tool or scheduled task ships here.

## Data and integrity

* `gt.localized.url` stores website, related company, language, product/category type, matching product template or public category, proposed slug, state and current path. It exposes the current slug, language-aware relative previews and history. Audit fields are standard Odoo fields.
* `gt.localized.url.path` stores owner, site, company, language, slug, unprefixed route and retirement time. Type follows the owner. Current, historical and retired labels derive from the owner's pointer and state. Reactivation clears the retirement time. The rows retain reservations, not an event log of every toggle.
* Two SQL unique constraints on website/language/product and website/language/category work with a check requiring exactly the matching non-null target. The path key is unique on website/language/route across all states. PostgreSQL also checks path shape and pointer presence. The ORM checks pointer ownership. The owner index serves history lookups.
* `action_set_slug(value)` performs a manager's change in one savepoint. `action_activate()` uses the saved proposal. Validation repeats on activation. Concurrent duplicate inserts hit database uniqueness. The existing pointer survives failure. A caller must retry a transaction on serialization failure. No automatic suffixes or destination strings.
* After reservation the identity is fixed. Records and referenced targets cannot be deleted through the ordinary lifecycle. Restricting a target to an incompatible site or company and transferring a configured website are blocked. Archive products instead. A disabled language or archived product leaves reservations intact, prevents activation and permits retirement. Restore eligibility before reactivating. The status describes registry state only.
* The default language omits a prefix. Other previews use the actual language URL code. Site identity scopes records even for sites without a domain. Assign distinct routable domains and confirm host selection before public use. Revalidate affected records after changes to domains, languages, default language, URL codes, pages, installed routes or rewrites. A new default moves the unprefixed namespace. This phase does not store earlier prefix mappings.

## Input and conflicts

Use one to 120 ASCII letters or digits with single internal hyphens. Manual input folds ASCII case only. Numeric final tokens, reserved shop words, punctuation, escapes and native-script input are rejected. The separate suggestion path case-folds the translated name, decomposes accents, discards unsupported script characters as separators and invokes Odoo slugification. Supply a manual transliteration when needed. No external translation service is involved.

Product paths use `/shop/<slug>`. Category paths use `/shop/category/<slug>`. Validation probes the installed route map for both the route and the effective relative URL. A match, redirect or method conflict blocks the candidate. It checks shared and site-specific page translations, binary attachment URLs, rewrite sources and destinations including slash variants and dynamic 308 rules. More than 500 dynamic rewrites blocks validation pending review. Page matching uses the native JSON translation lookup with a one-row limit. The route probe cannot guarantee safety against future installations, concurrent page edits or custom fallback handlers. Recheck at integration and before go-live.

## Authorization

Odoo 20 `ir.access` grants viewer read access and manager create/update on configurations. Both have read-only path access. Global company restrictions use activated companies. Model access domains additionally intersect website and target read domains. No distinct native editor assignment per website is assumed. Staff can work across readable websites in active companies. Use a separate policy before rollout if site-level staff segregation within one company is needed.

Manager methods check role, access, scope and eligibility. Retirement also works on stale reservations. Public writes cannot set protected fields. User-supplied default context cannot inject path commands. Private helpers use limited elevation to persist approved path changes. Other technical checks inspect occupancy or cross-company dependencies without disclosing hidden targets. There is no public lookup API. A reservation never grants access to a target or changes publication.

## Verification

Run on a disposable Odoo 20 Community database with `-i gt_multilingual_product_url --test-tags=/gt_multilingual_product_url:TestRegistry --stop-after-init`. Repeat with `-u` for upgrades. The project test harness under `.test/gt178` also verifies real PostgreSQL contention and compares committed rows across upgrades. See [source notes](SOURCE.md) and [acceptance matrix](ACCEPTANCE.md).
