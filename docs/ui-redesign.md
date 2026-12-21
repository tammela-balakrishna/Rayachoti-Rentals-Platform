# Rayachoti Rentals UI redesign
## Baseline audit
- The homepage hero occupied too much of the mobile viewport, with redundant calls to action and duplicated upcoming-vacancy controls.
- Header navigation displayed many secondary features at once; role destinations and notification badges competed for space.
- Advanced filters, property cards, and nested layouts used inconsistent spacing and visual hierarchy.
- Owner plan cards and upgrade buttons could show hard-coded prices even if the pricing API was unavailable; listing and plan loading failed together.
- The existing secure auth flows, privacy controls, payment order creation, voice listing, property discovery, and chat implementations are reused.

## Implementation
- Shared Tailwind tokens, accessible surface/button/input/status styles, focus styles, language attribute, compact header, role-aware quick navigation and More menu.
- Search-first marketplace, removable applied filters, native advanced filter dialog (mobile bottom sheet), preserved supported list-to-map filters, actual inventory counts and clearer empty states.
- Responsive property cards and detail page, mobile contact action bar, CDN photo fallback, verification separate from paid placement.
- Shared authentication shell, six-step listing wizard and preview, actual server plan prices/limits, listing search/status filtering, separate fetch outcomes, publish lock.
- Tenant and admin visual alignment, simplified trust/footer content and chat viewport reserved space.

## Verification
Run from frontend: TypeScript check, production build, image/itinerary/header tests, and existing browser scripts against mock servers. The responsiveness script covers 320, 360, 390, 430, 768, 1024, 1280, 1440, 1920px and landscape. GitHub CI captures screenshots; no production credentials are required. No backend, database schema, authentication contract or real payment changes.

## Scope
The six-step wizard retains in-memory form state; it does not persist unfinished drafts across reloads. Existing feature screens remain usable and are not all individually redesigned. Full translated copy, real-device testing, axe/Lighthouse checks and live production verification need separate validation. No production deployment. The first browser run identified horizontal overflow from a long locality name at 320px; the follow-up uses a narrow-screen single-column layout, wraps long locality names, simplifies primary filter labels, and keeps the native-dialog hidden placeholder contract in the regression test.
