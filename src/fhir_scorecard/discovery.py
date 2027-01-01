"""Browser-launch CORS headers and cross-document OAuth consistency, observed with zero extra requests.

Every question here is answered from the exact two discovery GETs this project already makes
(``/metadata`` and ``/.well-known/smart-configuration``). No additional URL, OPTIONS preflight,
or OAuth endpoint is ever requested.

**Observed, never graded.** Nothing here enters a dimension score, a letter grade, SARIF/JUnit,
or ``scorecards.json``. It appears on each endpoint's page, in ``api/endpoint/<id>.json`` under
``discovery_diagnostics``, and in ``fhir-scorecard check``'s terminal report and JSON output.

**Seven honest answers, never collapsed.**
* ``verified``: the observed header or cross-document pair confirms browser/SMART readiness.
* ``not_present``: live HTTP response headers were captured and omit ``Access-Control-Allow-Origin``.
* ``mismatch``: two declarations (or ``rest.security.cors`` and the live HTTP header) contradict each other, or a declared OAuth endpoint uses plain HTTP or a non-public/loopback host.
* ``field_absent``: an optional declaration (``rest.security.cors`` or ``oauth-uris``) is omitted, which is neither a contradiction nor a refusal.
* ``headers_not_captured``: graded from an offline fixture or legacy probe artifact that retained document bodies without HTTP response headers, so nothing may be claimed about ``Access-Control-Allow-Origin``.
* ``unreadable``: a document arrived and could not be parsed.
* ``not_retrieved``: no vantage retrieved the document (or SMART discovery was requested and not served).

**Citations only to retained specification pages** under ``corpus/hl7/``.
"""

from __future__ import annotations

import html
import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from fhir_scorecard.capability import CapabilityFacts, SmartFacts

VERIFIED = "verified"
NOT_PRESENT = "not_present"
MISMATCH = "mismatch"
FIELD_ABSENT = "field_absent"
HEADERS_NOT_CAPTURED = "headers_not_captured"
UNREADABLE = "unreadable"
NOT_RETRIEVED = "not_retrieved"

ANSWERS: dict[str, str] = {
    VERIFIED: "verified",
    NOT_PRESENT: "header not present",
    MISMATCH: "contradiction or spec mismatch",
    FIELD_ABSENT: "optional declaration absent",
    HEADERS_NOT_CAPTURED: "HTTP headers not captured (fixture or legacy artifact)",
    UNREADABLE: "could not be read",
    NOT_RETRIEVED: "not retrieved on this run",
}

_HTTP_PAGE = "https://hl7.org/fhir/R4/http.html"
_CAPABILITY_PAGE = "https://hl7.org/fhir/R4/capabilitystatement.html"
_SMART_PAGE = "https://hl7.org/fhir/smart-app-launch/conformance.html"

PROBE_ORIGIN = "https://fhir.chelseakr.com"

OBSERVATION_NOTE = (
    "Browser-launch CORS headers and cross-document OAuth consistency, observed from the two "
    "public discovery responses with zero extra requests. None of this is exercised or graded."
)


@dataclass(frozen=True)
class HeaderFacts:
    """Observed HTTP CORS and HSTS response headers from the two discovery GETs, when captured."""

    headers_captured: bool = False
    metadata_acao: str | None = None
    smart_acao: str | None = None
    metadata_hsts: str | None = None
    smart_status_ok: bool = False


NO_HEADERS_CAPTURED = HeaderFacts(headers_captured=False)


@dataclass(frozen=True)
class Question:
    key: str
    asks: str
    source: str
    citation: str


@dataclass(frozen=True)
class Answer:
    question: Question
    answer: str
    detail: str

    def as_json(self) -> dict[str, str]:
        return {
            "key": self.question.key,
            "asks": self.question.asks,
            "source": self.question.source,
            "citation": self.question.citation,
            "answer": self.answer,
            "answer_text": ANSWERS[self.answer],
            "detail": self.detail,
        }


