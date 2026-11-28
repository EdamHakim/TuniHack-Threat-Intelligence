# F6 — Ranked list + explanation panel (RASSAD UI) — plan

Status: draft for confirmation · 28 Nov 2026 · Issue: F6 (FRONTEND, Must)
Product truth: [PRODUCT.md](../../../PRODUCT.md) · Contract: [DESIGN.md §5](../../DESIGN.md) · Shapes: `src/tunihack_ti/api/schemas.py`

## 1. Job and audience
- **Who:** the SME IT lead at a laptop, plus the jury watching on a projector. The mode is **Operate**: scanning, comparing and understanding come before decoration.
- **Job:** "Which threat to products like mine should I deal with first, and why should I believe that?"
- **Success:** within 5 seconds they see the top 20 for their profile. One click (or ↓) opens a panel that answers *why this rank* with numbers, sources and dates.

## 2. Direction: "the watch room"
- **Thesis:** RASSAD means *the watcher*. The screen is a quiet radar room. The ranked list is the scope readout, and the panel is the dossier on the blip you selected. We refuse the stock SaaS dashboard (KPI tiles, sidebar nav, donut charts).
- **Own world** (the brand swatch as the authority, heliopt as the finish):
  - Ground: near-black navy `#07111D`, with surfaces in deep navy `#10263F` and raised surfaces in mid navy `#1B3A5A`. Text is ice `#F0F4F8`, with muted text at about 60% ice.
  - Accent: teal `#34D1BF`, used only for focus, selection, likelihood and live state. KEV-confirmed red (`#FF5D5D`) appears only for the "confirmed by CISA" state, and amber for *contested*.
  - Colour strategy: **restrained** (neutrals plus one accent), because this is an Operate surface.
  - Cards use the heliopt "double bezel": a 1px outer hairline, a 6px gap, then an inner rounded surface with a faint teal edge glow on the selected card only. The nav is a pill. Labels are small uppercase with 0.12em tracking. Sections inside the panel are numbered `01–05`, like heliopt's step list.
  - Type: **Geist** for UI and **Geist Mono** for CVE IDs, scores and dates, so numbers line up in tabular figures. Both are self-hosted (`@fontsource-variable/geist`, `…/geist-mono`) so the offline demo never falls back to another font.
  - Backdrop: a fixed, slow teal **radar sweep** (a conic gradient plus 3 range rings and a faint grid) behind the content, at about 8% intensity. Selecting a story drops a blip that pings once. With `prefers-reduced-motion`, the sweep is still and there is no ping.
- **Signature moment:** the **score equation** at the top of the panel, `likelihood 0.62 × relevance 1.00 × momentum 1.20 = 0.74`. Each factor is a mono number with its own thin bar, and on selection the factors settle in left to right (200 ms stagger). It is the one place the ranking logic becomes visible.

## 3. Layout (desktop ≥ 1024px)
```
┌ pill nav: [◉ RASSAD]  profile ▾ (3 presets / Global)  ⟨As of 12 Mar 2025⟩  EN|FR ┐
├──────────── list (≈42%) ─────────────┬──────────── panel (≈58%) ───────────────┤
│ THREATS TO PRODUCTS LIKE YOURS · 20  │ [CONTESTED banner, if any]              │
│ [For your products] [Global watch]   │ 01 Score  — equation + 3 factor bars    │
│ 01  Langflow RCE…  CVE-2025-3248     │ 02 Why it ranks here — top 3 reasons    │
│     ▮▮▮▮▯ 0.74  ⬤Emerging  ◆Langflow│ 03 Products like yours — matched fams   │
│ 02  …                                │ 04 Source timeline — vertical, dated    │
│ …(keyboard listbox, ↑↓ / j k)        │ 05 Public pages — external links        │
└──────────────────────────────────────┴─────────────────────────────────────────┘
```
- **List row:** rank in large mono, title (2-line clamp), CVE ID in mono, a score bar plus value, then chips for matched families, *Emerging* and *Contested*. The selected row gets the teal bezel glow and the others dim slightly.
- **Tabs:** *For your products* (`stories`) and *Global watch* (`global_watch`). Global-watch rows are shown low and muted, with the reason "not in your products" (acceptance case 2).
- **Global profile** (no preset): the list uses `GlobalRankResponse.cves` (CVE rows with no families). The panel hides section 03 and the timeline shows the CVE alone until `/stories` covers it.
- **Panel sections:**
  1. **Score:** the equation (signature) and the *contested* banner when `contested` is set, which reads "CVSS, EPSS and RASSAD disagree strongly on this one."
  2. **Why it ranks here:** the top 3 `ReasonCode`s. Each is a sentence from `reason.<code>` (EN/FR) with `{value}` filled in, a ▲/▼ direction, and a footnote `source · date` such as `EPSS 0.42 · FIRST · 12 Mar 2025`. A `null` value renders "unknown".
  3. **Products like yours:** matched families with their criticality tag (internet-facing, internal or dev-only).
  4. **Source timeline:** `members` sorted by `first_seen`, as a vertical rail with kind icons (CVE, advisory, PoC, KEV). The lead-time line is computed client-side from member dates, e.g. "first seen in CERT-FR, 4 days before NVD". KEV members are red.
  5. **Public pages:** member URLs. PoC links show metadata only (repo URL and date), never code.
