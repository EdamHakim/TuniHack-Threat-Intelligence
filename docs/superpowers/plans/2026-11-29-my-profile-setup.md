# My profile setup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A first-visit setup screen (organisation type → tick families) whose result is saved in the browser and re-created on the server on every load, so a returning organisation lands on its own profile.

**Architecture:** Frontend only. A small storage module keeps the asset list in `localStorage`; a `Setup.tsx` screen reuses the `WhatIf.tsx` grid; `App.tsx` posts the saved assets to the existing `POST /profiles` under a fresh `mine-…` id on load and lists it first in the profile dropdown. No backend change.

**Tech Stack:** React + Vite + TypeScript, Tailwind v4, existing `postJson` / `getJson` in `web/src/api.ts`, i18n in `web/src/i18n/{en,fr}.json`.

**Spec:** `docs/superpowers/specs/2026-11-29-my-profile-setup-design.md`

## Global Constraints

- Families and criticality only: no versions, hostnames, organisation name or any free text.
- No hard-coded UI strings: every new string has a key in both `en.json` and `fr.json`.
- `config/profiles.yaml`, the backend and the evaluation are not touched.
- Every `localStorage` call is wrapped in try/catch; setup works without storage.
- Feature freeze 06:00, 29 Nov 2026.
- No frontend test runner exists: the check per task is `npm run build` in `web/` (type-check + bundle) plus the listed browser checks in the preview.

## Review Focus

1. **Stale `mine-…` id in the URL hash after reload**: the hash keeps last session's id, which the server no longer knows. Expected: open the fresh "My profile", not an error. (Task 3, check 3.)
2. **Corrupt or hand-edited `localStorage` value**: expected: treated as "nothing saved", setup shows, no crash. (Task 1, check 2.)
3. **A saved family later removed from the vocabulary**: `POST /profiles` returns 422. Expected: drop unknown families against `GET /families` before posting. (Task 3, check 5.)
4. **Deep link to a preset or Global on a first visit**: expected: the link opens; setup does not cover it. (Task 3, check 4.)
5. **Saving with zero families ticked**: expected: Save is disabled until at least one family is ticked. (Task 2, check 3.)

---

### Task 1: Saved-profile storage

**Files:**
- Create: `web/src/myProfile.ts`

**Interfaces:**
- Produces:
  - `export const MINE = 'mine-'` (id prefix)
  - `export function loadMine(): Asset[] | null`: `null` when nothing is saved, storage is blocked, or the value is not an array of `{family: string, criticality: Criticality}` with a known criticality.
  - `export function saveMine(assets: Asset[]): void`
  - `export function clearMine(): void`
  - Storage key: `tunihack.my-profile`.

- [ ] **Step 1: Implement the four exports.** Validate every parsed item (this is a trust boundary: the value can be edited by hand); drop invalid items, and return `null` if none remain.
- [ ] **Step 2: Check.** `cd web && npm run build` passes. In the preview console: `localStorage.setItem('tunihack.my-profile', '{bad')` then reload → no crash (verified after Task 3).
- [ ] **Step 3: Commit.** `feat(web): keep my profile's product families in the browser (#78)`

### Task 2: Setup screen

**Files:**
- Create: `web/src/Setup.tsx`
- Modify: `web/src/i18n/en.json`, `web/src/i18n/fr.json`

**Interfaces:**
- Consumes: `WhatIf` (`families`, `assets`, `edited`, `failed`, `onChange`, `onReset`) from `web/src/WhatIf.tsx`; `Profile`, `Asset` from `web/src/api.ts`.
- Produces: `export default function Setup(props: { presets: Profile[]; families: string[]; initial: Asset[] | null; onSave: (assets: Asset[]) => void; onCancel?: () => void }): JSX.Element`
  - `initial === null` → starts at step 1 (type cards); otherwise starts at step 2 with `initial` ticked (edit mode).
  - Step 1: one card per preset (label `t('profile.<id>')`) plus "Start from scratch" (empty list). Picking a card copies its assets and moves to step 2.
  - Step 2: `WhatIf` with `edited={false}`, `failed={false}`; buttons Back (to step 1), Save (disabled when no family is ticked), Cancel (only when `onCancel` is given).
