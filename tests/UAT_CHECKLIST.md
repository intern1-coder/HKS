# Manual UAT checklist (developer, real devices)

During development (local only, D54) run the branch locally and open it on the phones over the
same Wi-Fi (`npm run dev -w staff -- --host`). Rows marked **Deferred** need a hosted HTTPS URL
and are done in the deployment phase; try them on desktop Chrome at `localhost` meanwhile. Devices: one Android phone (Chrome) and one iPhone (Safari, iOS
16.4+); desktop Chrome for admin screens. Tick only after doing it; write device + date.

| Milestone | Check | Android | iPhone | Notes |
|---|---|---|---|---|
| P0 | Staff app and website open from the laptop over Wi-Fi (`http://<laptop-LAN-IP>:5173`, `:5174`) | ☐ | ☐ | |
| P0 | Preview URLs of staff app and website open over HTTPS | — | — | Deferred to deployment phase (D54) |
| B1 | Install from Chrome "Install app" / Safari Share → Add to Home Screen; opens full screen with Lakshmi icon | ☐ | ☐ | Needs HTTPS on phones: deployment phase (D54); desktop `localhost` meanwhile |
| B1 | Deploy a change → "New version available" appears → refresh shows it | ☐ | ☐ | Deployment phase (D54); desktop `localhost` meanwhile |
| B2 | Login, logout; wrong password message; deactivated user cannot log in | ☐ | ☐ | |
| B2 | iPhone Safari (not installed) shows the install help card | — | ☐ | |
| B3 | Add a product with 3 photos from the phone camera; gallery swipes full screen | ☐ | ☐ | |
| B4 | Create quotation: 1 fitting (pcs), 1 sheet (size + thickness), 1 pipe (20 ft, rate/kg) | ☐ | ☐ | |
| B4 | Review screen readable at arm's length; Confirm; share PDF to WhatsApp; open PDF; no images | ☐ | ☐ | |
| B4 | Print the PDF (share sheet → print, or desktop) on A4 | ☐ | ☐ | |
| B4 | Edit next day: add and remove a line; confirmed → draft; re-confirm | ☐ | ☐ | |
| B4 | Approve: approval time shown; both dates on detail and PDF | ☐ | ☐ | |
| B5 | Make bill, then enter weight `180.250` for the pipe in the bill draft; total updates | ☐ | ☐ | |
| B5 | In the bill draft, remove a line and add an extra item; the quotation is unchanged | ☐ | ☐ | |
| B5 | Walk-in: New bill from Home, weigh, tick, issue; PDF has no quotation number | ☐ | ☐ | |
| B5 | Bill confirmation: tick required; bill PDF has bill no., weights, no images; quotation now locked | ☐ | ☐ | |
| B5 | Owner cancels bill with reason; quotation back to approved | ☐ | ☐ | |
| A6 | Next morning: a 16-day-old seeded draft is gone, approved ones remain | ☐ (dashboard) | | |
| B6 | Push notification arrives for a new enquiry (iPhone: installed app only) | ☐ | ☐ | |
| B6 | Convert enquiry → draft quotation with customer filled | ☐ | ☐ | |
| B7 | Airplane mode: chip turns red; create a quotation; PROVISIONAL shown; catalog still browsable | ☐ | ☐ | |
| B7 | Back online: syncs, real number appears, no duplicate | ☐ | ☐ | |
| B7 | Weak network (Chrome DevTools "Slow 3G" on desktop, or a weak spot): amber chip, app still works | ☐ | ☐ | |
| B7 | Same quotation edited on two phones (one offline) → conflict screen, choose one | ☐ | ☐ | |
| C4 | Website form from a phone → enquiry in staff inbox | ☐ | ☐ | |
| C6 | Website on 4G: fast, readable, WhatsApp button opens chat | ☐ | ☐ | |
| Go-live | Every staff phone installed, logged in, notifications on | ☐ | ☐ | |
