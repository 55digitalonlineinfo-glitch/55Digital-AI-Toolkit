---
description: Set up or audit server-side tracking (GA4, Google Ads, Meta Conversions API) for an online shop, with an optional client PDF
---

# /55-google-ads-server-side-tracking-audit <client-slug>

Set up or audit server-side tracking (GA4, Google Ads, Meta Conversions API) for an ecommerce client.
Reusable for any online shop.

## Rules

- Read first, change second. Show the exact change list and get approval before any write (GTM, Google Ads, Meta).
- GTM API changes go into workspaces (drafts). The user publishes. Our token has no publish scope.
- New server-side Google Ads conversion actions are SECONDARY until compared with the browser ones.
- Never print or save the Meta access token. It lives only in the server GTM variable. Scrub it from any export (`Token` variables, Meta tag output).
- Say what was tested and what was only read from settings.
- End with the audit file, then suggest the client PDF (see last section).

## Setup for GTM API access (optional, once)

Enable the Tag Manager API in your Google Cloud project, then run `.venv/bin/python3 scripts/gtm_auth.py` (needs `google-api-python-client`, in requirements.txt). List containers with `.venv/bin/python3 scripts/gtm_list.py`. The token is saved to `scripts/.gtm-token.json`, which is gitignored: never share it.

## Roadmap: step-by-step configuration (instruction only)
Use this ONLY when the user asks how to configure server-side tracking (for example "how do I set it up", "walk me through it"). Do not recite it for audits, debugging or other questions. Then walk the user through one phase at a time, give the exact clicks and values from the linked section, and wait for "done" or a screenshot before the next phase. Never make GTM, Stape, Ads or Meta changes yourself without the usual approval of the exact change list.

| Phase | Steps | Done when | Detail |
|---|---|---|---|
| 1. Intake | Collect IDs and access: web GTM, shop platform + data layer, Meta dataset + CAPI token, Ads customer and conversion ID, GA4 ID, Merchant Center, DNS access, EU/EEA consent question, GA4 events in the last 30 days | every item in the table has a value | section 0 |
| 2. Hosting | Create the Server GTM container, create the Stape container with its config, size the plan from GA4 events, add `d5.<shop>` and the CNAME, set the tagging server URL | `https://d5.<shop>/healthy` returns `ok` | 2.1 |
| 3. Custom Loader first | Install the Stape plugin loader, remove every other GTM snippet (theme `header.php`, GTM4WP container code off), turn on Enhanced ad blocker protection | page source has exactly ONE loader from `d5`, no `ns.html`, no request to `googletagmanager.com/gtm.js` | 2.12 |
| 4. Server container | GA4 client, GA4 tag, Conversion Linker, Google Ads conversion tag, Meta CAPI tags per event, event-data variables, constants (token stays in the variable only), triggers (event name AND Client Name equals GA4) | Server Preview shows each tag fired once per event | 2.2, 2.3 |
| 5. Web container | `server_container_url` on the Google tag, event parameters on every ecommerce tag, Event ID variable shared with the Meta browser tag, browser Meta Pixel settings with Advanced Matching on every tag | Web Preview: every tag fires once, Console has no errors, the GA4 hit goes to `d5` | 2.4, 2.5, 2.7 |
| 6. Customer data | User-Provided Data variable (email, phone, names, address), `user_data` on purchase, `external_id` cookie, `new_customer`, guest buyers (order data + checkout form cookie), automatic data detection OFF on the GA4 and `AW-` Google tags | a LOGGED-OUT test order shows hashed email/phone on the server Ads tag (`em=`) and email on the Meta server event | 2.6, 2.8 |
| 7. Google Ads actions | Create "ServerSide - ..." actions as SECONDARY, same window and counting, paste labels into the server tags, optional cart data | server Ads tag output shows `Succeeded`, `oid=`, `gclaw=` | 2.9, 2.10 |
| 8. Remaining power-ups | Cookie Keeper, Click ID Restorer (`cref` backup in the tracking template), Bot Detection set to headers (not Block), Ad Blocker Info, AI Traffic Detection; 5 Request Header variables, `T - Bot` as blocking trigger on server Meta and Ads tags only, GA4 parameters (UI only), 5 GA4 custom dimensions | `?cref=test123` gives `gclid=test123` in `dl=`; GA4 request body has `ep.device_bot=false&ep.bot_score=..&ep.ad_blocker=false&ep.ai_traffic=false` | 2.12 |
| 9. Consent | Decide per market; EU/EEA needs Consent Mode and a server blocking trigger | decision written down | 2.11 |
| 10. Publish and test | Server Preview first, publish SERVER, then WEB, then a test order (it counts as real, note the number, use two products) | Meta Test Events shows Browser + Server rows and Deduplicated; GA4 DebugView shows the events | 3, 4 |
| 11. Verify and audit | Run the audit checklist, check blockers with a live Network test (blocker with a tracker list on), read Meta match quality and coverage | audit file saved to `clients/<slug>/reports/gtm_audit_YYYY-MM-DD.md` | 5, 2.13 |
| 12. After launch | Compare browser vs server purchases for 2-4 weeks, check `device_bot` and `ad_blocker` shares, check Safari after 7+ days for Cookie Keeper, only then decide whether the server action becomes primary; offer the client PDF | decision recorded; PDF offered (only with a yes) | 5.2, 8 |

Order rules: server container before web container, Custom Loader before testing web tags, power-ups after the base tags work, publish server before web. When the user is stuck, send them to section 4 (Debugging).

### Roadmap detail (click-level steps per phase)
Same gating as above: give this only when the user asks how to configure, one phase at a time, wait for "done" or a screenshot. The numbers match the roadmap table.

**Phase 1 Intake.** Web GTM ID and access; shop platform and data layer; Meta dataset ID and a Conversions API token (Events Manager > Data sources > dataset > Settings > Conversions API > generate token, it lives only in the server GTM variable); Ads customer ID and conversion ID; GA4 measurement and property ID; Merchant Center ID, feed label, language (only for cart data); DNS owner; market (EU/EEA means Consent Mode); GA4 events in the last 30 days.

**Phase 2 Hosting.**
1. Google Tag Manager > Admin > Create container > target platform Server > "Manually provision tagging server", copy the Container Config.
2. Stape: create a container, paste the config, choose the region nearest the buyers.
3. Size the plan from GA4 events (free is about 10,000 requests a month, check current limits). Turn auto-upgrade on, otherwise a free container does not move up and requests stop.
4. Stape > container > Domains: add `d5.<shop>`; at the DNS host add a CNAME `d5` to the value Stape shows (plus A/AAAA if Stape lists them).
5. Server GTM > Admin > Container settings > Tagging server URL = `https://d5.<shop>`.
Done when `https://d5.<shop>/healthy` returns `ok`.