QUESTIONS: tuple[Question, ...] = (
    Question(
        "metadata_cors",
        "/metadata response carries Access-Control-Allow-Origin for browser SMART apps",
        "FHIR R4 HTTP: Cross-Origin Resource Sharing (CORS)",
        _HTTP_PAGE,
    ),
    Question(
        "smart_cors",
        "/.well-known/smart-configuration response carries Access-Control-Allow-Origin",
        "SMART App Launch: Conformance discovery",
        _SMART_PAGE,
    ),
    Question(
        "cors_declaration_agreement",
        "CapabilityStatement.rest.security.cors agrees with observed /metadata CORS headers",
        "CapabilityStatement: rest.security.cors",
        _CAPABILITY_PAGE,
    ),
    Question(
        "oauth_uri_hygiene",
        "Declared OAuth authorization and token URIs use HTTPS on public hosts",
        "SMART App Launch: authorization_endpoint and token_endpoint",
        _SMART_PAGE,
    ),
    Question(
        "cross_document_oauth_agreement",
        "CapabilityStatement oauth-uris extension agrees with SMART discovery endpoints",
        "SMART App Launch & CapabilityStatement: rest.security",
        _SMART_PAGE,
    ),
    Question(
        "pkce_s256",
        "SMART discovery declares S256 (and excludes plain) in code_challenge_methods_supported",
        "SMART App Launch: code_challenge_methods_supported (PKCE)",
        _SMART_PAGE,
    ),
    Question(
        "r4_resource_type_hygiene",
        "CapabilityStatement rest.resource.type names only valid FHIR R4 ResourceType codes",
        "CapabilityStatement: rest.resource.type (Required ResourceType binding)",
        _CAPABILITY_PAGE,
    ),
    Question(
        "hsts_header",
        "/metadata response carries Strict-Transport-Security (HSTS) with positive max-age",
        "FHIR R4 HTTP: Transport security (HTTPS)",
        _HTTP_PAGE,
    ),
)


def _acao_allows_browser(value: str | None) -> bool:
    if value is None:
        return False
    cleaned = value.strip()
    return cleaned == "*" or cleaned.casefold() == PROBE_ORIGIN.casefold()


def _metadata_cors(facts: CapabilityFacts, headers: HeaderFacts) -> tuple[str, str]:
    if not facts.observed:
        return NOT_RETRIEVED, "no vantage retrieved /metadata on this run"
    if not headers.headers_captured:
        return (
            HEADERS_NOT_CAPTURED,
            "graded from captured document bytes without live HTTP response headers",
        )
    if _acao_allows_browser(headers.metadata_acao):
        return (
            VERIFIED,
            f"Access-Control-Allow-Origin: {headers.metadata_acao!r}",
        )
    if headers.metadata_acao:
        return (
            MISMATCH,
            f"Access-Control-Allow-Origin restricted to {headers.metadata_acao!r}",
        )
    return NOT_PRESENT, "response omitted Access-Control-Allow-Origin when sent an Origin header"


def _smart_cors(smart: SmartFacts, headers: HeaderFacts) -> tuple[str, str]:
    if not smart.observed:
        return NOT_RETRIEVED, "no vantage retrieved .well-known/smart-configuration"
    if smart.not_served:
        return (
            NOT_RETRIEVED,
            "the SMART discovery document was requested and not served on this run",
        )
    if not headers.headers_captured or not headers.smart_status_ok:
        return (
            HEADERS_NOT_CAPTURED,
            "graded from captured document bytes without live SMART HTTP response headers",
        )
    if _acao_allows_browser(headers.smart_acao):
        return (
            VERIFIED,
            f"Access-Control-Allow-Origin: {headers.smart_acao!r}",
        )
    if headers.smart_acao:
        return (
            MISMATCH,
            f"Access-Control-Allow-Origin restricted to {headers.smart_acao!r}",
        )
    return NOT_PRESENT, "response omitted Access-Control-Allow-Origin when sent an Origin header"