- New i18n keys (en / fr): `setup.title` "Set up your profile" / "Configurez votre profil"; `setup.type` "What kind of organisation are you?" / "Quel type d'organisation êtes-vous ?"; `setup.scratch` "Start from scratch" / "Partir de zéro"; `setup.families` "Tick the product families you use. Families only: no versions, no systems." / "Cochez les familles de produits que vous utilisez. Familles uniquement : ni versions, ni systèmes."; `setup.back` "Back" / "Retour"; `setup.save` "Save my profile" / "Enregistrer mon profil"; `setup.cancel` "Cancel" / "Annuler"; `setup.reset` "Reset my profile" / "Réinitialiser mon profil"; `profile.mine` "My profile" / "Mon profil"; `mine.edit` "My profile" / "Mon profil".

- [ ] **Step 1: Add the i18n keys to both files.**
- [ ] **Step 2: Implement `Setup.tsx`** using the existing `pill` / card classes from `App.tsx`; reuse `WhatIf` as is.
- [ ] **Step 3: Check.** `npm run build` passes. (Browser checks after Task 3: cards fill the grid; Save disabled with zero ticks; FR strings show.)
- [ ] **Step 4: Commit.** `feat(web): add the first-visit profile setup screen (#78)`

### Task 3: Wire it into the app

**Files:**
- Modify: `web/src/App.tsx` (state near line 51, profiles effect near line 90, families effect near line 157, nav `<select>` near line 262, header buttons near line 347)
- Modify: `docs/FEATURES.md` (F1 section: one bullet for the saved profile)

**Interfaces:**
- Consumes: `MINE`, `loadMine`, `saveMine`, `clearMine` (Task 1); `Setup` (Task 2).

- [ ] **Step 1: State.** `mine: Asset[] | null` initialised from `loadMine()`; `mineId: string | null`; `setup: boolean` initialised to `loadMine() === null && !hashNamesPresetOrGlobal`, where a hash profile counts only if it is not a `MINE` id.
- [ ] **Step 2: Post on load and on save.** When `mine` and `families` are both loaded, filter `mine` to families in the vocabulary, `postJson('/profiles', { id: MINE + crypto.randomUUID().slice(0, 8), name: 'My profile', assets })`, add the result to `profiles`, set `mineId`. If the current `profileId` is `null` or starts with `MINE`, switch to the new id.
- [ ] **Step 3: Dropdown.** First option `mineId` labelled `t('profile.mine')`; exclude `MINE` ids from `presets` the same way `WHATIF` ids are excluded.
- [ ] **Step 4: Header.** A `mine.edit` pill opens `Setup` with `initial={mine}` and `onCancel`; `Setup` shows a `setup.reset` pill in edit mode, which calls `clearMine()`, sets `mine` to `null` and reopens step 1. `onSave` calls `saveMine`, sets `mine`, closes setup.
- [ ] **Step 5: Render.** While `setup` is true, render `Setup` in place of the main ranking area (the nav stays, so language and Global stay reachable).
- [ ] **Step 6: FEATURES.md.** Under F1 add: "A first-visit setup saves the ticked families in the browser; no login, no personal data."
- [ ] **Step 7: Browser checks** (preview, then `resize_window` mobile once):
  1. Empty storage → setup step 1; pick "Tunisian e-commerce SME" → grid pre-ticked; Save → ranking on "My profile".
  2. Reload → straight to "My profile", same families.
  3. Reload with the old `#profile=mine-…` hash after a server restart → "My profile" opens, no error.
  4. Empty storage and `#profile=ai-startup` → AI startup ranking, no setup screen.
  5. Storage holding an unknown family name → profile still posts (unknown dropped), no 422 in the network log.
  6. Edit → change a family → Save → ranking changes; Reset → setup step 1.
  7. FR toggle → every setup string in French; console has no errors.
- [ ] **Step 8: Run the repo checks.** `uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest` all pass (nothing in Python changed; proves no collateral damage).
- [ ] **Step 9: Commit.** `feat(web): open my saved profile on every visit (#78)`
