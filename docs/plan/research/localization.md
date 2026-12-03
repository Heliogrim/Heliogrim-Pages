# Research: Localisation

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/localization.md) and [work packages](../work/localization.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W52.0 (ICU status and footprint spike), W52.1 (design), W52.2 and W52.3 (implement, CLI), Q52.1 and Q52.2. Rulings of 2026-11-08 stand: ICU with trimmed data; in-house Fluent-like subset kept MF2 compatible. The ICU MF2 preview status is reused from [research-editor-quality](../sources/research-editor-quality.md) (section 7) and only rechecked here. Font shaping and fallback internals belong to [vector-ui-uikit](vector-ui-uikit.md) (research); this page only covers what localisation needs from them. Skipped: speech and audio localisation (see audio), machine translation services.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Message syntax | MF2 data model and `.match` semantics as the compatibility target | Fluent syntax as authoring model; own parser | ICU4C `message2::MessageFormatter` once it leaves preview | gettext `ngettext` as the only grammar model |
| Locale data | ICU (Unicode-3.0) with filtered data | Own extract of CLDR plural rules | Own CLDR compiler | Full ICU data file |
| Plural, gender, case | CLDR cardinal and ordinal categories with source-number operands | Fluent-style terms for case and gender | CLDR grammatical-case data | Hard-coded `n == 1` |
| Shaping, bidi, fallback | Isolates (FSI to PDI) around every runtime argument; per-script fallback chain | Pseudo-RTL for layout tests | Own bidi | Embeddings and overrides |
| Pseudo-localisation | Accent, expand, bracket, mirror (XA/XB model) | Length-stress variants | n/a | Real MT as a test |
| Pipeline | Stable namespace+key, source string kept as hint, gather, export, compile | PO or XLIFF interchange | Live hot-fix source (UE polyglot) | Source text as key |
| Runtime switching | Live switch via re-evaluable text history | Restart-only for game builds | n/a | Per-widget string caching |
| MMO text | NFC storage, UTS #39 skeleton for uniqueness, restriction level for names | Server-side filter on skeleton | Per-region legal filter lists | NFKC as the stored form |

## Message formats  (Serves: W52.0, W52.1, Q52.1)
- MF2 is now normative-stable: LDML Part 9 in CLDR 49 (tr35-79, 2026-10-21) states messages valid now stay valid, default functions are never removed, only those marked Draft may change. Defaults: `:string :number :integer :offset :currency :percent :unit :date :time :datetime`; selection via `.match` with mandatory `*` variant; Interchange Data Model with JSON schema.
- ICU's C++ status is unresolved by evidence: the user guide page still says "Technical Preview", LDML 45, ICU 75.1 and "functions will change", but the page is visibly stale (nav lists ICU 76 to 79); messageformat.unicode.org lists C++ in ICU4C as an implementation without a stability statement. W52.0 must read the ICU release notes and API status tags (`U_DRAFT`) directly.
- Fluent (Mozilla) is asymmetric: the translator adds selectors, so source stays simple. Plural variants use CLDR categories; terms with variants carry case (Polish nominative, genitive, accusative). Implementations are Apache-2.0 in JS, Python and Rust; no C++ implementation is named on the project page. Syntax 1.0 dates from April 2019, so it is stable but quiet.
- gettext: mature PO tooling and `Plural-Forms` expressions, but plural-only grammar and GPL tools; the PO file is useful as exchange format, the runtime library is not a fit. Page fetch failed (429), evidence `listed`.
- Fit: the owner ruling (Fluent-like subset, MF2-compatible) matches the evidence. MF2's stable status now makes "MF2 compatible" a concrete, citable target (data model + `.match`), not a moving one.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [1] LDML Part 9 MessageFormat 2 | CLDR 49, 2026 | abstract (first 100k chars of 222k) | Should | Normative compatibility target and stability policy |
| [2] ICU user guide MF2 | ICU docs | full (status lines) | Revisit | Preview wording, stale; recheck in W52.0 against release notes |
| [3] messageformat.unicode.org | 2026 | abstract | Can | Confirms ICU4C implementation exists, syntax examples |
| [4] Project Fluent | Mozilla, 2019 spec | abstract | Can | Authoring model and terms for case; Apache-2.0; no C++ implementation |
| [5] GNU gettext plurals | GNU manual | listed | Ignore | Plural-only grammar, GPL tooling; PO only as export format |

## Plural, gender, case, CLDR data  (Serves: W52.1, W52.2, Q52.2)
- CLDR plural categories: zero, one, two, few, many, other; rules checked in that order, first match wins, `other` implicit. Cardinal and ordinal are separate rule sets (English ordinals: one, two, few, other). Rules take a source number, not a value: "1.0" and "1.00" may differ, so the formatter must carry visible fraction digits. Explicit `0`/`1` cases override categories. Russian-family example from the spec: `one: n mod 10 = 1 and n mod 100 != 11`.
- Gender and grammatical case are not covered by plurals: Fluent expresses them as term variants chosen by the translator; UE as argument modifiers (plural/ordinal via CLDR, gender, Korean Hangul post-positions). Both avoid code-side inflection.
- ICU data is big untrimmed: ICU 64 `icudt64l.dat` is 27 MiB (11 MiB gzipped); biggest parts charset mappings 4.9, break dictionaries 2.8, collation tailorings 2.8, time zones 2.7, currencies 2.5 MiB. Build-time filters (`ICU_DATA_FILTER_FILE`, locale and feature filters, additive strategy, per-resource rules) trim it; `implicithan` collation cuts root collation 511 to 178 KiB. Size of a trimmed Heliogrim set is not measured (ICU 64 numbers are an older release, not transferable).
- Licence: ICU is Unicode License v3 (SPDX Unicode-3.0), MIT-like and permissive; some autoconf build files are GPL with exception, irrelevant to vendoring data and library.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [6] LDML Numbers, plural rules | CLDR, UTS #35 | abstract (first 100k chars of 150k; operand definitions not read) | Should | Authoritative category and rule model; implement from the rule strings |
| [7] ICU data build tool | ICU user guide | full | Should | Documents the trimming ruled in Q52.2; gives size levers |
| [8] ICU licence | GitHub | full | Should | Unicode-3.0, vendorable under owner policy |
| [4] Fluent terms | see above | abstract | Can | Case and gender as term variants |

## Bidi, scripts, font fallback  (Serves: W52.1, W42 text service)
- UAX #9 (Unicode 18, revision 52): wrap unknown-direction runtime arguments in FSI to PDI so `{user} commented` survives an Arabic name; isolates behave like one neutral character to surroundings; avoid LRE/RLE and overrides (security); max depth 125. This lands in the formatter: every argument slot gets an isolate by default.
- HarfBuzz (version 15.2.0 docs) does shaping and script-specific models; the manual page read does not confirm what it leaves out (bidi, fallback). Treat itemisation by script, bidi level and font as the text service's job (see [research-editor-quality](../sources/research-editor-quality.md) §3). Licence not stated on the page read; check the repository before vendoring.
- Per-script fallback chains and mirroring are uikit concerns; localisation supplies locale to script mapping and direction.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [9] UAX #9 Bidi | Unicode 18, 2026 | abstract (first 100k chars of 135k) | Should | Isolate rules for argument insertion |
| [10] HarfBuzz manual | 15.2.0 | abstract | Can | Shaping only confirmed; scope limits and licence need a check |

## Pseudo-localisation and length testing  (Serves: W52.2, W54 golden test)
- Android's pseudolocales are a shipped model: XA adds accents, pads with unaccented text and brackets each message unit; XB flips direction. Unaccented text exposes hard-coded strings; split brackets expose concatenation; padding exposes clipping; XB exposes missing mirroring and punctuation order bugs. Enabled in debug builds only.
- The 30 to 40% expansion in the topic page is not backed by a source read here; the Android page gives no figure. Treat it as a tunable.
- Pseudo-locale needs a message-aware transform (skip placeholders, markup), which argues for transforming the parsed message tree, not the output string.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [11] Android pseudolocales | Android docs | full | Should | Concrete, shipped checklist of what a pseudo-locale must catch |

## Pipelines, string tables, runtime switching  (Serves: W52.1, W52.3)
- UE FText: identity is namespace plus key, source string is the translation base; `LOCTEXT` macros; deterministic keys for imported data (since 4.22); string tables from C++, CSV or assets; `FTextFormat` with plural, ordinal, gender and Hangul modifiers; `INVTEXT`/`AsCultureInvariant` for text that must never be localised such as player names.
- Runtime: text histories rebuild for the active culture, precompiled formats recompile on culture change, watching widgets update. This is the mechanism to copy: a `Text` keeps key and arguments, not a rendered string.
- Hot fix: UE's `FPolyglotTextSource` adds translations at runtime without new `LocRes` files, useful for live MMO fixes.
- The gather, manifest and archive steps were not on the page fetched (the dashboard page returned no body); that part stays `listed` from memory notes in the topic page.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [12] UE text localisation | Epic docs | full (page body) | Should | Key identity, string tables, live switching, culture-invariant text |
| [13] UE Localization Dashboard | Epic docs | listed (empty body) | Can | Gather, manifest, archive, `.locres` flow unverified |

## MMO server-side text  (Serves: W52.1 scope question, see [networking-mmo](networking-mmo.md))
- Storage and identity: UAX #15 gives NFC as the stable, W3C-recommended form; composition is frozen since Unicode 3.1, so NFC output is stable across versions for assigned characters. K forms lose distinctions and "must not be blindly applied".
- Name uniqueness: UTS #39 (Unicode 18, rev. 34, 2026-08-27) skeleton: NFD, drop default-ignorables, map to confusables prototype, NFD again; equal skeletons mean confusable. Not stable across versions and not for display, so store the skeleton only as an index and rebuild on Unicode upgrades.
- Name admission: Identifier_Status Allowed/Restricted profile plus a restriction level; Highly Restrictive (Latin with Jpan, Hanb or Kore) or Moderately Restrictive (Latin plus one recommended script, excluding Cyrillic and Greek) are natural fits. Mixed-script detection uses resolved script sets. ZWJ/ZWNJ are Restricted since Unicode 15.
- Comparison for case-insensitive lookup: UAX #31 identifier caseless match (NFD, then NFKC_Casefold, ignoring default-ignorables), applied to the located identifier only.
- Display: isolates (above) around names and chat; strip bidi overrides from user input.
- Chat filtering: no standard; filtering should run on the skeleton or NFKC_Casefold form so evasion by lookalikes or width tricks is caught. No primary evidence for word-list approaches was collected.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [14] UTS #39 Security Mechanisms | Unicode 18, 2026 | abstract (first 100k chars of 105k) | Should | Skeleton, restriction levels, identifier profile for names |
| [15] UAX #15 Normalization | Unicode 18, 2026 | abstract | Should | NFC storage and stability guarantee |
| [16] UAX #31 Identifiers | Unicode 18, 2026 | abstract (first 100k of 111k) | Should | Caseless matching and profile rules |

## Tension with rulings
None. Q52.1 ruled in-house now; the finding that LDML Part 9 is stable (CLDR 49) strengthens the MF2-compatibility goal but does not make ICU C++ production-ready. Revisit only if W52.0 shows ICU C++ MF2 without `U_DRAFT` status.

## Gaps
- ICU4C MF2 API stability tag and ICU release number not verified; ICU guide page is stale.
- Trimmed-ICU size for Heliogrim locales (en, pl, ar, ja plus pseudo) unmeasured; needs W52.0 on clang-cl.
- CLDR operand definitions (n, i, v, w, f, t, c, e) and grammatical case/gender data (CLDR units/grammar) not read in body.
- UE gather/manifest/archive flow, Unity and Godot localisation, Valve or Riot chat-filter practice not read; 30 to 40% expansion figure unsourced.
- HarfBuzz licence and its precise non-goals (bidi, fallback) unconfirmed from the page read; gettext page returned 429.

## Sources
1. Unicode. LDML Part 9: MessageFormat (UTS #35), CLDR 49, 2026. https://www.unicode.org/reports/tr35/tr35-messageFormat.html (Unicode-3.0)
2. ICU. MessageFormat 2 user guide. https://unicode-org.github.io/icu/userguide/format_parse/messages/mf2.html
3. Unicode. MessageFormat 2 site. https://messageformat.unicode.org/
4. Mozilla. Project Fluent. https://projectfluent.org/ (Apache-2.0 implementations)
5. GNU. gettext, plural forms. https://www.gnu.org/software/gettext/manual/html_node/Plural-forms.html (GPL tools, LGPL runtime, unverified)
6. Unicode. LDML Part 3 Numbers, language plural rules (UTS #35). https://www.unicode.org/reports/tr35/tr35-numbers.html#Language_Plural_Rules
7. ICU. Customizing ICU's data build. https://unicode-org.github.io/icu/userguide/icu_data/buildtool.html
8. ICU. LICENSE (Unicode License v3). https://github.com/unicode-org/icu/blob/main/LICENSE
9. Unicode. UAX #9 Bidirectional Algorithm, Unicode 18. https://www.unicode.org/reports/tr9/
10. HarfBuzz. Manual 15.2.0. https://harfbuzz.github.io/ (licence unconfirmed)
11. Android. Test your app with pseudolocales. https://developer.android.com/guide/topics/resources/pseudolocales
12. Epic Games. Text Localization in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/text-localization-in-unreal-engine
13. Epic Games. Localization Dashboard. https://dev.epicgames.com/documentation/en-us/unreal-engine/localization-dashboard-in-unreal-engine
14. Unicode. UTS #39 Unicode Security Mechanisms, 18.0.0 rev. 34. https://www.unicode.org/reports/tr39/
15. Unicode. UAX #15 Normalization Forms, rev. 58. https://unicode.org/reports/tr15/
16. Unicode. UAX #31 Identifiers and Syntax, rev. 45. https://www.unicode.org/reports/tr31/
