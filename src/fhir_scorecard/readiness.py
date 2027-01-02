"""The CMS-0057-F readiness report: what the two public files declare, before the API dates.

Payers and the vendors who build their APIs are preparing for the additional APIs CMS-0057-F
introduces. A reader preparing for that wants to know what a payer's public discovery files
already say about the machinery those APIs run on, and wants it without a verdict attached.
This page reports exactly that, from the observations the build already holds, and nothing more.

**It states only what the two public files show.** ``/metadata`` and
``/.well-known/smart-configuration`` are all this project requests. Every cell on the page is a
field of one of those documents, read by :mod:`fhir_scorecard.backend` (the same five-answer
vocabulary the endpoint pages use), or a count of those cells. Nothing is requested, exercised or
inferred, and an API that sits behind authentication cannot appear in either file.

**It grades nothing and decides nothing.** The APIs CMS-0057-F adds are not in force yet, so they
are not graded, and no letter, score, weight or finding on any other page is read from or changed
by this one. It makes no compliance determination: ``ROADMAP.md`` lists "compliance
determinations" under what this project does not do, and the page says so in its first screen.

**Regulatory statements are a closed list, and each one carries how it was checked.**
:data:`CLAIMS` holds every sentence the page says about the regulation. A sentence about the rule
is marked :data:`VERIFIED` only if it was read against the Federal Register text
(:data:`RULE_SOURCE`, retrieved :data:`VERIFIED_ON`); anything not read against it would be marked
:data:`UNVERIFIED`. ``tests/test_readiness.py`` fails if a quoted passage stops being present in
its repository file, if the page prints a regulatory sentence that is not in the list, and if a
verified claim loses its source. The rule text is not retained in this repository, so the
verification is dated and cited rather than reproducible from the tree.

**Absence is not a negative.** A document no vantage retrieved, or one that could not be read,
is counted in its own column and never as "not declared". A SMART field the document does not
contain is reported as absent, not as a refusal: ``token_endpoint_auth_methods_supported`` is
OPTIONAL in the retained SMART App Launch page.

**No date is invented.** The page carries the date of the run it was built from, the word
years only inside a listed claim or its status, and no other date.
"""

from __future__ import annotations

import html
import json
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from fhir_scorecard.backend import (
    ANSWERS,
    DECLARED,
    FIELD_ABSENT,
    NOT_LISTED,
    NOT_RETRIEVED,
    QUESTIONS,
    UNREADABLE,
    Answer,
    answers,
)
from fhir_scorecard.capability import CapabilityFacts, SmartFacts
from fhir_scorecard.grading import Scorecard
from fhir_scorecard.site import KIND_LABELS, Page

#: Site path of the report.
READINESS_PATH = "cms-0057-f"

#: Site path of the full implementation guide readiness matrix across all endpoint categories.
IG_READINESS_PATH = "ig-readiness"

#: Machine-readable JSON artifact for the full implementation guide readiness matrix.
IG_READINESS_API_PATH = "api/ig-readiness.json"

#: States an implementation guide readiness check can report, never merged.
IG_STATES: tuple[str, ...] = (DECLARED, NOT_LISTED, UNREADABLE, NOT_RETRIEVED)

_IG_CAPABILITY_CITATION = "https://hl7.org/fhir/R4/capabilitystatement.html"
_IG_SMART_CITATION = "https://hl7.org/fhir/smart-app-launch/conformance.html"
_IG_OBSERVATION_NOTE = (
    "What the endpoint's public CapabilityStatement and SMART discovery document declare about "
    "high-value healthcare implementation guides, observed on this run. Nothing here was "
    "exercised, and none of it changes any grade, score, or weight."
)


@dataclass(frozen=True)
class IgTrack:
    """One healthcare implementation guide family inspected across public discovery files."""

    key: str
    title: str
    short_label: str
    where: str
    citation: str


@dataclass(frozen=True)
class IgSignal:
    """One endpoint's observed public declaration state for one implementation guide track."""

    track: IgTrack
    state: str
    detail: str

    def as_json(self) -> dict[str, str]:
        return {
            "key": self.track.key,
            "title": self.track.title,
            "short_label": self.track.short_label,
            "where": self.track.where,
            "citation": self.track.citation,
            "state": self.state,
            "state_text": ANSWERS[self.state],
            "detail": self.detail,
        }


IG_TRACKS: tuple[IgTrack, ...] = (
    IgTrack(
        "davinci_drug_formulary",
        "Da Vinci PDex US Drug Formulary",
        "Drug Formulary",
        "CapabilityStatement conformance elements and InsurancePlan or MedicationKnowledge profiles",
        _IG_CAPABILITY_CITATION,
    ),
    IgTrack(
        "davinci_pas_pdex",
        "Da Vinci Prior Authorization and Payer Data Exchange (PAS, PDex, CRD, DTR)",
        "PAS / PDex / CRD / DTR",
        "CapabilityStatement conformance elements and PAS, PDex, or DTR operations",
        _IG_CAPABILITY_CITATION,
    ),
    IgTrack(
        "carin_bb",
        "CARIN Consumer Directed Payer Data Exchange (Blue Button)",
        "CARIN Blue Button",
        "CapabilityStatement conformance elements (carin-bb and C4BB profiles)",
        _IG_CAPABILITY_CITATION,
    ),
    IgTrack(
        "bulk_data",
        "FHIR Bulk Data Access and SMART Backend Services",
        "Bulk Data ($export)",
        "CapabilityStatement instantiates, implementationGuide, or $export, and SMART system/ scopes",
        _IG_SMART_CITATION,
    ),
)


