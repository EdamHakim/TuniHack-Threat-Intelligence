# Tailwind CSS Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace most of the hand-written classes in `web/src/index.css` with Tailwind utility classes in the components, so that the UI looks pixel-for-pixel the same before and after.

**Architecture:** Add Tailwind v4 through its Vite plugin. Move the design tokens from `:root` into a Tailwind `@theme` block, so utilities such as `bg-navy` and `text-teal` use the same values. Migrate one component at a time, deleting that component's section of `index.css` as you go. CSS that utilities express badly stays in `index.css` inside `@layer components`: pseudo-elements on range inputs and toggles, the timeline connectors, the radar backdrop, `@supports (appearance: base-select)`, the mascot state machine and the keyframes.

**Tech Stack:** React 19, Vite 6, TypeScript 5.8, `tailwindcss@^4` + `@tailwindcss/vite@^4`.

**Spec:** the user's request in chat, "switch from plain css to tailwind css". The styling intent is in the THESIS comment at the top of `web/src/index.css`, and that comment stays.

## Global Constraints

- **Timing.** The feature freeze is 29 Nov 2026 at 06:00 (AGENTS.md). This is a refactor with no user-facing change. Merge it only if every task passes visual parity before the freeze; otherwise park the branch until after the hackathon. A half-migrated `main` is worse than either end state.
- **No visual change.** Every state in the Parity Checklist below must look the same before and after. Any difference is a bug, not a design opportunity.
- **No new runtime dependencies.** `tailwindcss` and `@tailwindcss/vite` go in `devDependencies`. Do not add component libraries such as shadcn or daisyUI, or class-merging helpers such as `clsx`, `tailwind-merge` or `cva`. Conditional classes keep the template-literal pattern the code already uses.
- **Keep the exact breakpoints.** The current queries are `max-width` at 1180, 1023, 640 and 520 px. Use the variants `max-[1180px]:`, `max-[1023px]:`, `max-[640px]:` and `max-[520px]:`, never the default `sm`, `md` or `lg`, which sit at different widths and are mobile-first.
- **Keep the token names.** In `@theme`, use `--color-ground`, `--color-navy`, `--color-navy-2`, `--color-ice`, `--color-ice-2`, `--color-ice-3`, `--color-line`, `--color-teal`, `--color-teal-soft`, `--color-amber`, `--color-red`, `--radius-panel: 22px`, `--font-sans` (Geist Variable stack), `--font-mono` (Geist Mono Variable stack) and `--ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1)`. Copy the values from the current `:root`.
- **Bilingual UI.** No hard-coded strings are added. The i18n files are untouched.
- **Branch and commits.** Use the branch `chore/72-tailwind-migration` and the commit format `refactor(web): <summary> (#72)`. Open a GitHub issue first; this work is not in FEATURES.md. Commit locally and never push.
- **Docs.** Update the frontend row of the stack table in AGENTS.md and DESIGN.md to "Tailwind CSS v4" in the final task. Tailwind is not a model, API or dataset, so DISCLOSURE.md does not change.

## Parity Checklist (the test for every task)

The web app has no test runner and none is added. Each task's test is a screenshot of each state below, taken before the task (from `main`) and after, at the same viewport, in the Browser pane. Run the API and web servers with `.claude/launch.json`. Every state is reachable through the URL hash:

| # | State | How |
|---|---|---|
| P1 | Desktop list + story panel | 1440×900, `#profile=ecommerce-sme&asof=2025-07-01&story=CVE-2025-32724` |
| P2 | Map tab | P1, then click "Map" |
| P3 | What-if tab | P1, then click "What-if" |
| P4 | Time Machine playing with a CISA confirmation banner | P1, slide to a date with a KEV hit, toggle "Compare with CVSS" and "Show misses" |
| P5 | French | P1, then click "Français" |
| P6 | Loading and error states | stop the `api` server, reload, click "Try again" |
| P7 | Breakpoints | P1 at widths 1100, 900, 600 and 400 |
| P8 | Reduced motion | P1 with `prefers-reduced-motion: reduce` emulated (DevTools rendering panel) |
| P9 | Keyboard focus | Tab through nav → tabs → first rows; focus rings visible |

