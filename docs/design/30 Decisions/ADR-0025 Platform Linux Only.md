---
title: ADR-0025 Platform Linux Only
aliases: [ADR-0025, Platform: tess-shell and the config app are Linux-only]
type: adr
status: accepted
owner: phil
created: 2026-11-28
updated: 2026-11-28
tags: [adr, platform]
---

# ADR-0025: Platform: tess-shell and the Config App Are Linux-Only

## Context

Earlier notes left macOS and Windows open "when there is a strong way to test them" (maintainer, 2026-11-08, [tess-utils Brief](../00%20Home/tess-utils%20Brief.md)) and said they were "not v1" ([Testing Strategy](../60%20Quality/Testing%20Strategy.md)). The maintainer settled it on 2026-11-28, stated in chat and relayed by the Orchestrator.

## Decision

Accepted by the maintainer on 2026-11-28: `tess-shell` and the configuration application are Linux-only (KDE Plasma on Wayland). Only `tess-ui` and `tesserae-engine` (tre) are cross-platform.

## Consequences

- No macOS or Windows CI, builds or shims for the shell and the configuration application.
- The toolkit's own cross-platform support stays as it is.
- Statements that left macOS and Windows open are corrected in [tess-utils Brief](../00%20Home/tess-utils%20Brief.md), [Testing Strategy](../60%20Quality/Testing%20Strategy.md) and [Vault Reference](../00%20Home/Vault%20Reference.md); [Orchestration Log](../00%20Home/Orchestration%20Log.md) keeps its history.
- X11 remains an explicit decision, not an assumption ([Vault Reference](../00%20Home/Vault%20Reference.md)).

## Links

[V1 Scope](../10%20Vision/V1%20Scope.md) · [Testing Strategy](../60%20Quality/Testing%20Strategy.md) · [Vault Reference](../00%20Home/Vault%20Reference.md) · [tess-utils Brief](../00%20Home/tess-utils%20Brief.md)