def _all_canonicals(facts: CapabilityFacts) -> list[tuple[str, str]]:
    """Every declared conformance canonical, including ``CapabilityStatement.implementationGuide``."""
    return [
        *facts.conformance_profiles,
        *(("CapabilityStatement.implementationGuide", url) for url in facts.implementation_guides),
    ]


def _is_formulary_canonical(url: str) -> bool:
    lowered = url.lower()
    return any(
        marker in lowered
        for marker in ("davinci-drug-formulary", "drug-formulary", "usdf-", "/usdf/")
    )


def _formulary_resource_profiles(facts: CapabilityFacts) -> list[str]:
    found: list[str] = []
    for resource_type, canonicals in facts.resource_profiles:
        if resource_type in {"InsurancePlan", "MedicationKnowledge", "List", "Basic", "Location"}:
            for url in canonicals:
                if "formulary" in url.lower() or _is_formulary_canonical(url):
                    found.append(f"{resource_type} ({url})")
    return found


def _pas_pdex_tag(url: str) -> str | None:
    lowered = url.lower()
    if "davinci-pas" in lowered:
        return "PAS"
    if "davinci-crd" in lowered:
        return "CRD"
    if "davinci-dtr" in lowered:
        return "DTR"
    if "davinci-pdex" in lowered and not any(
        plan_net in lowered
        for plan_net in ("davinci-pdex-plan-net", "plan-net", "plannet", "drug-formulary")
    ):
        return "PDex"
    return None


def _is_carin_bb_canonical(url: str) -> bool:
    lowered = url.lower()
    return any(marker in lowered for marker in ("carin-bb", "/carin/", "c4bb"))


def _capability_guard(facts: CapabilityFacts) -> tuple[str, str] | None:
    if not facts.observed:
        return NOT_RETRIEVED, "no vantage retrieved the CapabilityStatement"
    if not facts.parsed or not facts.resource_type_ok:
        return UNREADABLE, facts.parse_error or "the document is not a CapabilityStatement"
    return None


def _formulary_signal(facts: CapabilityFacts) -> tuple[str, str]:
    refused = _capability_guard(facts)
    if refused is not None:
        return refused
    matched = [
        (element, url) for element, url in _all_canonicals(facts) if _is_formulary_canonical(url)
    ]
    resource_hits = _formulary_resource_profiles(facts)
    if not matched and not resource_hits:
        return NOT_LISTED, "no Da Vinci Drug Formulary canonical declared in conformance elements"
    elements = sorted({element for element, _ in matched})
    count = len({url for _, url in matched} | set(resource_hits))
    where = ", ".join(elements) if elements else "rest.resource profile"
    return DECLARED, f"{count} formulary declaration(s) in {where}"


def _pas_pdex_operations(facts: CapabilityFacts) -> list[str]:
    found: list[str] = []
    for owner, name, definition in facts.operations:
        bare = name.lstrip("$").lower()
        tag = _pas_pdex_tag(definition) if definition else None
        if tag is not None:
            found.append(f"${bare} ({tag})")
        elif bare in {"member-match", "questionnaire-package"}:
            found.append(f"${bare}")
        elif owner in {"Claim", "ClaimResponse"} and bare in {"submit", "inquire"}:
            found.append(f"{owner}/${bare}")
    return sorted(set(found))


def _pas_pdex_signal(facts: CapabilityFacts) -> tuple[str, str]:
    refused = _capability_guard(facts)
    if refused is not None:
        return refused
    tagged = [
        (element, tag, url)
        for element, url in _all_canonicals(facts)
        if (tag := _pas_pdex_tag(url)) is not None
    ]
    ops = _pas_pdex_operations(facts)
    if not tagged and not ops:
        return NOT_LISTED, "no Da Vinci PAS, PDex, CRD, or DTR canonical or operation declared"
    guides = sorted({tag for _, tag, _ in tagged})
    elements = sorted({element for element, _, _ in tagged})
    parts: list[str] = []
    if tagged:
        parts.append(f"{', '.join(guides)} in {', '.join(elements)}")
    if ops:
        parts.append("operations " + ", ".join(ops))
    return DECLARED, "; ".join(parts)


def _carin_signal(facts: CapabilityFacts) -> tuple[str, str]:
    refused = _capability_guard(facts)
    if refused is not None:
        return refused
    matched = [
        (element, url) for element, url in _all_canonicals(facts) if _is_carin_bb_canonical(url)
    ]
    if not matched:
        return NOT_LISTED, "no CARIN Blue Button canonical declared in conformance elements"
    elements = sorted({element for element, _ in matched})
    count = len({url for _, url in matched})
    return DECLARED, f"{count} CARIN Blue Button canonical(s) in {', '.join(elements)}"


