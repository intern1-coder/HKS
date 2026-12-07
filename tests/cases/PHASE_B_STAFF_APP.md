# Test cases: Phase B (staff app)

Format and rules: `tests/README.md`. E2E runs at 390×844 (and 360×740 for layout cases) in
Chromium and WebKit, against MSW mocks until the backend milestone exists, then against local
Supabase. All start as `Not run`.

## B1 Shell and PWA
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| B1-01 | NFR-01 | e2e | Load app; read manifest | name "Lakshmi Staff", standalone, 192/512 + maskable icons | Not run | |
| B1-02 | NFR-01 | e2e | Service worker registered; reload offline | app shell loads | Not run | |
| B1-03 | NFR-02 | e2e | 360 px width, every tab | no horizontal scroll; tap targets ≥ 44 px | Not run | |
| B1-04 | NFR-01 | manual | Install on Android + iPhone | see UAT B1 | Not run | |

## B2 Login, install help, users
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| B2-01 | FR-01 | e2e | Open any route signed out | redirected to `/login` | Not run | |
| B2-02 | FR-01 | e2e | Wrong password | generic error, no hint which field | Not run | |
| B2-03 | FR-02 | e2e | Sales opens More | no Users or Settings entries | Not run | |
| B2-04 | FR-02 | e2e | Owner invites user with role office | appears in list with role | Not run | |
| B2-05 | NFR-01 | e2e | WebKit, not standalone | install help card visible; hidden in standalone | Not run | |
| B2-06 | — | e2e | axe on S1, S2, S18 | no serious violations | Not run | |

## B3 Catalog
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| B3-01 | FR-13 | e2e | Catalog → category → product | images, specs, sizes shown | Not run | |
| B3-02 | FR-13 | e2e | Tap image | full-screen gallery; swipe to next; close | Not run | |
| B3-03 | FR-13 | e2e | Search "elbow" | matching products only | Not run | |
| B3-04 | FR-10 | e2e | Office adds product with 2 images and publish on | visible in catalog list | Not run | |
| B3-05 | FR-10 | e2e | Sales opens `/admin/catalog` | not allowed screen | Not run | |

## B4 Quotations
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| B4-01 | FR-20 | e2e | New quotation, save without town | inline error on town; not saved | Not run | |
| B4-02 | FR-20 | e2e | Type phone of seeded customer | name and town auto-filled | Not run | |
| B4-03 | FR-23 | e2e | Add fitting | quantity stepper in pcs | Not run | |
| B4-04 | FR-23 | e2e | Add SS sheet | sheet count + size chips (8×4, 10×4, custom) + thickness | Not run | |
| B4-05 | FR-23 | e2e | Add pipe | lengths count + 12 ft / 20 ft toggle required + rate/kg + est. weight | Not run | |
| B4-06 | FR-24 | e2e | Lines from acceptance cases; save | totals equal API response (₹61,451.00 example) and "Estimate" chip shown | Not run | |
| B4-07 | FR-22 | e2e | Add free-text item | saved with description, no product link | Not run | |
| B4-08 | FR-30 | e2e | After save | Review screen opens; read-only; no PDF button yet | Not run | |
| B4-09 | FR-31/32 | e2e | Confirm | status chip "Confirmed"; PDF / Share / Print appear | Not run | |
| B4-10 | FR-40/42 | e2e | Download PDF; extract text | number, date, customer, lines, totals, salesperson match API; no image objects in PDF | Not run | |
| B4-11 | FR-41 | e2e | PDF layout | matches `docs/EXPORTS.md` §1 (placeholder until D30) | Blocked (D30) for final format | |
| B4-12 | FR-50/51 | e2e | Edit confirmed quotation: remove a line | back to draft; PDF button hidden | Not run | |
| B4-13 | FR-60 | e2e | Approve (sales) | confirm tap; approval time shown; detail shows quotation date and approval date | Not run | |
| B4-14 | FR-60 | e2e | Office user views confirmed quotation | no Approve button | Not run | |
| B4-15 | FR-52 | e2e | Edit approved | stays Approved; "Rev 1" shown; activity log shows change | Not run | |
| B4-16 | FR-80 | e2e | List filters (status tabs, date, salesperson, town) and search by phone/number | correct rows | Not run | |
| B4-17 | FR-87 | e2e | Seeded draft 13 days old | badge "expires in 2 days" | Not run | |
| B4-18 | FR-81 | e2e | List row content | number, customer, town, total, status, quotation date, approval date, bill no. | Not run | |
| B4-19 | — | e2e | Accountant | sees list and PDF; no edit/approve/cancel buttons | Not run | |
| B4-20 | NFR-04 | e2e | Compare screen total, PDF total, API total | identical to the paisa | Not run | |