def _cors_agreement(facts: CapabilityFacts, headers: HeaderFacts) -> tuple[str, str]:
    if not facts.observed:
        return NOT_RETRIEVED, "no vantage retrieved the CapabilityStatement"
    if not facts.parsed or not facts.resource_type_ok:
        return UNREADABLE, facts.parse_error or "the document is not a CapabilityStatement"
    if facts.security_cors is None:
        return FIELD_ABSENT, "CapabilityStatement.rest.security.cors is omitted"
    if not headers.headers_captured:
        return (
            HEADERS_NOT_CAPTURED,
            f"rest.security.cors declares {str(facts.security_cors).lower()}, and live HTTP "
            "headers were not captured on this run to compare against it",
        )
    has_header = _acao_allows_browser(headers.metadata_acao)
    if facts.security_cors and has_header:
        return (
            VERIFIED,
            f"rest.security.cors is true and /metadata served Access-Control-Allow-Origin: "
            f"{headers.metadata_acao!r}",
        )
    if facts.security_cors and not has_header:
        return (
            MISMATCH,
            "rest.security.cors declares true, but /metadata sent no usable "
            "Access-Control-Allow-Origin header",
        )
    if not facts.security_cors and has_header:
        return (
            MISMATCH,
            f"rest.security.cors declares false while /metadata served "
            f"Access-Control-Allow-Origin: {headers.metadata_acao!r}",
        )
    return (
        VERIFIED,
        "rest.security.cors declares false and /metadata sent no Access-Control-Allow-Origin header",
    )


def _unsafe_uri_reason(uri: str) -> str | None:
    parts = urlsplit(uri.strip())
    if parts.scheme.lower() != "https":
        return f"scheme is {parts.scheme or 'missing'!r} rather than https"
    host = (parts.hostname or "").strip().lower()
    if not host:
        return "URI carries no hostname"
    if host == "localhost" or host.endswith(
        (".localhost", ".local", ".internal", ".test", ".invalid")
    ):
        return f"non-public hostname {host!r}"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return None
    if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
        return f"non-public IP literal {host!r}"
    return None


def _collect_oauth_uris(facts: CapabilityFacts, smart: SmartFacts) -> list[tuple[str, str]]:
    labeled: list[tuple[str, str]] = []
    if facts.parsed and facts.resource_type_ok:
        labeled.extend(
            ("CapabilityStatement oauth-uris authorize", u) for u in facts.oauth_authorize_uris
        )
        labeled.extend(("CapabilityStatement oauth-uris token", u) for u in facts.oauth_token_uris)
    if smart.parsed:
        if smart.authorization_endpoint:
            labeled.append(("SMART authorization_endpoint", smart.authorization_endpoint))
        if smart.token_endpoint:
            labeled.append(("SMART token_endpoint", smart.token_endpoint))
    return labeled


def _oauth_hygiene(facts: CapabilityFacts, smart: SmartFacts) -> tuple[str, str]:
    if not facts.observed and not smart.observed:
        return NOT_RETRIEVED, "no discovery document was retrieved on this run"
    labeled = _collect_oauth_uris(facts, smart)
    if not labeled:
        cap_unreadable = facts.observed and (not facts.parsed or not facts.resource_type_ok)
        if cap_unreadable and not smart.parsed:
            return (
                UNREADABLE,
                facts.parse_error or "neither document could be parsed for OAuth URIs",
            )
        return FIELD_ABSENT, "neither discovery document declares an OAuth authorize or token URI"
    problems = [
        f"{source} ({uri}): {bad}"
        for source, uri in labeled
        if (bad := _unsafe_uri_reason(uri)) is not None
    ]
    if problems:
        return MISMATCH, "; ".join(problems)
    return VERIFIED, f"all {len(labeled)} declared OAuth endpoint URI(s) use HTTPS on public hosts"


def _norm_uri(uri: str) -> str:
    return uri.strip().rstrip("/")


def _oauth_agreement_precheck(facts: CapabilityFacts, smart: SmartFacts) -> tuple[str, str] | None:
    if not facts.observed:
        return NOT_RETRIEVED, "no vantage retrieved the CapabilityStatement"
    if not facts.parsed or not facts.resource_type_ok:
        return UNREADABLE, facts.parse_error or "the document is not a CapabilityStatement"
    has_cap_uris = bool(facts.oauth_authorize_uris or facts.oauth_token_uris)
    if not smart.observed or smart.not_served:
        if has_cap_uris:
            return (
                FIELD_ABSENT,
                "CapabilityStatement declares oauth-uris, and .well-known/smart-configuration "
                "was not served to compare against",
            )
        return (
            NOT_RETRIEVED,
            "SMART discovery was not served and CapabilityStatement has no oauth-uris",
        )
    if smart.empty_object:
        return (
            FIELD_ABSENT,
            "SMART discovery is an empty JSON object, so no cross-document OAuth comparison applies",
        )
    if not smart.parsed:
        return UNREADABLE, smart.parse_error or "the SMART document could not be parsed"
    if not has_cap_uris:
        return (
            FIELD_ABSENT,
            "CapabilityStatement omits the legacy oauth-uris extension; endpoints are declared "
            "in .well-known/smart-configuration only",
        )
    return None