def _bulk_smart_parts(smart: SmartFacts) -> list[str]:
    if not smart.observed or smart.not_served or not smart.parsed:
        return []
    system_scopes = [s for s in (smart.scopes or ()) if s.startswith("system/")]
    if not system_scopes:
        return []
    parts = [f"SMART system/ scopes ({len(system_scopes)})"]
    if "client_credentials" in (smart.grant_types or ()):
        parts.append("SMART client_credentials")
    return parts


def _bulk_signal(facts: CapabilityFacts, smart: SmartFacts) -> tuple[str, str]:
    parts: list[str] = []
    if facts.observed and facts.parsed and facts.resource_type_ok:
        guides = sorted(
            {
                element
                for element, url in _all_canonicals(facts)
                if "bulkdata" in url.lower() or "bulk-data" in url.lower()
            }
        )
        if guides:
            parts.append("Bulk Data canonical in " + ", ".join(guides))
        exports = sorted(
            {
                "server" if owner is None else owner
                for owner, name, _ in facts.operations
                if name.lstrip("$").lower() == "export"
            }
        )
        if exports:
            parts.append("$export operation on " + ", ".join(exports))
    parts.extend(_bulk_smart_parts(smart))
    if parts:
        return DECLARED, "; ".join(parts)
    refused = _capability_guard(facts)
    if refused is not None:
        return refused
    return NOT_LISTED, "no Bulk Data canonical, $export operation, or SMART system/ scope declared"


def ig_signals(facts: CapabilityFacts, smart: SmartFacts) -> tuple[IgSignal, ...]:
    """Evaluate all four healthcare implementation guide tracks for one endpoint."""
    by_key = {
        "davinci_drug_formulary": _formulary_signal(facts),
        "davinci_pas_pdex": _pas_pdex_signal(facts),
        "carin_bb": _carin_signal(facts),
        "bulk_data": _bulk_signal(facts, smart),
    }
    return tuple(IgSignal(track, *by_key[track.key]) for track in IG_TRACKS)


def ig_tally(
    cards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    *,
    kinds: tuple[str, ...] | None = None,
) -> tuple[int, dict[str, Counter[str]]]:
    """Count endpoints per implementation guide track and state, optionally filtered by kind."""
    out: dict[str, Counter[str]] = {track.key: Counter() for track in IG_TRACKS}
    total = 0
    for card in cards:
        if kinds is not None and card.kind not in kinds:
            continue
        facts, smart = declared.get(card.endpoint_id), smart_declared.get(card.endpoint_id)
        if facts is None or smart is None:
            raise ValueError(
                f"no SMART or CapabilityStatement facts were kept for {card.endpoint_id!r}"
            )
        total += 1
        for signal in ig_signals(facts, smart):
            out[signal.track.key][signal.state] += 1
    return total, out


def ig_block_json(facts: CapabilityFacts, smart: SmartFacts) -> dict[str, object]:
    """Declared IG readiness block for ``api/endpoint/<id>.json``."""
    return {
        "note": _IG_OBSERVATION_NOTE,
        "tracks": [signal.as_json() for signal in ig_signals(facts, smart)],
    }


def ig_block_html(facts: CapabilityFacts, smart: SmartFacts) -> str:
    """Declared IG readiness table rendered on each endpoint page."""
    rows_html = "".join(
        f'<tr><th scope="row">{html.escape(signal.track.title)}</th>'
        f"<td>{html.escape(ANSWERS[signal.state])}</td>"
        f"<td>{html.escape(signal.detail)}</td>"
        f'<td><a href="{html.escape(signal.track.citation)}" rel="nofollow">'
        f"{html.escape(signal.track.where)}</a></td></tr>"
        for signal in ig_signals(facts, smart)
    )
    return (
        "<h2>Declared implementation guide readiness</h2>"
        f"<p>{html.escape(_IG_OBSERVATION_NOTE)} "
        '<a class="usa-link" href="/ig-readiness/">Compare across the IG readiness matrix →</a></p>'
        '<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        'aria-label="Declared implementation guide readiness">'
        '<table class="usa-table usa-table--striped"><caption>Declared support for Drug '
        "Formulary, Prior Authorization and Payer Data Exchange, CARIN Blue Button, and Bulk "
        "Data</caption>"
        '<thead><tr><th scope="col">Implementation guide track</th><th scope="col">Answer</th>'
        '<th scope="col">What the documents declare</th><th scope="col">Where inspected</th>'
        f"</tr></thead><tbody>{rows_html}</tbody></table></div>"
    )


#: The registry kinds this report covers. Payer-side surfaces only: an EHR vendor's sandbox or a
#: reference server is not a payer, and a count over them would say nothing to this reader.
PAYER_KINDS: tuple[str, ...] = ("payer", "payer_provider_directory")

#: Where the repository's own documents can be read, for the sources column.
REPO_BLOB = "https://github.com/ChelseaKR/fhir-scorecard/blob/main"

#: Every state a question can be in, in the order the summary table prints them. Equal to
#: :data:`fhir_scorecard.backend.ANSWERS`; a test holds the two together.
STATES: tuple[str, ...] = (DECLARED, NOT_LISTED, FIELD_ABSENT, UNREADABLE, NOT_RETRIEVED)