## B5 Deliveries and bills
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| B5-01 | FR-61 | e2e | Deliveries tab | approved quotations, oldest first | Not run | |
| B5-02 | FR-63 | e2e | Enter `180.250` on pipe line | amount ₹44,161.25; estimate chip gone | Not run | |
| B5-03 | FR-63 | e2e | Enter `180.2505` | validation error (max 3 decimals) | Not run | |
| B5-04 | FR-62 | e2e | Loading slip PDF | no prices; item, size, qty, unit, tick boxes; no images | Not run | |
| B5-05 | FR-64 | e2e | Mark delivered with unweighed pipe | blocked with message naming the line | Not run | |
| B5-06 | FR-70 | e2e | Draft / confirmed quotation | no "Generate bill" button | Not run | |
| B5-07 | FR-71 | e2e | Bill confirmation without tick | Confirm button disabled | Not run | |
| B5-08 | FR-71/72 | e2e | Approved with unweighed line → bill screen | line highlighted "weight needed"; cannot confirm | Not run | |
| B5-09 | FR-73/75 | e2e | Tick → Confirm and generate bill → PDF | bill no. `LE/B/…`, actual weights, final amounts, no "estimate", no images | Not run | |
| B5-10 | FR-74 | e2e | After bill, open edit | edit disabled with "Billed: cancel bill to edit" | Not run | |
| B5-11 | FR-74 | e2e | Owner cancels bill with reason | bill shows Cancelled (PDF watermark); edit enabled | Not run | |
| B5-12 | FR-75 | e2e | Bill layout | per `docs/EXPORTS.md` §3 (placeholder until D31; tax per D12) | Blocked (D31) for final format | |

## B6 Home, settings, enquiries, customers
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| B6-01 | — | e2e | Home | counts match dashboard API | Not run | |
| B6-02 | FR-90 | e2e | New enquiry (mock) | unread badge on More/Enquiries; listed newest first | Not run | |
| B6-03 | FR-91 | e2e | Change status, add note | saved | Not run | |
| B6-04 | FR-91 | e2e | Convert | opens draft quotation with customer filled | Not run | |
| B6-05 | FR-91 | e2e | Call / WhatsApp buttons | `tel:` and `https://wa.me/91…` links correct | Not run | |
| B6-06 | FR-92 | manual | Push on both phones | see UAT B6 | Not run | |
| B6-07 | — | e2e | Owner edits settings (address, terms) | new quotation PDF shows them | Not run | |

## B7 Connectivity and offline
| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| B7-01 | FR-111 | unit | `connectionState` with RTTs [200,300,250] / [3000,2500,2000] / [fail,fail,300] | good / weak / offline | Not run | |
| B7-02 | FR-111 | e2e | Health mock delayed 3 s | amber "Weak network" chip; saves still go online | Not run | |
| B7-03 | FR-110 | e2e | `context.setOffline(true)` | red "Offline" chip within 5 s | Not run | |
| B7-04 | FR-112 | e2e | Offline: browse catalog, open a recent quotation | both load from cache | Not run | |
| B7-05 | FR-112 | e2e | Offline: create quotation | saved locally; number "PROVISIONAL"; chip "1 waiting" | Not run | |
| B7-06 | FR-112 | e2e | Offline: provisional PDF | watermark "PROVISIONAL, number pending" | Not run | |
| B7-07 | FR-113 | e2e | Offline: Confirm / Approve / Bill / weights | disabled with reason "Needs connection" | Not run | |
| B7-08 | FR-112 | e2e | Back online | outbox syncs; real number; chip green; no duplicate in list | Not run | |
| B7-09 | FR-113 | e2e | Conflict (server version changed) | Sync screen shows both versions; choosing one saves it | Not run | |
| B7-10 | FR-112 | e2e | Close and reopen app while offline with pending item | pending item still there | Not run | |