**Phase 3 Custom Loader first.**
1. Stape > container > Power-ups > Custom Loader: enable, select the WEB container ID.
2. WordPress: Stape plugin with the loader ticked; remove every other GTM snippet (theme `header.php` head and body blocks; GTM4WP "Container code" off).
3. Turn on Enhanced ad blocker protection (encrypts the GA4 `/g/collect` path); afterwards debug both containers.
4. `curl -s https://<shop> | grep -o "googletagmanager.com/gtm.js"` must return nothing; exactly one loader from `d5`.
Done when there is one `d5` loader, no `ns.html`, no `gtm.js` from Google.

**Phase 4 Server container.**
1. Client: Google Analytics: GA4, default paths on, server-managed cookie `FPID`, 2 years.
2. Tags: GA4 (all parameters, trigger Client Name equals GA4); Conversion Linker (same trigger); Google Ads Conversion (ID + label, value `{{ED - value}}`, currency `{{ED - currency}}`, linker on); Stape "Facebook Conversion API" (gallery `stape-io/facebook-tag`), one tag per event: PageView, ViewContent, AddToCart, ViewCart, InitiateCheckout, Purchase.
3. Meta tag options: Override event name exactly as the browser tag; action source `website`; generate `_fbp` if missing on; Event Enhancement on; HttpOnly off; Test ID = lookup on `{{Debug Mode}}`, no default; custom data value, currency, content_type, num_items, order_id; Map item data to = Both (never `content_ids` as a custom data row).
4. Variables: Event Data for `value`, `currency`, `transaction_id`, `x-fb-ck-fbp`, `x-fb-ck-fbc`, `x-fb-cd-content_type`, `x-fb-cd-num_items`; constants for pixel ID, Ads conversion ID, Meta token.
5. Triggers: custom event per GA4 event name AND Client Name equals GA4. Then Preview.
Done when every tag fires once per event (add_to_cart: GA4, linker, Meta AddToCart once each).

**Phase 5 Web container.**
1. Google tag: `server_container_url = https://d5.<shop>`.
2. Event parameters on the Google tag and EVERY ecommerce tag (view_item, add_to_cart, view_cart, begin_checkout, purchase): `event_id`, `x-fb-ck-fbp`, `x-fb-ck-fbc`, `x-fb-cd-content_ids`, `x-fb-cd-content_type`, `x-fb-cd-num_items`, `external_id`, `items`, `value`, `currency`; purchase also `transaction_id`, `shipping`, `tax`, `coupon`, `user_data`, `new_customer`.
3. Event ID: gallery "Event Id" template (timestamp + random digits + `gtm.uniqueEventId`); the same variable in the browser Meta tag Event ID and GA4 `event_id`. Meta dedups on name AND ID within 48 hours.
4. Browser Meta Pixel (gallery "Facebook Pixel"): value, currency, content_ids as list, content_type, contents, `num_items`, order_id; Advanced Matching on every Meta tag; turn Automatic advanced matching on in Events Manager.
Done when every tag fires once in Web Preview, Console is clean, the GA4 hit goes to `d5`.

**Phase 6 Customer data.**
1. Confirm with a real LOGGED-OUT test which data layer fields are filled for guests (GTM4WP billing email, phone, names, address, city, state, postcode, country, total orders). Where they are empty, set up order data on the thank-you page and the checkout form cookie (2.6, "Guest buyers").
2. One User-Provided Data variable (manual): email, phone, first_name, last_name, street, city, region, postal_code, country.
3. Normalise: email lowercase and trimmed, never "undefined"; phone digits only plus country prefix (UA: 10 digits starting with 0 get `38`), `+...` only with 11+ digits.
4. `external_id`: 64-hex first-party cookie, generated once, 2-year life, same value for pixel and server.
5. `new_customer` false when total orders is above 1 (limit: a guest on a new device looks new).
6. Use the variable in the Ads Enhanced Conversions tag and in GA4 purchase `user_data`.
7. Automatic data detection OFF on the GA4 stream and on the `AW-` Google tag (Tools > Data manager > Google tag > Manage); it can scrape the shop's own email.
Done when a logged-out test order shows hashed email/phone on the server Ads tag (`em=`) and email on the Meta server event.

**Phase 7 Google Ads actions.**
1. Goals > Conversions > New conversion action > Website, named "ServerSide - Purchase".
2. Same window and counting as the browser action; set secondary (not in "Conversions").
3. Paste its label into the server Ads tag (Order ID dedups only within one action).
4. Optional: product-level sales data and new-customer data; item IDs must equal feed offer IDs.
Done when the server Ads tag output shows `Succeeded`, `oid=`, `gclaw=`.