#: Short column labels for each question, keyed by :attr:`backend.Question.key`.
SHORT_LABELS: dict[str, str] = {
    "private_key_jwt": "private_key_jwt",
    "client_credentials": "client_credentials grant",
    "client_confidential_asymmetric": "client-confidential-asymmetric",
    "system_scopes": "system/ scopes",
    "export_operation": "export operation",
    "bulk_data_guide": "Bulk Data guide",
}

#: The rule, as read: Federal Register document 2024-00895 (89 FR 8758), published 2024-02-08.
RULE_SOURCE = "https://www.federalregister.gov/documents/2024/02/08/2024-00895"

#: The day the rule's full text was read against the claims marked :data:`VERIFIED`.
VERIFIED_ON = "2026-10-22"

PROJECT_RULE = "This project's own rule, stated in its documents."
VERIFIED = (
    f"Checked against the rule text on {VERIFIED_ON}: Federal Register document 2024-00895 "
    "(89 FR 8758, published 2024-02-08), its summary of major provisions."
)
UNVERIFIED = (
    "Stated in this project's documents. The rule text is not cited or retained in this "
    "repository, so it has not been checked against the Federal Register or the eCFR."
)


@dataclass(frozen=True)
class Source:
    """A file in this repository and words that must appear in it."""

    path: str
    quote: str


@dataclass(frozen=True)
class Claim:
    """One sentence this page says about the regulation or about its own scope."""

    claim_id: str
    text: str
    status: str
    sources: tuple[Source, ...]
    #: The rule text a :data:`VERIFIED` claim was read against; empty for any other status.
    rule_source: str = ""


#: The whole of what the page says about the regulation. See the module docstring.
CLAIMS: tuple[Claim, ...] = (
    Claim(
        "apis",
        "CMS-0057-F adds Provider Access, Payer-to-Payer, and Prior Authorization APIs.",
        VERIFIED,
        (
            Source(
                "data/cohorts/california.json",
                "CMS-0057-F adds Provider Access, Payer-to-Payer, and Prior Authorization APIs",
            ),
            Source(
                "docs/SAMPLING-FRAME.md",
                "CMS-0057-F's Provider Access, Payer-to-Payer, and Prior Authorization APIs",
            ),
        ),
        RULE_SOURCE,
    ),
    Claim(
        "date",
        "The API compliance dates start on January 1, 2027, and for some payers fall in the "
        "rating period or plan year beginning on or after that date.",
        VERIFIED,
        (
            Source(
                "data/cohorts/california.json", "with compliance dates starting January 1, 2027"
            ),
            Source("docs/SAMPLING-FRAME.md", "are not in force until January 1, 2027"),
        ),
        RULE_SOURCE,
    ),
    Claim(
        "ungraded",
        "Because those APIs are not in force yet, this project does not grade them.",
        PROJECT_RULE,
        (
            Source("data/cohorts/california.json", "none of it is graded here"),
            Source("docs/SAMPLING-FRAME.md", "are not graded"),
        ),
    ),
    Claim(
        "no-determination",
        "This project makes no compliance determinations.",
        PROJECT_RULE,
        (Source("ROADMAP.md", "Compliance determinations"),),
    ),
    Claim(
        "listing",
        "Being listed in this project's frame or registry is not a compliance obligation.",
        PROJECT_RULE,
        (Source("docs/SAMPLING-FRAME.md", "Membership in a frame is not a compliance obligation"),),
    ),
    Claim(
        "operational",
        "The rule's operational prior authorization provisions, such as decision notices and "
        "public reporting, have compliance dates starting January 1, 2026.",
        VERIFIED,
        (),
        RULE_SOURCE,
    ),
)

#: What the page deliberately does not assert, because nothing in this repository establishes it.
NOT_ASSERTED: tuple[str, ...] = (
    "Which organizations the rule applies to, or which are outside it.",
    "What each of the new APIs must do, or which implementation guides satisfy it.",
    "Which payers may seek an extension, exemption or exception to those dates.",
    "Whether a field listed below is required by the rule. The fields are the ones this project "
    "already reads for SMART Backend Services and Bulk Data, because those are what its "
    "existing app-to-server block reports; none of them is mapped here to a requirement.",
    "Whether any API exists behind authentication. Neither public file can show that.",
)


def _doc_state(observed: bool, readable: bool) -> str:
    if not observed:
        return NOT_RETRIEVED
    return DECLARED if readable else UNREADABLE


def capability_state(facts: CapabilityFacts) -> str:
    """``declared`` stands for "read" here: a CapabilityStatement arrived and could be parsed."""
    return _doc_state(facts.observed, facts.parsed and facts.resource_type_ok)


def smart_state(smart: SmartFacts) -> str:
    """The same three-way split for the SMART document, where ``not_served`` is not retrieved."""
    if not smart.observed or smart.not_served:
        return NOT_RETRIEVED
    # ``{}`` is a document that was read and declares nothing; ``backend`` answers its fields as
    # absent, so counting it as unreadable here would make the two tables disagree.
    return _doc_state(True, smart.parsed or smart.empty_object)