Also run, for every task: `npm run build` (must exit 0) and `npm run lint` (no new errors).

## Review Focus

1. **Preflight resets.** Tailwind's preflight zeroes list styles, heading sizes, button backgrounds and borders, and sets `img`/`svg`/`canvas` to `display: block`. Watch for `.reasons li::before`, the map legend, the `react-force-graph` canvas and the logo SVG shifting. Task 1 checks P1–P9 with no component changes at all, so a preflight regression is caught before any migration starts.
2. **`aria-selected` and `aria-pressed` styling.** Rows, tabs and Time Machine buttons are styled by ARIA state. Use the `aria-selected:` and `aria-pressed:` variants, and for parent-to-child cases (`.row[aria-selected='true'] .row__rank`) use `group` with `group-aria-selected:`. Checked by P1 and P4.
3. **Mobile sheet behaviour.** At ≤1023 px the panel becomes a full-screen sheet with a back button (`.panel__back`). Checked by P7 at 900 and 400.
4. **Reduced motion.** The final `@media (prefers-reduced-motion: reduce)` block must still win over every animation, including animations moved to `animate-*` utilities. Checked by P8.
5. **Longer French strings.** Pills and chips use `white-space: nowrap`, and the tabs fit their content. Checked by P5 at 1440 and 600.

---

### Task 1: Install Tailwind, move tokens into `@theme`, keep every class

**Files:**
- Modify: `web/package.json`, `web/package-lock.json` (via npm)
- Modify: `web/vite.config.ts` (add the `tailwindcss()` plugin before `react()`)
- Modify: `web/src/index.css:9-46` (tokens and base)

**Interfaces:**
- Produces: the theme tokens named in Global Constraints, usable as `bg-navy`, `text-ice-2`, `border-line`, `rounded-panel`, `font-mono` and `ease-out-expo`. The old `var(--teal)`-style names keep working until Task 7, because the `@theme` variables are aliased back onto them.

- [ ] **Step 1: Take the baseline.** On `main`, capture P1–P9 and save the images to the scratchpad. These are the reference for every later task.
- [ ] **Step 2: Install.** Run `npm install -D tailwindcss@^4 @tailwindcss/vite@^4` inside `web/`.
- [ ] **Step 3: Wire it up.** Import only Tailwind's `theme.css` and `utilities.css` layers at the top of `index.css` (below the THESIS comment), not the full `tailwindcss` entry: its preflight restyles every form control and `svg`, and the app's own base rules already do that job. Add the `@theme` block with the tokens. Replace the `:root` block with aliases (`--teal: var(--color-teal);` and so on) so existing rules don't change. Wrap all existing class rules in `@layer components` so utilities added later override them.
- [ ] **Step 4: Check parity.** Run P1–P9, build and lint. Expected: identical to the baseline. Fix any preflight differences in `index.css` (Review Focus 1), not in components.
- [ ] **Step 5: Commit.** `refactor(web): add tailwind v4 with the existing design tokens (#72)`

### Task 2: Shell, nav and room layout (`App.tsx`, `Logo.tsx`)

