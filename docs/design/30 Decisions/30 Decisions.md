---
title: 30 Decisions
aliases: [Decisions, ADR Index]
type: moc
status: draft
owner: phil
created: 2026-10-25
updated: 2026-11-28
tags: [moc, adr]
---

# 30 Decisions

| ADR                                     | Decision                                                                            | Status                 |
|-----------------------------------------|-------------------------------------------------------------------------------------|------------------------|
| [ADR-0001 Shell Surface Strategy](ADR-0001%20Shell%20Surface%20Strategy.md) | Layer surfaces in tre (Option A)                                                    | accepted 2026-10-25    |
| [ADR-0002 Relationship to Tesserae UI](ADR-0002%20Relationship%20to%20Tesserae%20UI.md) | Depend on `tesserae-ui`                                                             | superseded by ADR-0006 |
| [ADR-0003 Process Model](ADR-0003%20Process%20Model.md) | One process, one event loop                                                         | accepted 2026-10-25    |
| [ADR-0004 Plasma Coexistence](ADR-0004%20Plasma%20Coexistence.md) | Coexist by default, replace per service with an ADR                                 | accepted 2026-10-25    |
| [ADR-0005 Global Shortcuts](ADR-0005%20Global%20Shortcuts.md) | KDE global-accel service                                                            | accepted 2026-10-25    |
| [ADR-0006 Shell Independent of Tesserae UI](ADR-0006%20Shell%20Independent%20of%20Tesserae%20UI.md) | Separate project on tre; no `tesserae-ui` dependency                                | accepted 2026-10-25    |
| [ADR-0007 Shell UI Layer](ADR-0007%20Shell%20UI%20Layer.md) | A small shell-owned view layer on tre                                               | accepted 2026-10-25    |
| [ADR-0008 Tesserae Expression Language](ADR-0008%20Tesserae%20Expression%20Language.md) | A separate expression-language library (TEL)                                        | accepted 2026-10-25    |
| [ADR-0009 D-Bus Client Library](ADR-0009%20D-Bus%20Client%20Library.md) | `dbus-fast` on a shared asyncio service thread                                      | accepted 2026-10-26    |
| [ADR-0010 Surface Shadows](ADR-0010%20Surface%20Shadows.md) | Shadows drawn inside the surface with a transparent margin                          | accepted 2026-10-27    |
| [ADR-0011 JSON Schema for Shell Files](ADR-0011%20JSON%20Schema%20for%20Shell%20Files.md) | JSON Schema generated from block and module declarations, for editors and the shell | accepted 2026-10-27    |
| [ADR-0012 Keeping the Shell Above Plasma Panels](ADR-0012%20Keeping%20the%20Shell%20Above%20Plasma%20Panels.md) | Ways to keep the Bar above a Plasma panel: KWin rules, a KWin script, others        | accepted 2026-10-27    |
| [ADR-0013 Control Interface](ADR-0013%20Control%20Interface.md) | One D-Bus interface for commands and the KWin script (A socket, B D-Bus, C both)    | accepted 2026-10-28    |
| [ADR-0014 Shell File Language](ADR-0014%20Shell%20File%20Language.md) | A structure-only data language of the shell's own, TDL, in place of YAML (A custom, B YAML, C KDL, D QML) | accepted 2026-10-29    |
| [ADR-0015 Render Binder](ADR-0015%20Render%20Binder.md) | A generic, table-driven binder turns the typed tree into tre nodes (Option A recommended) | accepted 2026-11-02 |
| [ADR-0016 Staged Development](ADR-0016%20Staged%20Development.md) | Coding starts in stages; rows are deferred to the milestone that needs them | accepted 2026-11-02 |
| [ADR-0017 Shared Utilities](ADR-0017%20Shared%20Utilities.md) | A `tess-utils` project for helpers shared by the shell and Tesserae UI, or defer (Option A recommended) | accepted 2026-11-03 |
| [ADR-0018 One Entry Form in tre](ADR-0018%20One%20Entry%20Form%20in%20tre.md) | tre takes one standard form per kind of value; the framework converts | accepted 2026-11-03 |
| [ADR-0019 Dependency Policy](ADR-0019%20Dependency%20Policy.md) | A third-party library only where building it would be a project of its own | accepted 2026-11-03 |
| [ADR-0020 Validation in Code](ADR-0020%20Validation%20in%20Code.md) | The shell validates in code; no `jsonschema` at run time | accepted 2026-11-03 |
| [ADR-0021 Audio Access](ADR-0021%20Audio%20Access.md) | The shell's own client for the PulseAudio native protocol; `pactl subscribe` as the fallback | accepted 2026-11-13 by the orchestrator (directive, Tier 1) |
| [ADR-0022 Default Stylesheet](ADR-0022%20Default%20Stylesheet.md) | What an absent `Appearance.Stylesheets` means: fall back to `[Default]` (recommended), warn, or refuse | accepted 2026-11-21 by the maintainer (option A) |
| [ADR-0023 Active Descendant Key](ADR-0023%20Active%20Descendant%20Key.md) | How a layout names the List a text field follows: an `Active_Descendant` key on `TextInput` (recommended), a module call, or Launcher only | accepted 2026-11-21 by the maintainer (option A) |
| [ADR-0024 tre Never Blocks Design](ADR-0024%20tre%20Never%20Blocks%20Design.md) | Layering rule: every visual parameter of tre is adjustable from Python through hooks; a gap is an engine request | accepted 2026-11-21 by the maintainer (option A) |
| [ADR-0025 Platform Linux Only](ADR-0025%20Platform%20Linux%20Only.md) | tess-shell and the config app are Linux-only; only tess-ui and tre are cross-platform | accepted 2026-11-28 by the maintainer |