**Phase 8 Remaining power-ups.**
1. Cookie Keeper: tick Stape, Google Analytics, Google Ads, Facebook (restores `_ga`, `_fbp`, `_gcl_*` after Safari's 7-day cap; effect visible after 7+ days).
2. Click ID Restorer: `cref={gclid}` in the Ads tracking template or Final URL suffix (check first, it may exist); Stape "Google Click ID name" = `cref`; test `/?cref=test123` gives `gclid=test123` in GA4 `dl=` and `gclaw=test123...` on the Ads request.
3. Bot Detection: "Add request headers", never Block (Block hides bots from GA4); headers `X-Device-Bot`, `X-Device-Bot-Score`.
4. Ad Blocker Info (`X-User-Adblocker`) and AI Traffic Detection (`X-User-AI`, `X-User-AI-Name`): need Custom Loader and Pro.
5. Server GTM: five Request Header variables `RH - ...`; trigger `T - Bot` (custom event, `RH - X-Device-Bot` equals `true`); add it as a blocking trigger on every server Meta tag and every server Ads conversion tag, NOT on GA4 and NOT on the Conversion Linker.
6. GA4 tag > Parameters to Add / Edit: `device_bot`, `bot_score`, `ad_blocker`, `ai_traffic`, `ai_source` = the five variables. Add them in the GTM UI (the API drops them silently); read the tag back.
7. GA4 Admin > Custom definitions: 5 event-scoped custom dimensions with the same names (no back-fill).
8. `T - Bot` stops only the server copies; browser tags still fire for bots.
Done when the outgoing GA4 request shows `ep.device_bot=false&ep.bot_score=..&ep.ad_blocker=false&ep.ai_traffic=false` with response 204 and the `cref` test passes.

**Phase 9 Consent.** Decide per market and write it down. EU/EEA needs Consent Mode plus a server blocking trigger (`x-ga-gcs` starting with `G10` blocks Meta).

**Phase 10 Publish and test.**
1. Server Preview passes. 2. Publish the SERVER container (Submit), then WEB. 3. Test order with two products (it counts as a real purchase everywhere; note the order number). 4. Meta Events Manager > Test events: Browser and Server rows and "Deduplicated" (test code goes into the Test ID lookup via Debug Mode). 5. GA4 DebugView shows the events. 6. Confirm live events do not land in Test Events.
If Preview is empty: `/healthy`; request goes to `d5` on the shop tab; `gtm_debug` cookie present; bypass with `curl` and `X-Gtm-Server-Preview`, or ModHeader.

**Phase 11 Verify and audit.** Run the audit (section 5) and save `clients/<slug>/reports/gtm_audit_YYYY-MM-DD.md`. Test blockers live with a tracker list on (uBlock Origin, Brave, or AdBlock with EasyPrivacy; a stock AdBlock proves nothing): in Network `d5` is 200 while `googleadservices` is blocked. Read Meta match quality, coverage and dedup per event.

**Phase 12 After launch.** Compare browser and server purchases for 2-4 weeks; compare `device_bot` and `ad_blocker` shares per source in GA4 after a few days (about 0% for `device_bot=true` means the block catches nothing, tens of percent means check real customers); check Safari after 7+ days for Cookie Keeper; only then decide whether the server action becomes primary; offer the client PDF (section 8) and build it only after a yes.

## 0. Intake

| Ask / find | Why |
|---|---|
| GTM web container ID and account access | all browser changes |
| Shop platform and data layer plugin (WooCommerce + GTM4WP, Shopify, custom) | decides variable names |
| Meta dataset (pixel) ID and a Conversions API token | server Meta tags |
| Google Ads customer ID (`clients.json`), conversion ID | conversion actions |
| GA4 measurement ID, property ID | server GA4 tag, traffic volume |
| Merchant Center ID, feed label, language | cart data |
| Who controls DNS | custom subdomain |
| Market: EU/EEA visitors or not | consent handling |
| Monthly events (GA4, last 30 days) | Stape plan size |

## 1. How it works

```
Visitor's browser
  |-- Web GTM --> Meta Pixel ------------------------------> Meta   (browser event, event_id X)
  |-- Web GTM --> Google Ads tag --------------------------> Google Ads
  |-- Web GTM --> GA4 tag --> https://d5.<shop> (Stape) --> Server GTM
                                                             |--> GA4
                                                             |--> Google Ads conversion
                                                             |--> Meta CAPI (event_id X)
```

The server receives only what the GA4 hit carries. Anything Meta or Google Ads need on the server must be an event parameter on the GA4 tags.

## 2. Setup, in order

### 2.1 Server container and hosting
1. Create a GTM container, usage context **Server**. Copy its **Container Config** (Admin > Container settings > Manually provision).
2. Stape: new container, paste the config, pick the region closest to buyers.
3. Plan size: estimate monthly requests from GA4 event count. Free plan is about 10,000 requests a month (check current limits on stape.io).
4. Custom domain: add `d5.<shop domain>` in Stape, then a **CNAME** at the DNS host (`d5` -> value Stape shows, e.g. `eug.stape.io`). A first-party subdomain is what makes server cookies first-party.
5. Check: `https://d5.<shop>/healthy` returns `ok`.
6. In the server container set the tagging server URL to the custom domain.
7. Optional: Stape Cookie Keeper if the server IP differs from the site IP (Safari may cap server cookies at 7 days).

### 2.2 Server container contents
| Item | Settings |
|---|---|
| Client: GA4 | default paths on, server-managed cookie `FPID`, 2 years |
| Tag: GA4 | all parameters and user properties; trigger: Client Name equals GA4 |
| Tag: Conversion Linker | same trigger |
| Tag: Google Ads Conversion (main purchase) | conversion ID + label, value `ED - value`, currency `ED - currency`, linker on. Order ID and `user_data` are read from the event |
| Tags: Google Ads per buyer type (optional) | one label each, secondary actions |
| Tags: Meta (Stape "Facebook Conversion API", gallery `stape-io/facebook-tag`) | one per event: PageView, ViewContent, AddToCart, ViewCart, InitiateCheckout, Purchase |

Server variables (type Event Data, key in brackets): value (`value`), currency (`currency`), transaction ID (`transaction_id`), fbp (`x-fb-ck-fbp`), fbc (`x-fb-ck-fbc`), content type (`x-fb-cd-content_type`), quantity (`x-fb-cd-num_items`), purchase type, customer total orders. Constants: pixel ID, Ads conversion ID, Meta token.

Triggers: custom event per GA4 event name AND Client Name equals GA4.

### 2.3 Stape Meta tag options
| Option | Choose |
|---|---|
| Event Name Setup | Override, standard or custom name exactly as the browser tag uses |
| Action source | website |
| Generate _fbp cookie if missing | on |
| Enable Event Enhancement | on (keeps matching data in `_gtmeec` cookie) |
| Use HttpOnly cookies | off |
| Test ID | variable: lookup on `{{Debug Mode}}`, true -> test code, no default |
| Custom data | value, currency, content_type, num_items, order_id (purchase) |
| content_ids | do NOT pass as a custom data row; set **Map item data to = Both** |
| User data | nothing to map: reads `user_data` and `external_id` from the event |

IP and user agent need no variables: the browser connects to Meta directly, and on the server the GA4 client provides `ip_override` and `user_agent`.

### 2.4 Web container
1. GA4 configuration (Google tag): `server_container_url = https://d5.<shop>`.
2. Add to the Google tag and EVERY ecommerce event tag (view_item, add_to_cart, view_cart, begin_checkout, purchase):

| Event parameter | Value |
|---|---|
| `event_id` | unique event ID variable |
| `x-fb-ck-fbp`, `x-fb-ck-fbc` | `_fbp`, `_fbc` cookies |
| `x-fb-cd-content_ids` | list of item IDs |
| `x-fb-cd-content_type` | `product` |
| `x-fb-cd-num_items` | total quantity |
| `external_id` | visitor ID variable |
| `items`, `value`, `currency` | data layer |

3. Purchase only, also: `transaction_id`, `shipping`, `tax`, `coupon`, `user_data`, `new_customer`.

### 2.5 Event ID (Meta deduplication)
`<page load timestamp>.<random 6 digits>.<gtm.uniqueEventId>` (the "Event Id" gallery template). The browser Meta tag (`eventId`) and the GA4 event tag (`event_id`) use the same variable on the same data layer event. Meta counts one when event name AND event ID match within 48 hours. Reloading the order page creates a new ID.

### 2.6 Customer data (matching)
GTM4WP exposes `customerBillingEmail`, `customerBillingPhone`, `customerBillingFirstName`, `customerBillingLastName`, `customerBillingAddress1`, `customerBillingCity`, `customerBillingState`, `customerBillingPostcode`, `customerBillingCountry`, `customerTotalOrders`. Confirm with a real test order which are filled for guests.

- One **User-Provided Data** variable (manual): email, phone, first_name, last_name, street, city, region, postal_code, country.
- Use it in: the web Google Ads Enhanced Conversions tag and the GA4 purchase parameter `user_data` (carries it to server Google Ads and Meta).
- Google address matching needs first name, last name, postcode and country together.

Email: data layer first, checkout cookie as backup, never the text "undefined":

```js
function() {
  var fromCookie;
  try { fromCookie = JSON.parse({{1P Cookie - Form Data}}).email; } catch (e) {}
  var candidates = [{{DLV - billing email}}, fromCookie];
  for (var i = 0; i < candidates.length; i++) {
    var v = String(candidates[i] || '').trim().toLowerCase();
    if (v.indexOf('@') > 0) return v;
  }
  return undefined;
}
```

Phone: same pattern, keep digits, add the country prefix for local numbers (example: Ukraine, 10 digits starting with 0 -> prefix `38`), return `+...` only when 11+ digits. Change the prefix logic per country.

Visitor ID (`external_id`): 64 hex characters in a first-party cookie, so pixel and server treat it as already hashed and send the identical value. Set the cookie domain per client.

```js
function() {
  var m = document.cookie.match(/(?:^|; )shop_eid=([a-f0-9]{64})/);
  var id = m ? m[1] : '';
  while (id.length < 64) id += Math.floor(Math.random() * 16).toString(16);
  document.cookie = 'shop_eid=' + id + '; max-age=63072000; path=/; domain=.SHOPDOMAIN; SameSite=Lax; Secure';
  return id;
}
```

New customer (document the limit: a guest on a new device looks new):

```js
function() {
  var orders = Number({{DLV - customerTotalOrders}}) || 0;
  var type = {{Custom JS - Final Purchase Type}};
  return !(orders > 1 || type === 'repeating_user');
}
```

**Guest buyers: fill the backup cookie from the form, not from the data layer.** GTM4WP `customerBilling*` can be empty for logged-out visitors. A cookie tag that copies those same variables stores empty values, the Email and Phone variables above find nothing, and match quality stays low. Test logged out: logged-in testing hides the problem.

Two sources, use both:
1. **Order data on the thank-you page.** GTM4WP > turn on order data in the data layer, then read `orderData.customer.billing.email`, `.phone`, `.first_name`, `.last_name`, `.city`, `.state`, `.postcode`, `.country`. Confirm the exact key names in Preview.
2. **Checkout form cookie** (covers browser tags before and after a payment redirect). Custom HTML tag, trigger DOM Ready on the checkout page:

```html
<script>
(function() {
  var fields = {
    email: ['billing_email', 'email'],
    phone: ['billing_phone', 'billing-phone', 'shipping-phone'],
    first_name: ['billing_first_name', 'billing-first_name', 'shipping-first_name'],
    last_name: ['billing_last_name', 'billing-last_name', 'shipping-last_name'],
    city: ['billing_city', 'billing-city', 'shipping-city'],
    postcode: ['billing_postcode', 'billing-postcode', 'shipping-postcode'],
    country: ['billing_country', 'billing-country', 'shipping-country']
  };
  function save() {
    var data = {}, found = false;
    for (var key in fields) {
      for (var i = 0; i < fields[key].length; i++) {
        var el = document.getElementById(fields[key][i]);
        if (el && el.value) { data[key] = el.value.replace(/^\s+|\s+$/g, ''); found = true; break; }
      }
    }
    if (found) document.cookie = 'gtm_form_data=' + encodeURIComponent(JSON.stringify(data)) +
      '; path=/; max-age=1800; SameSite=Lax; Secure';
  }
  document.addEventListener('change', save, true);
  document.addEventListener('focusout', save, true);
  document.addEventListener('click', save, true);
  save();
})();
</script>
```

IDs cover the classic and the block WooCommerce checkout: inspect the live form and adjust (other checkout plugins and shops use other IDs; some have one full-name field or a delivery-service city picker).

Read it with a 1st-party cookie variable `gtm_form_data` with **URI-decode on**. Point each user data field at a Custom JS variable: order data first, then `customerBilling*`, then cookie:

```js
function() {
  var fromCookie;
  try { fromCookie = JSON.parse({{1P Cookie - Form Data}}).first_name; } catch (e) {}
  // DLV - order first name = data layer variable orderData.customer.billing.first_name
  return {{DLV - order first name}} || {{DLV - customerBillingFirstName}} || fromCookie || undefined;
}
```

Repeat per field (email and phone keep their normalising code above). Use the same variables in the browser Meta tags, the Google Ads user data variable and the GA4 purchase `user_data`.

The cookie holds personal data in plain text for 30 minutes: cover it in the privacy policy.

**Done when** a logged-out test order shows email, phone and name in Preview on the purchase event, `em=` on the server Ads tag and email on the Meta server event. After 7 days, check purchase email and phone coverage with `ads_get_dataset_quality`.

### 2.7 Browser Meta Pixel tags (gallery "Facebook Pixel" template)
| Option | Choose |
|---|---|
| Event ID | same variable as GA4 `event_id` |
| Object properties | value, currency, content_ids (list), content_type, contents, num_items (not `quantity`), order_id |
| Enable Advanced Matching | on, on **every** Meta tag |
| Customer information | em, ph, fn, ln, ct, st, zp, cn (country), external_id |
| Disable automatic configuration | on |

The template starts the pixel once per page. Matching values placed only on the Purchase tag are ignored, so the PageView tag must have them too.

In Events Manager > dataset > Settings turn **Automatic advanced matching** on. Use both automatic (finds data typed into forms) and manual (exact values from GTM).

### 2.8 Google tag: stop automatic data detection
Automatic detection scans the page and can take the SHOP's email as the visitor's (symptom: `ep.user_data.email=<shop email>`, `mode=a`).
- GA4: Admin > Data streams > web stream > Configure tag settings > user-provided data > automatic detection off.
- Google Ads tag (`AW-`), separately: Tools > Data manager > Google tag > Manage > same setting.
- Keep user-provided data itself enabled.
- API view: the Google tag has its own GTM container (`containers.lookup?tagId=`), setting `gtag_config` type `ogt_1p_data_v2`. API edits stay unpublished with our scopes, so use the UI.

### 2.9 Google Ads conversion actions
- Create website actions "ServerSide - <name>", secondary, same click/view window, counting and attribution as the browser action they are compared with.
- Paste each label into its server tag. Order ID dedups only within one action.
- Compare for 1-2 weeks, then decide which side becomes primary. Keep browser tags until verified.

### 2.10 Cart data and new customer (optional)
- Web and server purchase tags: tick **Provide product-level sales data** and **Provide new customer data**.
- Web: items = array of `{id, price, quantity}`; new customer = variable. Server: both come from event data.
- Merchant Center ID, feed label and language from the account (query `shopping_performance_view`: `segments.product_merchant_id`, `product_feed_label`, `product_language`). Item IDs must equal feed offer IDs.

### 2.11 Consent
Ask per client. EU/EEA traffic needs Consent Mode and a server blocking trigger (`x-ga-gcs` starts with `G10` blocks Meta). Never copy one client's consent decision to another.

### 2.12 Stape power-ups
Stape > container > Power-ups. Order of value for tracking: Custom Loader, Cookie Keeper, Click ID Restorer, Bot Detection, Ad Blocker Info, AI Traffic Detection. Several need Pro and a configured Custom Loader.

**Custom Loader (+ Enhanced ad blocker protection)**
- Serves the GTM loader and gtag libraries from `d5.<shop>` instead of `googletagmanager.com`, so ad blockers that match that domain no longer block them. In the web container's Stape settings pick the WEB container ID.
- WordPress: Stape plugin, tick the loader; then remove every other GTM snippet (theme `header.php` head and body blocks, GTM4WP "Container code" = off). Check the page HTML: exactly ONE loader (from `d5`), no `ns.html`, no request to `googletagmanager.com/gtm.js`. A second loader double-fires every tag.
- Some requests stay direct from the browser (`google.com/ccm/collect`, `stats.g.doubleclick.net/g/collect`): a Google tag without `server_container_url` (the AW tag) pings Google itself. Normal, not a bug.
- Check in Playwright/DevTools: loader, gtag libs, GA4 `collect` and `set_cookie` all on `d5`.

**Cookie Keeper** (Pro+; a custom cookie such as an own external ID needs Business): restores `_ga`/`_fbp`/`_gcl_*` from a server-set `_sbp` cookie when Safari ITP caps JS cookies at 7 days. Tick Stape, Google Analytics, Google Ads, Facebook. Effect only shows after 7+ days in Safari; measure before claiming a gain.

**Click ID Restorer** (Free): Safari/Brave Private strip `gclid`. Put a backup parameter in the Google Ads tracking template or Final URL suffix (`cref={gclid}`, any name), enter the same name in "Google Click ID name". Check the template first, it may already exist. Test: open `/?cref=test123` without gclid; in Server Preview > GA4 tag > outgoing request `dl=` shows `?gclid=test123` and the Ads request carries `gclaw=test123...`. Test with a fake value only: a fake gclid never attributes anything. Turn "sGTM Preview header config" off afterwards.

**Bot Detection**: choose "Add request headers", NOT "Block" (blocking hides bots from GA4 as well). Headers `X-Device-Bot` (true/false), `X-Device-Bot-Score` (0-100).
**Ad Blocker Info**: header `X-User-Adblocker` (true/false). Needs Custom Loader, Pro.
**AI Traffic Detection**: headers `X-User-AI` (true/false) and `X-User-AI-Name` (empty when not AI). Needs Custom Loader, Pro.

Server container for the three header power-ups:
| Item | Setting |
|---|---|
| 5 variables, type Request Header | `RH - X-Device-Bot`, `RH - X-Device-Bot-Score`, `RH - X-User-Adblocker`, `RH - X-User-AI`, `RH - X-User-AI-Name` |
| Trigger `T - Bot` | Custom event, filter `RH - X-Device-Bot` equals `true` |
| Blocking trigger `T - Bot` | on every Meta tag and every Google Ads conversion tag. NOT on GA4 and NOT on the Conversion Linker |
| GA4 tag, Parameters to Add / Edit | `device_bot`, `bot_score`, `ad_blocker`, `ai_traffic`, `ai_source` = the five variables |
| GA4 Admin > Custom definitions | 5 custom dimensions, scope Event, parameter names as above (data only from creation on, not back-filled) |

If a header is missing the variable is empty, `T - Bot` does not fire and tags behave as before, so the block is fail-open. Verify in Server Preview > Request headers first (values for a normal visit: `false`, a score such as 32, `false`, `false`, name undefined). After publishing, read the GA4 tag's outgoing `g/collect` request body: `ep.device_bot=false&ep.bot_score=..&ep.ad_blocker=false&ep.ai_traffic=false` (`ai_source` is omitted while empty).

**GTM API limits for this**: variables, triggers and blocking triggers can be created through the API. The GA4 server tag's "Parameters to Add / Edit" cannot: `eventSettingsTable` is silently dropped and `eventParameters` rejects every column name we tried. Add those rows in the GTM UI and read the tag back. Our token has `analytics.readonly` only, so custom dimensions are created by hand in GA4.

**Not enabled, on purpose**: GEO Headers (no use for these ads), User ID (`X-Stape-User-Id`, a hash of IP, UA and TLS; only as a measured Meta-only fallback, never `client_id`/`user_id`, keep the own `external_id` cookie as the main ID), User Agent Info, Anonymizer (rewrites URLs to `/anonymize`, do not enable), Open Container for Bot Index.

### 2.13 Which blockers stop which purchase (Custom Loader)
A purchase has two copies: browser (the Google Ads tag sends it straight to `googleadservices.com` / `google.com/ccm`) and server (the browser sends a GA4 hit to `d5.<shop>`, the server passes it to Google Ads and Meta). Both start with the web GTM script, so first ask where that script loads from.

Starting point, checked against EasyPrivacy text and vendor docs in December 2026. Lists change: re-check before putting any of it in a client file.

| Blocker | GTM from `googletagmanager.com` | With Custom Loader (from `d5.<shop>`) |
|---|---|---|
| AdBlock default lists (EasyList, Acceptable Ads, Anti-Circumvention) | both copies pass | same |
| EasyPrivacy (AdBlock with it, uBlock Origin) | GTM blocked, both lost | loader matches no EasyPrivacy rule; browser hit to `googleadservices.com` blocked; server copy expected to pass, confirm live |
| Brave Shields | Standard filters third-party requests | Standard does not apply network lists to first-party; Aggressive does |
| Firefox ETP | Strict blocks tracking content | own domain, not on a Disconnect list |
| Safari ITP | requests pass, cookies capped at 7 days | same; Cookie Keeper covers the cookies |
| Edge | Balanced/Strict use Disconnect lists | own domain |
| Chrome | blocks nothing by default | same |
| Tor | no help either way | no help |

How to check instead of guessing (read-only):
- `curl -sL https://easylist.to/easylist/easyprivacy.txt -o ep.txt`, then grep `googletagmanager`, `googleadservices`, `google.com/ccm`, `/g/collect?`, `/gtm.js`, `sw_iframe`.
- With "Enhanced ad blocker protection" on, the GA4 hit path is base64-encoded in the query (`base64 -d` shows `/g/collect?...`), so the generic `/g/collect?` rule does not match. Without it the rule does.
- uBlock Origin also ships its own lists and they change. Never write "uBlock passes" without a live Network test in that browser.
- A test on an AdBlock that lacks EasyPrivacy proves nothing. Test with uBlock Origin, Brave, or AdBlock with EasyPrivacy.
- Visitor share per browser: GA4 Reports > Tech. Never invent a percentage of blocked purchases.
- A server Google Ads action that is still SECONDARY does not feed bidding: "the purchase arrives through the server" is not yet "bidding learns from it". Say which is true.
- Bot blocking triggers stop server tags only. Browser pixel and browser Ads tags still fire for bots: never write "bots do not reach Meta / Google Ads".

## 3. Publish order
1. Server Preview test. 2. Publish **server**. 3. Publish **web**. 4. Real or test order. 5. Compare after 48 hours.
A test order counts as a real purchase (GA4, Meta, and Google Ads if the browser has an ad click). Note the order number.

## 4. Debugging

### Server Preview shows nothing
1. `https://d5.<shop>/healthy` -> `ok`?
2. Network tab on the SHOP tab (not Preview), filter `collect`: does the request go to `d5.<shop>`?
3. That request's Cookie header contains `gtm_debug`? If not: allow third-party cookies, restart Preview, same browser profile.
4. Bypass the browser: Preview > ⋮ > Send requests manually, copy `X-Gtm-Server-Preview`:
```bash
curl -X POST -H 'X-Gtm-Server-Preview: <key>' -H 'Content-Length: 0' \
 'https://d5.<shop>/g/collect?v=2&tid=<G-ID>&cid=1.1&en=preview_test&dl=https%3A%2F%2F<shop>%2F'
```
5. Still in the browser: ModHeader extension adds that header for `d5.<shop>`. The key changes on each Preview restart.

### Meta Test events
| Symptom | Cause |
|---|---|
| Only Browser rows | Preview not linked (live server adds no test code), or the test code in GTM differs from the one on screen |
| No Deduplicated | event name or event ID differs |
| Server row without email | GA4 purchase tag lacks `user_data` |
| Escaped non-Latin text in contents | normal display of non-Latin text |

Check token and pixel without creating an event: POST `data=[]` to `graph.facebook.com/<ver>/<pixel>/events`; "param data must be non-empty" means the token was accepted. A real check: one event with `test_event_code`.

### Server Google Ads tag output
`Succeeded`, `oid=` order ID, `gclaw=` click ID, `em=` hashed email/phone (enhanced conversions working).

### Browser checks
- Meta: filter `facebook.com/tr`, look for `eid`, `ud[em]`, `ud[external_id]`.
- GA4: filter `collect`, look for `ep.event_id`, `ep.user_data.*`.

### GTM API
~15 requests a minute (sleep 4.5 s, retry on 429). "Workspace is already submitted" means the user published: re-list workspaces. Our token cannot `quick_preview` or publish. The API accepts switches without their sub-fields, so read the tag back and check it in the UI. Without Node on macOS, test Custom JS with `osascript -l JavaScript -e`.

## 5. Audit checklist
Report as: fix summary (High / Medium / Low, what + how), then one row per check with PASS/FAIL, finding, why, fix.

Infrastructure: custom domain; `/healthy`; Stape plan vs volume; web points to server; drafts vs live in both containers.
Power-ups (2.12): exactly one GTM loader in the page HTML (from `d5`); Custom Loader + Cookie Keeper on; Click ID Restorer key equals the backup parameter in the Ads tracking template/suffix; Bot Detection set to headers, not Block; `T - Bot` blocks Meta and Ads tags but not GA4 or the linker; five GA4 parameters present and five matching GA4 custom dimensions; server GTM live version equals the Preview that was tested.
Server: GA4 client and tag; linker; purchase tag labels; Meta tags per event; no literal quotes around variables (`'{{x}}'`); test ID only in Debug Mode; content_ids built from items.
Web: event_id on Google tag and all ecommerce tags; fbp/fbc; external_id; user_data and new_customer on purchase; browser purchase tags kept.
Meta: event names match; dedup seen; match quality and coverage (`ads_get_dataset_quality`); automatic advanced matching (`ads_get_dataset_details`); manual matching on all tags; num_items.
Google Ads: customer data terms accepted; enhanced conversions on both sides; auto-detection off on G- and AW- tags; server actions secondary; no accidental primary micro-conversions; server conversions appear after 48 h.
Data quality: undefined/placeholder values (`INSERTID`, template button texts); shop email in data; buyer-type triggers overlapping.
Triggers: typos in domains; click triggers that fire on any click (form fields, account pages); form "submit" counted on button click.
Clutter: unused triggers and variables, paused tags.
Also list every tag, trigger and variable with a verdict in the file.

Save to `clients/<slug>/reports/gtm_audit_YYYY-MM-DD.md`.

### 5.1 How to collect the audit data (all read-only)
Use `.venv/bin/python` (system `python3` has no `googleapiclient`). Run from the repo root unless noted.

| What | How |
|---|---|
| Live web and server containers | `cd scripts; ../.venv/bin/python3` then `from gtm_list import service`; `service().accounts().containers().versions().live(parent="accounts/<acc>/containers/<id>")`. Print ONLY tag name, type, firing and blocking trigger names, trigger names, variable name+type. Never print or save constant values: the server container holds the Meta token, and an auto-mode classifier blocks writing a full live-version dump to disk. Per workspace: `workspaces().getStatus(path=...)` -> pending changes must be 0 |
| Meta dataset quality | MCP `ads_get_dataset_quality` (per event: match quality, per-key coverage, dedupe keys, event coverage, uplift `acr`, diagnostics such as IPv4/IPv6 and shared IP), `ads_get_dataset_details` (automatic matching, first-party cookie), `ads_get_dataset_stats` (aggregation=event, granularity=day, start_time inside the last 28 days). Every Meta call needs a 20-character `client_conversation_id` and `client_model` |
| Google Ads conversion actions | GAQL `FROM conversion_action` for name, status, type, `primary_for_goal`, category. Counts per action: `FROM customer` with `segments.conversion_action_name` and `metrics.conversions, all_conversions, all_conversions_value` (the same metrics on `FROM conversion_action` are rejected). Compare `ServerSide - ...` with the browser action over 14 days |
| Event volume for the Stape plan | GA4 Data API `runReport` metric `eventCount`, last 30 days (the refresh token in `google-ads.yaml` carries `analytics.readonly`) |
| Page loader check | `curl` the home page with a browser UA, then count `googletagmanager.com/gtm.js` (expect 0), `ns.html` (0) and the inline loader that contains the `https://d5.<shop>` string (expect 1). A `dns-prefetch` to googletagmanager is harmless. If DNS returns a Google server, use `--resolve` with `dig @1.1.1.1` |
| d5 | `curl https://d5.<shop>/healthy` -> `ok`; `dig +short AAAA d5.<shop> @1.1.1.1` (IPv6 present?) |
| Behaviour proof | Ask the user for GTM Preview screenshots: web (every tag "Fired 1 time", Console 0), server (tags fired once, 001 GA4 + 002 linker + Meta tag), Request headers (`X-Device-Bot` etc.), the outgoing GA4 `g/collect` body (`ep.*` parameters). Read each screenshot, say what it proves and what it does not (a `gclid` already in the URL proves nothing about Click ID Restorer) |

Audit areas to cover, in this order: infrastructure, blocker protection (loader, Cookie Keeper, Click ID Restorer, bot and blocker headers), server GA4 + Ads, server Meta, browser GTM, Google Ads goals, order and security (token, test ID, consent). For every row write what was checked, WHY it exists (purpose), what happens without it, and the next step.
Status rules: PASS only with a measurement or a Preview proof; MANUAL for anything needing Stape, Ads UI or Meta UI access; never write "not checked" in a client file, put it in chat.
Typical findings to look for: customer data coverage on purchases (email, phone, names) vs match quality, PageView without `event_id`, Meta IP diagnostics (IPv4 vs IPv6, shared IP), non-purchase primary goals in Google Ads, Stape plan vs GA4 events, token visible as a constant, duplicate triggers and `(UPDATE)` names left from the template.

### 5.2 Control audit PDF ("did we do everything, and why")
When the user wants a control audit rather than the explainer, build it in the `/55-google-ads-audit` layout with `scripts/audit_report_pdf.py` (cover score 1-100 + SWOT, fix summary High to Low, executive summary, 6-column table, what works, checklist, manual verification, all fails).
- Spec: start from `scripts/assets/audit_spec.example.json` (one row per check). Score = `round(100 * (ok + 0.5 * manual) / (ok + fail + manual))`, N/A rows excluded; the four cover numbers are checks, passed, to fix, manual.
- Re-title the audit with the spec key `labels` (head, eyebrow, title_a, title_b, table_sub, c_find, c_why, c_if, c_fix, man_sub, work_sub, chk_sub). For server-side use column heads: What we checked | What it is for | Without it | Next.
- Language from the client's site (`<html lang>`), brand (colours, logo) from the client's own website. Client-safe wording: token rotation is phrased as a recommendation, no mention of chat, no internal blame.
- Run: `python3 make_spec.py` then `.venv/bin/python3 scripts/audit_report_pdf.py <spec.json> --out "<name>.pdf"`; look at `qa/pageN.png` (cover, fix summary, 2 table pages, last page), then send with SendUserFile when the user wants it on the phone.
- The 10-page explainer (section 8) and this audit are different PDFs: ask which one only if the request is unclear. "Audit ... like /55-google-ads-audit" means this one.

## 6. Parameter reference

| Data | Meta | Google Ads | Source |
|---|---|---|---|
| event name, time, URL, action source | required | - | automatic |
| event ID / order ID | dedup | `transaction_id` | GTM |
| IP, user agent | yes | automatic | automatic |
| fbp, fbc | yes | - | cookies |
| gclid / gbraid / wbraid | - | yes | Conversion Linker |
| email, phone | yes | yes | data layer |
| first name, last name | yes | yes | data layer |
| street | - | yes | data layer |
| city, region, postcode, country | yes | yes | data layer |
| external_id | yes | - | visitor ID |
| value, currency | yes | yes | data layer |
| content_ids, contents, content_type, num_items | yes | cart data | items |
| new customer | - | optional | total orders |

Docs: [Meta customer information](https://developers.facebook.com/documentation/ads-commerce/conversions-api/parameters/customer-information-parameters), [Meta best practices](https://developers.facebook.com/documentation/ads-commerce/conversions-api/best-practices), [Google server-side Ads](https://developers.google.com/tag-platform/tag-manager/server-side/ads-setup), [enhanced conversions](https://support.google.com/google-ads/answer/13262500).

Sending customer data to Meta and Google should be covered by the shop's privacy policy.

## 7. Lessons learned
- Publishing only the web container leaves server tags missing: publish server first.
- Lists sent through GA4 parameters arrive as text; build content_ids from `items` (Map item data to = Both).
- Meta's standard name is `num_items`.
- Copied GTM templates leave placeholder variables that silently send "undefined" or "null".
- Ask for the Meta token to go straight into GTM. If it was ever pasted into a chat or an email, recommend rotating it after testing.
- One-product test orders hide list bugs: test with two products.
- Duplicate GTM snippets (theme `header.php` + GTM4WP + Stape plugin) load GTM two or three times; the old snippet was hidden in the theme, not in a plugin.
- A web Preview where every tag says "Fired 1 time" and Console is 0 is the quick proof that Custom Loader did not break tags.
- Meta Test ID lookup returns a test code in Debug Mode only; after publishing, confirm live events are not landing in Test Events.
- A blocker table in a client PDF must not guess: read the blocker's list or docs (2.13) and the real GA4 request URL.
- Once the Custom Loader is live set `custom_loader` and `blockers_note`, or page 3 still says GTM loads from Google.
- Never claim an API write worked from the success reply: the GTM API drops unknown parameter keys silently. Read the object back.

## 8. After the audit: client PDF
Suggest (do not run without a yes): the 10-page client PDF, in the client's brand, plain words. It is built by `scripts/tracking_summary_pdf.py` (English text). Do not hand-write a new generator.

```
.venv/bin/python3 scripts/tracking_summary_pdf.py clients/<slug>/reports/tracking/spec.json
```
Copy `scripts/assets/tracking_spec.example.json` (`reports/` is gitignored) into that folder and replace every value. Fill it with THIS client's facts only:
| Spec key | Source |
|---|---|
| shop, domain, server_domain, date, colours, logo, cover_photo | client's website and campaign photos |
| done (icon, title, why, `ok`/`wait`) | what is live in the containers |
| meta_new, google_new | leave empty (a value adds a "not yet tested" dot) |
| test (order, amount, product, google[], meta[]) | the real test order; no test order = leave the key out, the page is dropped |
| quality (date, events + Event Match Quality, coverage, coverage_note) | `ads_get_dataset_quality` for this pixel, same day |
| medians | same report; only this client's numbers |
| meta_note, google_note (optional) | footnote under "what Meta / Google Ads receives": say plainly when coverage of a field is low |
| quality.sub (optional) | replaces "the day of setup" line when the numbers are from a later audit |
| next_ours, next_yours | follow-up steps only, no internal fixes |
| plan (events, free, paid_name, paid, price, card_note) | GA4 event count, stape.io/price, Stape subscription tab |
| click_backup (optional: true) | adds a plain-language page about the click ID backup (Click ID Restorer: backup parameter in the Google Ads tracking template + Stape power-up). Only use once the template and the Stape field are really set; also optional `google_shot` ({image, value}) adds a Google Ads conversion actions page (13 pages with everything) |
| custom_loader (optional: true) | only when the loader is live: page 3 shows where the GTM script loads from; with `blocker_table` it becomes a two-step diagram |
| blockers_note (optional) | replaces the page-3 footnote |
| blocker_table (optional) | {sub, rows [[[logos], name, without, with]], note}: page after page 3, cells end with a `pill yes/part/no`. Only rows backed by list rules, vendor docs or a live test (2.13) |
| powerups (optional) | {sub, items [{icon,title,what,helps,example}], note}: page after "What we did". Only features really on in Stape (screenshot of Power-ups). Examples are illustrations and the note says so |
| sources (optional: when, event, browser, server) | Events Manager hover counts for one hour, ONLY Browser and Conversions API via Google Tag Manager; adds page 8 "Meta sees both paths" (11 pages). Before using it, confirm no third sender (e.g. "Conversions API with Meta" auto opt-in) is active and the dedup tab merges events |

Before building: read the live GTM versions (`versions().live`) to see what is really published.
After building: check every `qa/pageN.png` (10 pages, 9 without a test order, up to 14 with all optional pages) for overflow and empty or broken pieces.

Design rules :
- Every page has a visual: diagram, logo row, icon cards, gauges or bar chart. No page of plain paragraphs or plain bullet lists.
- Platform logos on white tiles (Google Ads, Meta, Analytics, Tag Manager) on the cover, pages 4 and 10; browser and blocker logos (AdBlock, uBlock, Brave, Safari, Tor) on page 3.
- One icon for every item, step and parameter. Logos and icons: `scripts/assets/icons/` (Simple Icons CC0, Lucide ISC); add missing ones there.
- Dark glass A4, client's colours and font, client logo only - no agency branding.

Fixed structure, 10 pages:

| # | Page | Content and visual |
|---|---|---|
| 1 | Cover | client photo, logo, title, platform logos |
| 2 | In short | two-path diagram, 4 icon cards, "nothing changes for the buyer" |
| 3 | Why it matters | blocker logos, before/after diagrams, does-the-server-help table with logos |
| 4 | What we did | platform logos, one icon card per item with a status pill |
| 5 | What Meta receives | hub diagram, 3 icon columns, lock = hashed, "why it matters" cards |
| 6 | What Google Ads receives | same layout |
| 7 | Checked on a test order | order card, path diagram, check lists per platform |
| 8 | Better tracking and sales | 4-step chain, bar chart of Meta medians |
| 9 | What we measure | match quality gauges, parameter coverage bars, comparison table |
| 10 | Next steps | our items, server plan cards and limit bars, platform logos |

Honesty rules for the PDF:
- Never say blocking is bypassed. Only the data hit goes through the own domain; GTM and the Meta Pixel scripts still load from Google and Meta unless a custom loader is set up. Write "reduces losses". Tor: no help. Stripped click IDs cannot be restored.
- Do not print "not yet checked" labels or lists in the client PDF. Claim "checked" only for what a test showed, and tell the user in chat what was not tested.
- Keep internal items out of the client PDF: faulty triggers, access tokens or keys, the shop email problem, privacy policy. Report them in chat.
- Server plan goes on page 10: free limit (10,000 requests a month), paid plan limit and price (check stape.io/price), the client's events for the last 30 days (GA4 eventCount), and the card. Before writing that the card is charged, check that "Upgrade container to the next tier automatically" is on in Stape: without it a Free container does not move to a paid plan and requests stop renewing.
- No promised uplift. Meta's median is about additional REPORTED actions, not sales.

Diagram for page 3:
```
BEFORE   Buyer -> Browser --X--> google-analytics / facebook
                  (blocker recognises the address and stops it)

NOW      Buyer -> Browser --X--> google-analytics / facebook
                        \--OK--> d5.<shop> -> Google / Meta / Analytics
                                 (own domain: blocked less often)
```

Page 5 illustration and wording (group by purpose, not by technical name):
```
                 ONE PURCHASE -> META
  WHO bought                WHICH device and ad      WHAT was bought
  email, phone *            fbc  (ad click)          value, currency
  first and last name *     fbp  (browser)           products, quantity
  city, postcode, country * IP address               order number
  visitor ID *              device and browser       event ID (count once)
                     * sent hashed (scrambled)
```
Why each matters: email and phone = usually registered on the Facebook/Instagram account, strongest link; names and location = confirm the person when email differs; visitor ID = joins one visitor's actions; fbc = shows which ad was clicked; fbp = recognises the same browser; IP and device = supporting signals; value/products = tells the algorithm which purchases are worth more; order number and event ID = no double counting.
Meta compares hashed values with its own users' hashed values; no published weights per parameter, so never invent percentages.

Page 6 illustration (Google Ads):
```
                 ONE PURCHASE -> GOOGLE ADS
  WHICH ad                  WHO bought                 WHAT was bought
  click ID (gclid)          email, phone *             value, currency
  device and browser        name, address *            products, prices
  IP address                                           order number, new customer
                     * sent hashed (enhanced conversions)
```
Why each matters: click ID = direct link to the clicked ad; email, phone, name, address = find the signed-in Google user when the click ID is lost (enhanced conversions); value = bidding knows what a purchase is worth; order number = no double counting; products = sales by product; new customer = how many new buyers ads bring.
Google address matching needs first name, last name, postcode and country together.