def _oauth_agreement(facts: CapabilityFacts, smart: SmartFacts) -> tuple[str, str]:
    early = _oauth_agreement_precheck(facts, smart)
    if early is not None:
        return early
    disagreements: list[str] = []
    checked = 0
    if facts.oauth_authorize_uris and smart.authorization_endpoint:
        checked += 1
        if _norm_uri(smart.authorization_endpoint) not in {
            _norm_uri(u) for u in facts.oauth_authorize_uris
        }:
            disagreements.append(
                f"authorize differs (CapabilityStatement {facts.oauth_authorize_uris[0]!r} vs "
                f"SMART {smart.authorization_endpoint!r})"
            )
    if facts.oauth_token_uris and smart.token_endpoint:
        checked += 1
        if _norm_uri(smart.token_endpoint) not in {_norm_uri(u) for u in facts.oauth_token_uris}:
            disagreements.append(
                f"token differs (CapabilityStatement {facts.oauth_token_uris[0]!r} vs "
                f"SMART {smart.token_endpoint!r})"
            )
    if disagreements:
        return MISMATCH, "; ".join(disagreements)
    if checked == 0:
        return FIELD_ABSENT, "neither authorize nor token appears in both documents simultaneously"
    return (
        VERIFIED,
        f"CapabilityStatement oauth-uris and SMART discovery agree on {checked} OAuth endpoint(s)",
    )


_HSTS_MAX_AGE_RE = re.compile(r"(?:^|;)\s*max-age\s*=\s*\"?(\d+)\"?(?:\s*;|\s*$)", re.IGNORECASE)


def _pkce_s256(smart: SmartFacts) -> tuple[str, str]:
    if not smart.observed or smart.not_served:
        return NOT_RETRIEVED, "SMART discovery document was not retrieved on this run"
    if smart.empty_object:
        return FIELD_ABSENT, "SMART discovery is an empty JSON object"
    if not smart.parsed:
        return UNREADABLE, smart.parse_error or "the SMART document could not be parsed"
    if "code_challenge_methods_supported" in smart.malformed_fields:
        return UNREADABLE, "code_challenge_methods_supported is present and not an array of strings"
    methods = smart.code_challenge_methods
    if methods is None:
        return (
            FIELD_ABSENT,
            "code_challenge_methods_supported is omitted (required in SMART v2, absent in v1)",
        )
    has_s256 = "S256" in methods
    has_plain = "plain" in methods
    if has_s256 and not has_plain:
        return VERIFIED, f"code_challenge_methods_supported declares {list(methods)!r}"
    reasons: list[str] = []
    if not has_s256:
        reasons.append("omits required 'S256'")
    if has_plain:
        reasons.append("includes forbidden 'plain'")
    return MISMATCH, f"code_challenge_methods_supported {list(methods)!r} " + " and ".join(reasons)


def _r4_resource_hygiene(facts: CapabilityFacts) -> tuple[str, str]:
    if not facts.observed:
        return NOT_RETRIEVED, "no vantage retrieved the CapabilityStatement"
    if not facts.parsed or not facts.resource_type_ok:
        return UNREADABLE, facts.parse_error or "the document is not a CapabilityStatement"
    ver = facts.fhir_version
    if ver is not None and not ver.startswith(("4.0", "4.3")):
        return (
            FIELD_ABSENT,
            f"CapabilityStatement declares non-R4 fhirVersion {ver!r}; R4 ResourceType check skipped",
        )
    if not facts.resource_interactions:
        return FIELD_ABSENT, "CapabilityStatement declares no readable rest.resource.type entries"
    if facts.non_r4_resource_types:
        bad = ", ".join(repr(name) for name in facts.non_r4_resource_types)
        return MISMATCH, f"non-R4 rest.resource.type code(s): {bad}"
    return (
        VERIFIED,
        f"all {len(facts.resource_interactions)} distinct rest.resource.type code(s) match "
        f"FHIR {ver or 'R4'} ResourceType",
    )


