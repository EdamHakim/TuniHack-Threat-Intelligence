# My profile setup (no login): design

Date: 2026-11-29. Extends F1 (company profile). Size: small change.

## Intent

Make the prototype feel like a product a real organisation keeps coming back to. A first-time visitor says what kind of organisation they are, ticks the product families they use, and lands on a ranking for their own profile. On every later visit, their profile is already there.

## Goals

- A first-visit setup screen: pick an organisation type, then tick families.
- The profile survives page reloads and server restarts.
- The profile can be edited or reset from the header at any time.

## Non-goals

- No login, accounts or server-side user storage.
- No new organisation types beyond the three frozen presets (option (b), extra starter types, is left for after the deadline).
- No change to the backend, `config/profiles.yaml`, the evaluation or What-if editing.

## Anti-goals (a failure even if it works)

- Asking for versions, hostnames, exposed systems or config: that turns the profile into an audit (Smart Auditing track).
- Storing personal data, including an organisation name.
- Hard-coded UI strings.

## Constraints

- Feature freeze at 06:00 on 29 Nov 2026; Stretch work is allowed after 04:00.
- Profiles created through `POST /profiles` live only in server memory, so the browser must keep the family list itself, not just the id.
- `POST /profiles` returns 409 for an id that already exists, so each load posts a fresh `mine-…` id.
- All text in `web/src/i18n/en.json` and `fr.json`.

## Approaches

1. **Frontend only, saved in the browser (chosen).** Reuses `WhatIf.tsx` and `POST /profiles`; no backend change; fits in the time left.
2. Server-side user store (Postgres or a file). Rejected: needs accounts and personal data, which the user ruled out, and does not fit before the freeze.
3. Skip the organisation-type step. Rejected: the user chose to keep the "what kind of organisation are you?" step (option (a)).

## Design

- **First visit** (nothing saved): a setup screen replaces the ranking.
  1. "What kind of organisation are you?": four cards, the three presets plus "Start from scratch".
  2. "Tick the product families you use": the existing `WhatIf.tsx` grid with criticality per family, pre-filled from the chosen card.
  3. "Save": writes the asset list to `localStorage` and opens the ranking on that profile.
- **Return visit**: on load, the saved assets are posted to `POST /profiles` with a fresh `mine-…` id. The dropdown lists "My profile" first; presets and Global stay.
- **Edit later**: a "My profile" button in the header reopens the grid; saving overwrites the stored list; "Reset" clears it and shows the setup screen again.
- **No storage** (private mode): `localStorage` access is wrapped in try/catch; setup still works for the visit.
- **Deep links win**: a URL hash naming a profile skips the setup screen, so shared links and the demo still open where they point.

## Left to the builder

- Exact layout and copy of the cards and buttons.
- Whether the setup screen is a separate component or a mode of `App.tsx` (a separate `Setup.tsx` is preferred).

## Verification

No frontend test runner exists. Check by hand in the browser preview: first visit, save, reload, server restart, edit, reset, French UI. `uv run pytest` stays green.