@dataclass(frozen=True)
class Row:
    """One payer-side endpoint, as the two files describe it."""

    endpoint_id: str
    name: str
    kind: str
    capability: str
    smart: str
    fhir_version: str | None
    software: str | None
    answers: tuple[Answer, ...]

    def answer(self, key: str) -> Answer:
        return next(a for a in self.answers if a.question.key == key)


def rows(
    cards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
) -> list[Row]:
    """The payer-side rows, in a total order (kind, then name, then id) so a rebuild cannot
    reshuffle them. Raises, as the endpoint pages do, if the facts a card was built from were
    not kept: a row built without them would publish "not retrieved" for a document nobody
    checked.
    """
    built: list[Row] = []
    for card in cards:
        if card.kind not in PAYER_KINDS:
            continue
        facts, smart = declared.get(card.endpoint_id), smart_declared.get(card.endpoint_id)
        if facts is None or smart is None:
            raise ValueError(
                f"no SMART or CapabilityStatement facts were kept for {card.endpoint_id!r}"
            )
        is_read = capability_state(facts) == DECLARED
        built.append(
            Row(
                endpoint_id=card.endpoint_id,
                name=card.name,
                kind=card.kind,
                capability=capability_state(facts),
                smart=smart_state(smart),
                fhir_version=(facts.fhir_version or None) if is_read else None,
                software=(facts.software_name or None) if is_read else None,
                answers=answers(smart, facts),
            )
        )
    return sorted(built, key=lambda r: (PAYER_KINDS.index(r.kind), r.name.lower(), r.endpoint_id))


def tally(built: Sequence[Row]) -> dict[str, Counter[str]]:
    """For each question key, how many rows are in each state. The states always sum to
    ``len(built)``: every row has exactly one answer to every question."""
    out: dict[str, Counter[str]] = {q.key: Counter() for q in QUESTIONS}
    for row in built:
        for answer in row.answers:
            out[answer.question.key][answer.answer] += 1
    return out


def document_counts(built: Sequence[Row]) -> dict[str, Counter[str]]:
    return {
        "capability": Counter(r.capability for r in built),
        "smart": Counter(r.smart for r in built),
    }


_READ_STATES = (DECLARED, NOT_LISTED, FIELD_ABSENT)


def by_software(built: Sequence[Row]) -> list[tuple[str, list[Row]]]:
    """Rows grouped by the software name the CapabilityStatement declares, largest group first.

    The name is what the document says and not who operates the server: a multi-tenant platform
    reports the platform, and some documents name nobody. Rows whose CapabilityStatement was not
    read have no declared name and are grouped apart, never under a guess.
    """
    groups: dict[str, list[Row]] = defaultdict(list)
    for row in built:
        if row.capability != DECLARED:
            groups["\0 CapabilityStatement not read"].append(row)
        else:
            groups[row.software or "\0 No software named"].append(row)
    ordered = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0].lower()))
    return [(name.removeprefix("\0 "), members) for name, members in ordered]


def _e(value: str) -> str:
    return html.escape(value)


def _state_cell(row: Row, key: str) -> str:
    return _e(ANSWERS[row.answer(key).answer])