def _hsts_header(facts: CapabilityFacts, headers: HeaderFacts) -> tuple[str, str]:
    if not facts.observed:
        return NOT_RETRIEVED, "no vantage retrieved /metadata on this run"
    if not headers.headers_captured:
        return (
            HEADERS_NOT_CAPTURED,
            "graded from captured document bytes without live HTTP response headers",
        )
    if not headers.metadata_hsts:
        return NOT_PRESENT, "response omitted Strict-Transport-Security"
    match = _HSTS_MAX_AGE_RE.search(headers.metadata_hsts)
    if match is not None and int(match.group(1)) > 0:
        return VERIFIED, f"Strict-Transport-Security: {headers.metadata_hsts!r}"
    return (
        MISMATCH,
        f"Strict-Transport-Security omits a positive max-age directive: {headers.metadata_hsts!r}",
    )


def answers(
    smart: SmartFacts,
    facts: CapabilityFacts,
    headers: HeaderFacts = NO_HEADERS_CAPTURED,
) -> tuple[Answer, ...]:
    pairs = {
        "metadata_cors": _metadata_cors(facts, headers),
        "smart_cors": _smart_cors(smart, headers),
        "cors_declaration_agreement": _cors_agreement(facts, headers),
        "oauth_uri_hygiene": _oauth_hygiene(facts, smart),
        "cross_document_oauth_agreement": _oauth_agreement(facts, smart),
        "pkce_s256": _pkce_s256(smart),
        "r4_resource_type_hygiene": _r4_resource_hygiene(facts),
        "hsts_header": _hsts_header(facts, headers),
    }
    return tuple(Answer(question, *pairs[question.key]) for question in QUESTIONS)


def block_json(
    smart: SmartFacts,
    facts: CapabilityFacts,
    headers: HeaderFacts = NO_HEADERS_CAPTURED,
) -> dict[str, object]:
    return {
        "note": OBSERVATION_NOTE,
        "answers": [answer.as_json() for answer in answers(smart, facts, headers)],
    }


def block_html(
    smart: SmartFacts,
    facts: CapabilityFacts,
    headers: HeaderFacts = NO_HEADERS_CAPTURED,
) -> str:
    rows = "".join(
        f'<tr><th scope="row">{html.escape(answer.question.asks)}</th>'
        f"<td>{html.escape(ANSWERS[answer.answer])}</td>"
        f"<td>{html.escape(answer.detail)}</td>"
        f'<td><a href="{html.escape(answer.question.citation)}" rel="nofollow">'
        f"{html.escape(answer.question.source)}</a></td></tr>"
        for answer in answers(smart, facts, headers)
    )
    return (
        "<h2>Browser launch and cross-document consistency</h2>"
        f"<p>{html.escape(OBSERVATION_NOTE)}</p>"
        '<div class="usa-table-container--scrollable" tabindex="0" role="region" '
        'aria-label="Browser launch and cross-document consistency">'
        '<table class="usa-table usa-table--striped"><caption>Observed CORS response headers '
        "and cross-document OAuth endpoint consistency</caption>"
        '<thead><tr><th scope="col">Check</th><th scope="col">Outcome</th>'
        '<th scope="col">What was observed</th><th scope="col">Specification basis</th>'
        f"</tr></thead><tbody>{rows}</tbody></table></div>"
    )


def check_lines(
    smart: SmartFacts,
    facts: CapabilityFacts,
    headers: HeaderFacts = NO_HEADERS_CAPTURED,
) -> list[str]:
    return ["  browser launch and cross-document diagnostics (observed, not graded):"] + [
        f"    {answer.question.key}: {ANSWERS[answer.answer]} ({answer.detail})"
        for answer in answers(smart, facts, headers)
    ]
