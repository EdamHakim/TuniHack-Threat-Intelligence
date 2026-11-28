# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
The IT lead of a Tunisian SME: one person, no security team, no budget for commercial tools. Every morning they get 100+ new CVEs and advisories, and sorting by CVSS gives them dozens of "critical" items with no way to choose. Secondary audience: the TuniHack 12.0 jury, who watch a video of at most 3 minutes and the live demo.

## Product Purpose
RASSAD gives a short, ranked and explained list of the threats to address first for the product families a reader uses, plus emerging trends. It ranks new CVEs by how likely they are to be added to CISA KEV within 90 days. Success means the top 20 beats sorting by CVSS and by EPSS on precision@20, and every rank can be explained.

## Positioning
It warns you before CISA does. The Time Machine replays any past day using only the data that existed that day, so "we flagged this N days before CISA" is evidence, not a claim.

## Operating Context
A single-page web app (React + Vite) on a FastAPI backend that ranks each day from the snapshot and caches the result. The demo runs offline from a frozen snapshot. Reading is done on a laptop, often on a projector during the demo.

## Capabilities and Constraints
- Threat Intelligence track only: anticipate and prioritise threats from outside signals. Never classify a message, URL or file, audit code or configs, block anything, triage incidents or give remediation steps.
- The profile is a ticked list of product families, each tagged internet-facing, internal or dev-only. Three frozen presets: Tunisian e-commerce SME, AI startup, Accounting office.
- Every fact shows its source and date. Missing data shows as "unknown" and is never filled in.
- Reason codes come from the model (SHAP, once F4 lands; until then EPSS, matched product families and the AI-stack tag). The backend sends codes and values; the frontend renders sentences from templates.
- The UI is in English and French, and all strings live in `web/src/i18n/*.json`. Source texts stay in their own language.
- K = 20 everywhere.

## Brand Commitments
- Name: **RASSAD**, used everywhere (UI, README, report, video). The Arabic name is not used.
- Tagline: "AI-Powered Threat Intelligence".
- Logo: a teal eye inside a shield outline, on a deep navy rounded tile.
- Brand colours: deep navy, teal, mid navy and an ice-white neutral.
- Visual reference the user made binding: the futuristic dark style of heliopt.com.
- Wording: "threats to products like yours", "priority", "threat to watch". Never "you are vulnerable" or "threat detected".

## Evidence on Hand
Public data only: NVD, CVE.org, CISA KEV, Vulnrichment, FIRST EPSS, PoC-in-GitHub (metadata only), CERT-FR, ANCS/tunCERT. Evaluation numbers come only from `make evidence`. Until the model (F4) lands, the ranking uses EPSS as of the day as its likelihood; all stories are real CVEs from the snapshot. There are no testimonials, customers or users to cite.

## Product Principles
1. Explain every rank: a number without its reasons, source and date is not shown.
2. Point in time: nothing on screen may come from after the selected day.
3. Short beats complete: the top 20 for your products comes first, and everything else is secondary.
4. Honest about gaps: "unknown" and misses are shown, never hidden.

## Accessibility & Inclusion
Bilingual EN/FR. Must work on a projector, at high contrast. Respect reduced motion. Full keyboard navigation of the ranked list.