def _summary_table(built: Sequence[Row]) -> str:
    counted = tally(built)
    head = "".join(f'<th scope="col">{_e(ANSWERS[s])}</th>' for s in STATES)
    body = "".join(
        f'<tr><th scope="row">{_e(q.asks)}</th>'
        + "".join(f"<td>{counted[q.key][s]}</td>" for s in STATES)
        + "</tr>"
        for q in QUESTIONS
    )
    return (
        '<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        'aria-label="Declared fields, counted by answer">'
        '<table class="usa-table usa-table--striped"><caption>How many of the '
        f"{len(built)} payer-side endpoints give each answer. Each row sums to {len(built)}; "
        "the columns are never merged.</caption>"
        f'<thead><tr><th scope="col">Question</th>{head}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )


def _endpoint_table(kind: str, members: Sequence[Row]) -> str:
    label = KIND_LABELS.get(kind, kind)
    head = "".join(f'<th scope="col">{_e(SHORT_LABELS[q.key])}</th>' for q in QUESTIONS)
    lines = []
    for row in members:
        version = (
            _e(row.fhir_version)
            if row.fhir_version
            else _e(
                "not stated"
                if row.capability == DECLARED
                else ANSWERS[NOT_RETRIEVED]
                if row.capability == NOT_RETRIEVED
                else "could not be read"
            )
        )
        cells = "".join(f"<td>{_state_cell(row, q.key)}</td>" for q in QUESTIONS)
        lines.append(
            f'<tr><th scope="row"><a href="/endpoint/{_e(row.endpoint_id)}/">{_e(row.name)}</a>'
            f"</th><td>{version}</td>{cells}</tr>"
        )
    return (
        f"<h3>{_e(label)}</h3>"
        f'<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        f'aria-label="{_e(label)}">'
        f'<table class="usa-table usa-table--striped"><caption>{_e(label)}: what each '
        "endpoint's two public files declare</caption>"
        '<thead><tr><th scope="col">Endpoint</th><th scope="col">FHIR version declared</th>'
        f"{head}</tr></thead><tbody>{''.join(lines)}</tbody></table></div>"
    )


def _software_table(built: Sequence[Row]) -> str:
    head = "".join(f'<th scope="col">{_e(SHORT_LABELS[q.key])}</th>' for q in QUESTIONS)
    lines = []
    for name, members in by_software(built):
        cells = []
        for q in QUESTIONS:
            states = Counter(m.answer(q.key).answer for m in members)
            read = sum(states[s] for s in _READ_STATES)
            cells.append(f"<td>{states[DECLARED]} of {read}</td>")
        lines.append(
            f'<tr><th scope="row">{_e(name)}</th><td>{len(members)}</td>{"".join(cells)}</tr>'
        )
    return (
        '<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        'aria-label="Declared fields by software named">'
        '<table class="usa-table usa-table--striped"><caption>For each software name a '
        "CapabilityStatement declares: how many endpoints name it, and for each question how "
        "many declared it out of how many documents could be read for it</caption>"
        '<thead><tr><th scope="col">Software named</th><th scope="col">Endpoints</th>'
        f"{head}</tr></thead><tbody>{''.join(lines)}</tbody></table></div>"
    )


def _claims_table() -> str:
    lines = []
    for claim in CLAIMS:
        sources = "; ".join(
            f'<a href="{REPO_BLOB}/{_e(s.path)}" rel="nofollow"><code>{_e(s.path)}</code></a>'
            for s in claim.sources
        )
        if claim.rule_source:
            rule = f'<a href="{_e(claim.rule_source)}" rel="nofollow">the rule text</a>'
            sources = f"{sources}; {rule}" if sources else rule
        lines.append(
            f"<tr><td>{_e(claim.text)}</td><td>{_e(claim.status)}</td><td>{sources}</td></tr>"
        )
    return (
        '<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        'aria-label="Statements about the regulation and where they come from">'
        '<table class="usa-table usa-table--striped"><caption>Every statement this page makes '
        "about the regulation or about its own scope</caption>"
        '<thead><tr><th scope="col">Statement</th><th scope="col">Status</th>'
        f'<th scope="col">Where this repository says it</th></tr></thead><tbody>{"".join(lines)}'
        "</tbody></table></div>"
    )


def _documents_sentence(built: Sequence[Row]) -> str:
    counts = document_counts(built)

    def phrase(name: str, counter: Counter[str]) -> str:
        return (
            f"{name}: {counter[DECLARED]} read, {counter[UNREADABLE]} retrieved and not "
            f"readable, {counter[NOT_RETRIEVED]} not retrieved."
        )

    return (
        f"{phrase('CapabilityStatement', counts['capability'])} "
        f"{phrase('SMART discovery document', counts['smart'])}"
    )


def _ig_summary_table(
    cards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    *,
    kinds: tuple[str, ...] | None = None,
    population_label: str = "listed",
) -> str:
    total, counted = ig_tally(cards, declared, smart_declared, kinds=kinds)
    head = "".join(f'<th scope="col">{_e(ANSWERS[s])}</th>' for s in IG_STATES)
    body = "".join(
        f'<tr><th scope="row">{_e(track.title)}</th>'
        + "".join(f"<td>{counted[track.key][s]}</td>" for s in IG_STATES)
        + "</tr>"
        for track in IG_TRACKS
    )
    return (
        '<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        'aria-label="Declared implementation guides, counted by answer">'
        '<table class="usa-table usa-table--striped"><caption>How many of the '
        f"{total} {population_label} endpoints declare each implementation guide track. Each row "
        f"sums to {total}; unretrieved and unreadable documents stay in their own columns."
        "</caption>"
        f'<thead><tr><th scope="col">Implementation guide track</th>{head}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )


_ALL_KINDS_ORDER: tuple[str, ...] = (
    "payer",
    "payer_provider_directory",
    "provider",
    "ehr",
    "reference",
)


def _ig_kind_table(
    kind: str,
    members: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
) -> str:
    label = KIND_LABELS.get(kind, kind)
    head = "".join(f'<th scope="col">{_e(track.short_label)}</th>' for track in IG_TRACKS)
    lines: list[str] = []
    for card in sorted(members, key=lambda c: (c.name.lower(), c.endpoint_id)):
        signals = {
            s.track.key: s
            for s in ig_signals(declared[card.endpoint_id], smart_declared[card.endpoint_id])
        }
        cells = "".join(f"<td>{_e(ANSWERS[signals[track.key].state])}</td>" for track in IG_TRACKS)
        lines.append(
            f'<tr><th scope="row"><a href="/endpoint/{_e(card.endpoint_id)}/">{_e(card.name)}</a>'
            f"</th>{cells}</tr>"
        )
    return (
        f"<h3>{_e(label)}</h3>"
        f'<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        f'aria-label="{_e(label)} implementation guide declarations">'
        f'<table class="usa-table usa-table--striped"><caption>{_e(label)}: declared '
        "implementation guide tracks in public discovery documents</caption>"
        f'<thead><tr><th scope="col">Endpoint</th>{head}</tr></thead>'
        f"<tbody>{''.join(lines)}</tbody></table></div>"
    )


def ig_matrix_json(
    cards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    *,
    as_of: str,
    generated_at: str,
    origin: str,
) -> str:
    """Machine-readable IG readiness matrix across all listed endpoints."""
    summary: dict[str, dict[str, int]] = {
        track.key: {state: 0 for state in IG_STATES} for track in IG_TRACKS
    }
    endpoint_rows: list[dict[str, object]] = []
    for card in sorted(cards, key=lambda c: (c.kind, c.name.casefold(), c.endpoint_id)):
        if card.endpoint_id not in declared or card.endpoint_id not in smart_declared:
            raise ValueError(
                f"no SMART or CapabilityStatement facts were kept for {card.endpoint_id!r}"
            )
        sigs = ig_signals(declared[card.endpoint_id], smart_declared[card.endpoint_id])
        track_map: dict[str, dict[str, str]] = {}
        for sig in sigs:
            summary[sig.track.key][sig.state] += 1
            track_map[sig.track.key] = sig.as_json()
        endpoint_rows.append(
            {
                "endpoint_id": card.endpoint_id,
                "name": card.name,
                "kind": card.kind,
                "grade": card.grade,
                "tracks": track_map,
            }
        )
    payload = {
        "generated_at": generated_at,
        "as_of": as_of,
        "page": f"{origin.rstrip('/')}/{IG_READINESS_PATH}/",
        "note": _IG_OBSERVATION_NOTE,
        "count": len(endpoint_rows),
        "tracks": [
            {
                "key": track.key,
                "title": track.title,
                "short_label": track.short_label,
                "where": track.where,
                "citation": track.citation,
                "counts": summary[track.key],
            }
            for track in IG_TRACKS
        ],
        "endpoints": endpoint_rows,
    }
    return json.dumps(payload, indent=2) + "\n"


def ig_matrix_page(
    cards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    *,
    as_of: str,
    origin: str,
    baseline_summary_html: str = "",
) -> Page:
    """Full IG Readiness Matrix page across all endpoint categories, grouped within kind."""
    by_kind: dict[str, list[Scorecard]] = defaultdict(list)
    for card in cards:
        if card.endpoint_id not in declared or card.endpoint_id not in smart_declared:
            raise ValueError(
                f"no SMART or CapabilityStatement facts were kept for {card.endpoint_id!r}"
            )
        by_kind[card.kind].append(card)
    ordered_kinds = [
        *[k for k in _ALL_KINDS_ORDER if by_kind[k]],
        *[k for k in sorted(by_kind) if k not in _ALL_KINDS_ORDER],
    ]
    tables = "".join(
        _ig_kind_table(kind, by_kind[kind], declared, smart_declared) for kind in ordered_kinds
    )
    body = f"""
<nav class="usa-breadcrumb" aria-label="Breadcrumbs"><ol class="usa-breadcrumb__list">
<li class="usa-breadcrumb__list-item">
<a href="/" class="usa-breadcrumb__link"><span>Home</span></a></li>
<li class="usa-breadcrumb__list-item usa-current" aria-current="page">
<span>Implementation guide readiness matrix</span></li>
</ol></nav>
<p class="eyebrow">Interoperability declarations</p>
<h1>Implementation guide readiness matrix</h1>
<p class="lede">What {len(cards)} listed FHIR endpoints declare in their public
<code>/metadata</code> and <code>/.well-known/smart-configuration</code> files across four
healthcare implementation guide tracks. Data from the run of {_e(as_of)}.</p>
<div class="usa-alert usa-alert--info"><div class="usa-alert__body">
<h2 class="usa-alert__heading">Observed declarations, never compliance determinations</h2>
<p class="usa-alert__text">Every cell below reports whether a public discovery document declares
canonical URLs, operations, or SMART Backend Services scopes for a track. Nothing here exercises
an authenticated endpoint, makes a regulatory determination, or changes any grade. Unretrieved
and unreadable documents stay in their own columns rather than counting as undeclared. For the
payer-side regulatory scope report, see <a href="/cms-0057-f/">the readiness report</a>; for
shared hosting domains and declared software vendors, see <a href="/platforms/">the platform
concentration report</a>.</p>
</div></div>
<h2>Summary across all listed endpoints</h2>
{_ig_summary_table(cards, declared, smart_declared)}
{baseline_summary_html}
<h2>Declarations by endpoint category</h2>
<p>Endpoints are grouped within their category and never ranked across categories.</p>
{tables or "<p>No endpoints were listed in this build.</p>"}
"""
    return Page(
        path=IG_READINESS_PATH,
        title="FHIR implementation guide readiness matrix",
        description=(
            f"Declared support across {len(cards)} public FHIR endpoints for Da Vinci Drug "
            "Formulary, PAS, PDex, CRD, DTR, CARIN Blue Button, and FHIR Bulk Data Access."
        ),
        body=body,
        priority="0.6",
    )


def page(
    cards: Sequence[Scorecard],
    declared: Mapping[str, CapabilityFacts],
    smart_declared: Mapping[str, SmartFacts],
    *,
    as_of: str,
    origin: str,
    baseline_delta_link: bool = False,
) -> Page:
    """The report as a page. A pure function of its arguments: ``as_of`` is the date of the run
    the cards came from, passed in, and nothing here reads a clock."""
    built = rows(cards, declared, smart_declared)
    by_kind: dict[str, list[Row]] = defaultdict(list)
    for row in built:
        by_kind[row.kind].append(row)
    baseline_note = (
        ' <a href="/baseline-delta/">Compare against the frozen pre-rule baseline.</a>'
        if baseline_delta_link
        else ""
    )
    if built:
        data = (
            f"<h2>What the files declare, counted</h2><p>{_e(_documents_sentence(built))} A "
            "document that was not retrieved, or arrived and could not be read, is counted in "
            "its own column and is never read as a field the publisher left out.</p>"
            f"{_summary_table(built)}"
            "<h2>Declared implementation guides, counted</h2>"
            "<p>How many payer-side endpoints declare canonical URLs, operations, or SMART "
            "Backend Services scopes for each healthcare implementation guide track, with "
            "unretrieved and unreadable documents kept apart. "
            '<a href="/ig-readiness/">Open the full implementation guide readiness matrix.</a>'
            f"{baseline_note}</p>"
            + _ig_summary_table(
                cards,
                declared,
                smart_declared,
                kinds=PAYER_KINDS,
                population_label="payer-side",
            )
            + "<h2>Each endpoint</h2>"
            + "".join(_endpoint_table(kind, by_kind[kind]) for kind in PAYER_KINDS if by_kind[kind])
            + "<h2>By the software the CapabilityStatement names</h2>"
            "<p>This is what each document says, not who operates the server. A multi-tenant "
            "platform reports the platform, some documents name nobody, and endpoints whose "
            "CapabilityStatement was not read are grouped apart.</p>"
            f"{_software_table(built)}"
        )
    else:
        data = (
            "<h2>Nothing to count</h2><p>This build lists no payer-side endpoint, so there is "
            "nothing to report.</p>"
        )
    not_asserted = "".join(f"<li>{_e(item)}</li>" for item in NOT_ASSERTED)
    body = f"""
<nav class="usa-breadcrumb" aria-label="Breadcrumbs"><ol class="usa-breadcrumb__list">
<li class="usa-breadcrumb__list-item">
<a href="/" class="usa-breadcrumb__link"><span>Home</span></a></li>
<li class="usa-breadcrumb__list-item usa-current" aria-current="page">
<span>CMS-0057-F readiness report</span></li>
</ol></nav>
<p class="eyebrow">Readiness report</p>
<h1>CMS-0057-F readiness report</h1>
<p class="lede">What {len(built)} payer-side FHIR endpoints say in their two public discovery
files, for payers and API vendors preparing for CMS-0057-F. Data from the run of {_e(as_of)}.</p>
<div class="usa-alert usa-alert--warning"><div class="usa-alert__body">
<h2 class="usa-alert__heading">Scope limits</h2>
<ul>
<li>This is not a compliance determination, and it is not a grade. Nothing here changes any
grade, score or weight elsewhere on this site.</li>
<li>The additional APIs are not graded here. The statements further down say why, and say how
well that is sourced.</li>
<li>Only two public files were read for each endpoint, <code>/metadata</code> and
<code>/.well-known/smart-configuration</code>. Nothing was requested beyond them and no API was
exercised.</li>
<li>A field a file does not contain is reported as absent. It is not a refusal and not a
failure.</li>
<li>Listing here says nothing about whether an organization is subject to the rule.</li>
</ul>
</div></div>
{data}
<h2>What this page says about the regulation</h2>
<p>These statements are the only ones on this page about the rule. The status column says
how each was checked. A statement marked as checked was read against the Federal Register text
on the date shown; a statement that is this project's own rule is not a claim about the rule at
all. This repository does not retain the rule text.</p>
{_claims_table()}
<h2>What this page does not assert</h2>
<ul>{not_asserted}</ul>
<h2>Where the data comes from</h2>
<p>The same observations feed each endpoint's page and its
<code>api/endpoint/&lt;id&gt;.json</code> file, in the block named
<code>app_to_server</code>. The questions and their citations are the ones on
<a href="/how-we-grade/">how we grade</a> and on each endpoint page. To check a row, open the
endpoint, or fetch its two public files yourself.</p>
"""
    return Page(
        path=READINESS_PATH,
        title="CMS-0057-F readiness report for payer FHIR endpoints",
        description=(
            f"What {len(built)} payer-side FHIR endpoints declare in their two public discovery "
            "files, with scope limits and the sources for every statement about the rule. Not a "
            "compliance determination."
        ),
        body=body,
        priority="0.6",
    )


def verification_problems(claims: Sequence[Claim] = CLAIMS) -> list[str]:
    """What is wrong with how ``claims`` say they were checked; empty when nothing is.

    A claim is verified exactly when it carries the rule source, and a claim that carries the
    rule source says so in its status, so neither the marker nor the citation can stand alone.
    """
    problems: list[str] = []
    for claim in claims:
        if claim.status == VERIFIED and claim.rule_source != RULE_SOURCE:
            problems.append(f"{claim.claim_id}: marked verified without the rule source")
        if claim.rule_source and claim.status != VERIFIED:
            problems.append(f"{claim.claim_id}: cites the rule source but is not marked verified")
        if claim.status not in {PROJECT_RULE, VERIFIED, UNVERIFIED}:
            problems.append(f"{claim.claim_id}: unknown status")
        if not claim.sources and not claim.rule_source:
            problems.append(f"{claim.claim_id}: no source at all")
    return problems
