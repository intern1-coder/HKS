# Acceptance cases (cross-phase business scenarios, synthetic data)

Each must pass end to end before go-live. Detailed per-milestone cases are in `tests/cases/`.

| Case | Expected |
|---|---|
| 24 pcs SS elbow at ₹85.00 | line 2,04,000 paise = ₹2,040.00 |
| 10 lengths 20 ft SS 304 pipe at ₹245.00/kg, est. 182.500 kg | est. ₹44,712.50, "Estimate" shown; after actual 180.250 kg → ₹44,161.25, estimate flag gone |
| Weight input "12.3456" | rejected: max 3 decimals |
| 5 sheets 8×4 ft 1.2 mm at ₹3,150.00 per sheet | ₹15,750.00; PDF shows size and thickness |
| Subtotal ₹61,951.25, discount ₹500, round off on | total ₹61,451.00, round off −₹0.25 |
| Save → review → confirm | confirmed_at set by server; PDF button appears only now |
| Edit a confirmed quotation | back to draft; PDF button hidden until confirmed again |
| Approve | approved_at = server time; Make bill appears; quotation date and approval date both shown |
| Edit an approved quotation | stays approved, revision 1, event logged with before/after |
| Make bill on draft or confirmed quotation | no button; API 409 `invalid_transition` |
| Make bill, remove one line, add a new line, change a quantity | bill draft changed; quotation lines unchanged |
| Issue a bill with an unweighed pipe line | 409 `weights_missing` listing the line |
| Issue without the checked tick | 409 `not_checked` |
| Issue a weighed, checked bill draft | bill `LE/INV/2026/001`, snapshot frozen; quotation `billed` and locked (edit → 409 `quotation_locked`) |
| Walk-in: New bill, weigh, tick, issue | direct bill `LE/INV/…`, no quotation number |
| Owner cancels the bill with reason | bill kept as cancelled; quotation back to approved; next bill gets 002 |
| Two devices save the same quotation | second save 409 `version_conflict`; conflict screen shows both |
| Two quotations created at the same moment | different numbers, no gap or duplicate |
| Draft created 16 days ago, not approved | deleted by the nightly job; 14-day-old draft kept; approved 30-day-old kept |
| Offline: create a quotation in airplane mode | saved with PROVISIONAL number; after reconnect gets a real number; no duplicate on 3 replays |
| Weak network (RTT 3 s) | amber chip; app stays online |
| Accountant opens a quotation | can view and download PDF; no edit/approve buttons; API 403 on edit |
| Website enquiry | appears in inbox with unread badge, push to owner/office; convert → draft with customer filled |
| Enquiry spam (6 in an hour from one IP, or no Turnstile token) | 6th → 429; no token → 400 |
| Website product page | no price, no rate in the HTML; unpublished product returns 404 |
| PDFs | no images in quotation or bill |
