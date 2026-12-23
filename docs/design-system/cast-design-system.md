# CAST design system

## Document control

- Ticket: CAST-30 / CAST-PLAN-02 (design system and responsive application shell)
- Repository: `hemant-zangoh/friendly-fiesta`
- Status: implemented from the written Plane UI prompts; Figma pixel comparison pending
- Source of truth: Plane project `ce51dab5-1de9-4132-98ab-a7df86606770`
- Design exports: the four referenced PNG exports and the visual audit were **not** supplied with this task

## Token source and provenance

All visual values in `frontend/src/shared/tokens.css` are provisional. They
were derived from the written Plane UI prompts for CAST-30:

- Sign-in state: green gradient brand rail on the left, cream form pane on the right.
- Candidate welcome: candidate header, large welcome card, summary and rules beneath.
- Interviewer dashboard: recruiter shell, four metric cards, recent assessments, review CTA.
- Background check list: filters above candidate rows with progress and row actions.

No Figma file, PNG export, or visual audit was available in this checkout, so
no token value claims pixel parity. When the exports are attached, reconcile
palette, spacing, type, focus, and motion values against them and update this
document with measured geometry before claiming visual parity.

## Token groups

| Group | Variables (prefix `--cast-`) | Notes |
| --- | --- | --- |
| Brand | `brand-green-950/900/700/600`, `brand-rail` | Green gradient used by the sign-in rail and primary actions |
| Neutral | `cream-50`, `cream-100`, `surface`, `border`, `ink-900`, `ink-700` | Cream panes and ink text per the prompts |
| Semantic | `text`, `text-muted`, `action`, `action-hover`, `action-contrast`, `danger`, `focus-ring` | Target WCAG 2.2 AA contrast (>= 4.5:1 body text) |
| Spacing | `space-1`..`space-8` | 4px base scale |
| Type | `font-sans`, `text-xs`..`text-2xl`, `leading-tight/normal` | System-first stack until a licensed brand font is approved |
| Shape | `radius-sm/md/lg`, `shadow-card` | Card and dialog elevation |
| Focus | `focus-width`, `focus-offset` | Visible focus ring on every interactive element |
| Motion | `motion-fast/base/ease` | Short transitions; reduced to ~0 under `prefers-reduced-motion` |
| Shell geometry | `shell-header-height`, `shell-sidebar-width` | Provisional until the visual audit arrives |

## Shared primitives

Implemented in `frontend/src/shared/ui.tsx` and styled in `ui.css`:

- `Button` — `primary`/`secondary` variants; real `<button type="button">`; visible focus.
- `Card` — sectioned surface with an accessible title.
- `LoadingState` — `role="status"` live region; explicit loading is never silent.
- `EmptyState` — explicit empty messaging with an optional action.
- `ErrorState` — `role="alert"` region with optional retry action.
- `Dialog` — `role="dialog"` + `aria-modal`, labeled by its title, initial focus
  on the first focusable control, Tab/Shift+Tab trap, Escape dismissal, and
  focus restoration to the trigger on close.

## Shell geometry and responsive behavior

`frontend/src/features/recruiter/shell/RecruiterShell.tsx` owns a responsive
application shell: header landmark, `nav` landmark with `aria-current="page"`
on the active route link, and a `main` content region.

- Desktop (> 1024px): fixed-width left sidebar (264px) and header bar.
- Tablet (<= 1024px): narrowed sidebar (208px).
- Mobile (<= 720px): sidebar collapses into a horizontally scrollable nav row
  beneath the header.

Navigation entries carry role visibility flags; entries whose `roles` do not
include the active role are not rendered. Real role derivation and route
wiring land with later feature tickets.

## Fallback behavior

- If branding configuration is absent, the shell renders the placeholder
  brand name; no design example data is shipped as product data.
- Dashboard metrics and recent assessments render from named fixtures
  (`DASHBOARD_FIXTURE`) until the summary endpoint is bound by a later ticket.
- Loading, empty, error, and unavailable states are explicit and testable;
  none of them render as blank space.
- `prefers-reduced-motion` collapses all transitions and animations.

## Pending parity record

| Item | State |
| --- | --- |
| Token reconciliation vs Figma PNGs | Pending — exports not supplied |
| Visual audit geometry review | Pending — audit not supplied |
| Pixel comparison screenshots | Pending — requires supplied exports |
| Keyboard/dialog/reduced-motion checks | Verified in this ticket (Vitest + manual review) |