- **Mobile (< 1024px):** a full-width list. Selecting a row opens the panel as a full-screen sheet with a back button, and Esc closes it.

## 4. States and ranges
- Data range: 0–20 stories plus 0–N global watch, 0–3 reasons each, 1–8 timeline members, 0–5 matched families.
- **Loading:** skeleton rows and a skeleton panel, with the radar sweep still visible. There is no spinner.
- **Empty:** "No new threats to products like yours on this day." The panel shows its empty state.
- **Error:** an inline `role="alert"` with a retry button. Nothing else breaks.
- **Unknown:** any null value or date shows "unknown" in muted italic and is never imputed.
- **Selection:** the first story is selected by default. The selected ID is kept in the URL hash (`#story=…`) so the video and Time Machine can deep-link to it.
- **Unknown reason code:** a fallback template `reason._fallback` renders `{code}: {value}`, so a new model code never crashes the UI.

## 5. Constraints
- All strings go in `en.json` and `fr.json`. The wording is "threat to watch" or "priority", never "detected" or "vulnerable".
- Never show data after `as_of`. The date chip is read-only in F6, and F8 drives it later.
- a11y: the list is a `listbox` and each row an `option` with `aria-selected`. The panel is `aria-live="polite"` on its heading only. Contrast is ≥ 4.5:1 for text, and teal on navy is checked. Focus rings are teal.
- No new UI framework: plain CSS with custom properties in `index.css`. The only new dependencies are the two self-hosted font packages, so the offline demo keeps its fonts.

## 6. Implementation steps
Work on a fresh branch from `main` (`feature/6-explanation-panel`). The current branch is the model branch and has its own uncommitted changes.

1. **Rebrand to RASSAD:** `index.html` `<title>`, `app.title` and tagline in `en/fr.json`, README H1. Add the logo as an inline SVG component (shield plus eye, redrawn from the brand tile).
2. **Synthetic fixture in the stub:** `data/fixtures/stories.synthetic.json` with about 25 stories covering all four acceptance-case shapes, contested and emerging flags, null values and a 5-member timeline. IDs are prefixed `SYN-` and every member `source` is `"synthetic"`, so nobody can mistake it for real data. `/rank` and `/stories/{id}` serve it until F3/F5 replace them, with no change to the response shapes. Add a pytest that the fixture validates against `RankResponse` and `StoryDetail`. **Tell the backend owner before merging** (DESIGN §5 rule).
3. **Agree reason codes with ML 1:** propose `epss`, `epss_trend`, `poc_count`, `ssvc_automatable`, `ssvc_technical_impact`, `advisory_count`, `vendor_kev_count`, `cwe`, `ai_stack`, `not_in_profile`. Add `reason.<code>` EN/FR templates plus `reason._fallback`.
4. **Foundation:** tokens, fonts and the radar backdrop in `index.css`; `web/src/api.ts` with TS types mirroring `schemas.py` and one `getJson` helper.
5. **Shell:** pill nav with the logo, a profile switcher (presets plus Global), the as-of chip and the EN/FR toggle.
6. **Ranked list:** tabs, rows, keyboard navigation, URL-hash selection, and the loading, empty and error states.
7. **Explanation panel:** the five sections, the score-equation animation, the contested banner and the timeline lead-time line.
8. **Responsive and a11y pass:** mobile sheet, reduced motion, contrast check, FR strings.
9. **Verify:** `npm run build && npm run lint`, then `uv run pytest`. Check desktop and mobile in the browser against this plan, and set F6 to 🟨 → ✅ in `FEATURES.md`.

## 7. Open decisions (not for the builder to invent)
- The final reason-code list and value units belong to ML 1 (step 3).
- The family to criticality mapping in section 03 needs the profile's tags in `/rank`. Today `matched_families` is `string[]`, so either the frontend joins it with `GET /profiles` (the default, no contract change) or the backend adds the tag.
- A real logo SVG from the designer, if one exists. Otherwise the redrawn one stays.