**Files:**
- Modify: `web/src/App.tsx`, `web/src/Logo.tsx`
- Modify: `web/src/index.css`. Delete the sections "nav (pill)" (except the `select` arrow data URI and the `@supports (appearance: base-select)` block, which stay) and "room layout", plus the shared helpers `.muted`, `.small` and `.sr-only` (use Tailwind's `sr-only`).

**Interfaces:**
- Produces: the custom utilities `@utility mono`, `@utility kicker`, `@utility chip`, `@utility btn` and `@utility meter` in `index.css`, with values copied from the current rules. The chip colour variants are written as `chip text-teal border-teal/35`. Later tasks use these utilities and do not redefine them.

- [ ] **Step 1:** Replace the `className` values in `App.tsx` and `Logo.tsx` with utilities, then delete the matching CSS.
- [ ] **Step 2:** Run P1, P5, P7 and P9, plus build and lint. Expected: identical to the baseline.
- [ ] **Step 3: Commit.** `refactor(web): move the app shell and nav to tailwind (#72)`

### Task 3: Ranked list and states (`RankList.tsx`)

**Files:** `web/src/RankList.tsx`. In `index.css`, delete the "ranked list" and "states" sections, but keep `@keyframes shimmer` as `--animate-shimmer` in `@theme`.

- [ ] **Step 1:** Migrate. For `.row`, use `group` plus `aria-selected:`, and `group-aria-selected:text-teal` on the rank number. Replace the `.row__title` clamp with `line-clamp-2`. For `.rank--muted`, use a conditional `opacity-72` on the rows.
- [ ] **Step 2:** Run P1, P5, P6, P7 and P9, plus build and lint.
- [ ] **Step 3: Commit.** `refactor(web): move the ranked list to tailwind (#72)`

### Task 4: Story panel (`StoryPanel.tsx`)

**Files:** `web/src/StoryPanel.tsx`. In `index.css`, delete the "panel" section except the `.tl` timeline `::before` connector rules and the `.reasons li::before` bullet, which stay in `@layer components`. `@keyframes settle` becomes `--animate-settle`.

- [ ] **Step 1:** Migrate. The score equation's staggered settle keeps its per-child `animation-delay`, set as an arbitrary value (`[animation-delay:120ms]`) or through the inline style the component already passes.
- [ ] **Step 2:** Run P1, P5, P7 at 900 and 400 (mobile sheet, Review Focus 3), and P8, plus build and lint.
- [ ] **Step 3: Commit.** `refactor(web): move the story panel to tailwind (#72)`

### Task 5: Time Machine (`TimeMachine.tsx`)

**Files:** `web/src/TimeMachine.tsx`. In `index.css`, delete the "time machine (F8)" section except the range input `::-webkit-slider-*` and `::-moz-range-*` rules and the `.toggle input` `::after` and `:checked` rules, which stay. `@keyframes tick-in`, `banner-in` and `pulse` become `--animate-*` theme entries.

- [ ] **Step 1:** Migrate. Use `aria-pressed:` for the play button. Express the 1180/640 media rules for `.tm__inner` and `.room--compare` with `max-[1180px]:` and `max-[640px]:`.
- [ ] **Step 2:** Run P4, P5, P7 and P8, plus build and lint.
- [ ] **Step 3: Commit.** `refactor(web): move the time machine to tailwind (#72)`

### Task 6: Trends, map and what-if (`TrendStrip.tsx`, `ThreatMap.tsx`, `WhatIf.tsx`)

**Files:** these three components. In `index.css`, delete the sections "AI-stack filter and burst strip (F11)", "live threat map (F9)" and "what-if profile edit (F12)".

- [ ] **Step 1:** Migrate. The `react-force-graph` canvas must keep its size; check Review Focus 1 on P2.
- [ ] **Step 2:** Run P1, P2, P3, P5 and P7, plus build and lint.
- [ ] **Step 3: Commit.** `refactor(web): move trends, map and what-if to tailwind (#72)`

### Task 7: Mascot, cleanup and docs

**Files:**
- Modify: `web/src/Mascot.tsx`. Its layout classes become utilities. The state machine selectors (`.mascot--idle .mascot__leg--l` and the others) and the five `mascot-*` keyframes stay in `@layer components`, because utilities can't express parent-state descendant selectors cleanly.
- Modify: `web/src/index.css`. Remove the `--teal`-style aliases from Task 1, rewrite the remaining `var(--x)` references to `var(--color-x)`, and keep the reduced-motion block last.
- Modify: `AGENTS.md` (stack table, frontend row) and `docs/DESIGN.md` (stack section): add "Tailwind CSS v4".

- [ ] **Step 1:** Migrate `Mascot.tsx` and clean up `index.css`. Expected end state: `index.css` holds only the THESIS comment, the `@import`, `@theme`, the custom `@utility` definitions, and the leftover `@layer components` rules named in Tasks 2–7.
- [ ] **Step 2:** `grep -n "^\.[a-z]" web/src/index.css`. Every class listed must be one of the leftovers named in Tasks 2–7, and each must still be used in a `.tsx` file.
- [ ] **Step 3:** Run the full P1–P9 check plus build and lint, and compare against the Task 1 baseline.
- [ ] **Step 4: Commit.** `refactor(web): finish the tailwind migration and update the stack docs (#72)`
