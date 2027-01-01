"""Parse a FHIR CapabilityStatement and a SMART discovery document into flat facts.

Parsing is defensive throughout: malformed input produces facts with ``parsed=False`` and a
reason, never an exception. Grading decides what missing facts cost; parsing only observes.

``observed`` separates the two ways there can be no facts, which the grader must not confuse.
A document that was retrieved and could not be parsed is an observation of the endpoint. A
document that was never retrieved is an observation of nothing, and every check downstream of it
has to say so rather than report absence as a property of the server.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

#: Every resource type code in ``http://hl7.org/fhir/ValueSet/resource-types|4.0.1`` (146 concrete
#: FHIR R4 resource types plus the two abstract root types ``Resource`` and ``DomainResource``).
R4_RESOURCE_TYPES: frozenset[str] = frozenset(
    {
        "Account",
        "ActivityDefinition",
        "AdverseEvent",
        "AllergyIntolerance",
        "Appointment",
        "AppointmentResponse",
        "AuditEvent",
        "Basic",
        "Binary",
        "BiologicallyDerivedProduct",
        "BodyStructure",
        "Bundle",
        "CapabilityStatement",
        "CarePlan",
        "CareTeam",
        "CatalogEntry",
        "ChargeItem",
        "ChargeItemDefinition",
        "Claim",
        "ClaimResponse",
        "ClinicalImpression",
        "CodeSystem",
        "Communication",
        "CommunicationRequest",
        "CompartmentDefinition",
        "Composition",
        "ConceptMap",
        "Condition",
        "Consent",
        "Contract",
        "Coverage",
        "CoverageEligibilityRequest",
        "CoverageEligibilityResponse",
        "DetectedIssue",
        "Device",
        "DeviceDefinition",
        "DeviceMetric",
        "DeviceRequest",
        "DeviceUseStatement",
        "DiagnosticReport",
        "DocumentManifest",
        "DocumentReference",
        "DomainResource",
        "EffectEvidenceSynthesis",
        "Encounter",
        "Endpoint",
        "EnrollmentRequest",
        "EnrollmentResponse",
        "EpisodeOfCare",
        "EventDefinition",
        "Evidence",
        "EvidenceVariable",
        "ExampleScenario",
        "ExplanationOfBenefit",
        "FamilyMemberHistory",
        "Flag",
        "Goal",
        "GraphDefinition",
        "Group",
        "GuidanceResponse",
        "HealthcareService",
        "ImagingStudy",
        "Immunization",
        "ImmunizationEvaluation",
        "ImmunizationRecommendation",
        "ImplementationGuide",
        "InsurancePlan",
        "Invoice",
        "Library",
        "Linkage",
        "List",
        "Location",
        "Measure",
        "MeasureReport",
        "Media",
        "Medication",
        "MedicationAdministration",
        "MedicationDispense",
        "MedicationKnowledge",
        "MedicationRequest",
        "MedicationStatement",
        "MedicinalProduct",
        "MedicinalProductAuthorization",
        "MedicinalProductContraindication",
        "MedicinalProductIndication",
        "MedicinalProductIngredient",
        "MedicinalProductInteraction",
        "MedicinalProductManufactured",
        "MedicinalProductPackaged",
        "MedicinalProductPharmaceutical",
        "MedicinalProductUndesirableEffect",
        "MessageDefinition",
        "MessageHeader",
        "MolecularSequence",
        "NamingSystem",
        "NutritionOrder",
        "Observation",
        "ObservationDefinition",
        "OperationDefinition",
        "OperationOutcome",
        "Organization",
        "OrganizationAffiliation",
        "Parameters",
        "Patient",
        "PaymentNotice",
        "PaymentReconciliation",
        "Person",
        "PlanDefinition",
        "Practitioner",
        "PractitionerRole",
        "Procedure",
        "Provenance",
        "Questionnaire",
        "QuestionnaireResponse",
        "RelatedPerson",
        "RequestGroup",
        "ResearchDefinition",
        "ResearchElementDefinition",
        "ResearchStudy",
        "ResearchSubject",
        "Resource",
        "RiskAssessment",
        "RiskEvidenceSynthesis",
        "Schedule",
        "SearchParameter",
        "ServiceRequest",
        "Slot",
        "Specimen",
        "SpecimenDefinition",
        "StructureDefinition",
        "StructureMap",
        "Subscription",
        "Substance",
        "SubstanceNucleicAcid",
        "SubstancePolymer",
        "SubstanceProtein",
        "SubstanceReferenceInformation",
        "SubstanceSourceMaterial",
        "SubstanceSpecification",
        "SupplyDelivery",
        "SupplyRequest",
        "Task",
        "TerminologyCapabilities",
        "TestReport",
        "TestScript",
        "ValueSet",
        "VerificationResult",
        "VisionPrescription",
    }
)

#: Resource types introduced in FHIR R4B (v4.3.0), accepted alongside :data:`R4_RESOURCE_TYPES`
#: when ``fhirVersion`` declares ``4.3.*``.
R4B_ADDED_RESOURCE_TYPES: frozenset[str] = frozenset(
    {
        "AdministrableProductDefinition",
        "Citation",
        "ClinicalUseDefinition",
        "EvidenceReport",
        "Ingredient",
        "ManufacturedItemDefinition",
        "NutritionProduct",
        "PackagedProductDefinition",
        "RegulatedAuthorization",
        "SubscriptionStatus",
        "SubscriptionTopic",
        "SubstanceDefinition",
    }
)


@dataclass(frozen=True)
class CapabilityFacts:
    parsed: bool
    # False only when no vantage retrieved the document at all. Never False for a document that
    # arrived and turned out to be unparseable, empty, or the wrong resource type.
    observed: bool = True
    resource_type_ok: bool = False
    fhir_version: str | None = None
    software_name: str | None = None
    software_version: str | None = None
    implementation_description: str | None = None
    title: str | None = None
    name: str | None = None
    # ``CapabilityStatement.publisher``: the name of the organization or individual that
    # published the document. Nothing grades it and ``drift._FINGERPRINT_FIELDS`` does not
    # list it, so adding it moves no stored history. ``reverify`` reads it, alongside the
    # other name-bearing elements, to show a person what the document says about who runs
    # the server. It is one string a third party controls, never a verdict.
    publisher: str | None = None
    resource_count: int = 0
    resources_with_interactions: int = 0
    # Canonicals from ``rest.resource.supportedProfile`` alone. Kept as its own field because the
    # drift fingerprint counts it, and widening what it means would report a change no server made.
    supported_profiles: tuple[str, ...] = field(default=())
    # (element, canonical) for every conformance declaration R4 defines a place for. Grading a
    # profile claim from one element and then reporting "no profiles declared" was a conclusion
    # drawn from a place the server was never obliged to use.
    conformance_profiles: tuple[tuple[str, str], ...] = field(default=())
    # (resource type, interaction codes) for each type the document declares, sorted, with a type
    # declared more than once merged into one entry whose interactions are the union. Nothing
    # scores it; `diff.py` reads it to say which resource lost `search-type` rather than only that
    # `resource_count` moved. Deliberately not part of the drift fingerprint: that field list is
    # explicit, and widening it would rewrite what every stored history means.
    resource_interactions: tuple[tuple[str, tuple[str, ...]], ...] = field(default=())
    declares_oauth_security: bool = False
    parse_error: str | None = None
    # Everything below exists for the declared-capability matrix (#102) and nothing grades it.
    # None of it is in ``drift._FINGERPRINT_FIELDS``, which is an explicit list, so adding it
    # moves no stored history and no published score; ``tests/test_matrix.py`` pins both.
    #
    # SHA-256 of the bytes this document was parsed from, for every document that was
    # retrieved - including one that turned out not to be JSON or not to be a
    # CapabilityStatement, because "a document with this digest arrived and could not be read"
    # is a checkable claim and "could not be read" alone is not. ``None`` only when nothing was
    # retrieved at all.
    document_sha256: str | None = None
    # ``rest.resource[].interaction[]`` entries with a readable code, counted as written. The
    # matrix lists each distinct (resource, interaction) once, so it publishes this beside its
    # own count: a document that repeats ``read`` under one resource declares it once and
    # wrote it twice, and a reader comparing counts deserves both numbers.
    interaction_entries: int = 0
    # (resource type, name, search parameter type, definition), in document order.
    search_parameters: tuple[tuple[str, str, str | None, str | None], ...] = field(default=())
    # (resource type, or None for an operation declared on the whole server, name, definition).
    operations: tuple[tuple[str | None, str, str | None], ...] = field(default=())
    # ``rest.interaction[].code``: interactions declared on the server rather than on a type.
    system_interactions: tuple[str, ...] = field(default=())
    # (resource type, profile canonicals), merged per type and sorted, from ``supportedProfile``
    # and ``profile``. ``conformance_profiles`` holds the same canonicals without the type,
    # which is what grading needs and not what a reader of one resource's row needs.
    resource_profiles: tuple[tuple[str, tuple[str, ...]], ...] = field(default=())
    # Declarations in the server block that could not be read - an interaction with no code, a
    # search parameter or operation with no name, a resource entry with no type. Counted, never
    # listed and never dropped silently: a matrix that quietly omitted them would be a truncated
    # declaration published as a complete one.
    unreadable_declarations: int = 0
    # ``CapabilityStatement.implementationGuide``: canonical URLs of implementation guides the
    # capability statement declares support for. Read by ``readiness.py`` for the ungraded IG
    # readiness report; deliberately outside ``drift._FINGERPRINT_FIELDS`` and ``grading.py``
    # so stored drift records and deterministic grade letters never move.
    implementation_guides: tuple[str, ...] = field(default=())
    # Browser-launch & cross-document OAuth consistency facts, observed and never graded.
    # None of these enters drift._FINGERPRINT_FIELDS.
    security_cors: bool | None = None
    oauth_authorize_uris: tuple[str, ...] = field(default=())
    oauth_token_uris: tuple[str, ...] = field(default=())
    non_r4_resource_types: tuple[str, ...] = field(default=())


@dataclass(frozen=True)
class SmartFacts:
    parsed: bool
    observed: bool = True
    has_authorization_endpoint: bool = False
    has_token_endpoint: bool = False
    authorization_endpoint: str | None = None
    token_endpoint: str | None = None
    parse_error: str | None = None
    # The four fields #97 reads, for ``backend.py``; nothing grades them. Each is ``None`` when the
    # field is absent from the document, ``()`` when it is present and empty, and its strings
    # otherwise. Absent and empty are different answers - an absent OPTIONAL field has said
    # nothing - so they are never collapsed into one value here.
    token_endpoint_auth_methods: tuple[str, ...] | None = None
    grant_types: tuple[str, ...] | None = None
    capabilities: tuple[str, ...] | None = None
    scopes: tuple[str, ...] | None = None
    code_challenge_methods: tuple[str, ...] | None = None
    # A field present with a value that is not a list of strings. Named rather than read as
    # absent or empty, because either of those would be a claim the document did not make.
    malformed_fields: tuple[str, ...] = field(default=())
    # The document is ``{}``: read, and empty. ``parsed`` stays False so no grade and no diff
    # moves. Measured on 2026-09-10: six live endpoints serve exactly this as their SMART
    # discovery document.
    empty_object: bool = False
    # This vantage asked for the SMART document and was not served one - a 404, a refused
    # connection. Grades exactly as an unusable document, ``parsed`` False and ``observed`` True,
    # but #97's block says "requested and not served" rather than "could not be read".
    not_served: bool = False


#: Facts for a document no vantage retrieved. Distinct from ``parse_capability(b"")``, which
#: describes a server that answered with nothing; these describe a run that heard nothing.
NO_CAPABILITY_RETRIEVED = CapabilityFacts(
    parsed=False,
    observed=False,
    parse_error="no CapabilityStatement was retrieved from any vantage on this run",
)
NO_SMART_RETRIEVED = SmartFacts(
    parsed=False,
    observed=False,
    parse_error="no SMART discovery document was retrieved from any vantage on this run",
)

#: Facts for a SMART document this vantage requested and was not served. Grades exactly as the
#: ``parse_smart(b"")`` it replaces - both are an observation that the document is absent or
#: unusable - and differs only in saying which, for the declared app-to-server block (#97).
SMART_NOT_SERVED = SmartFacts(
    parsed=False,
    not_served=True,
    parse_error="the SMART discovery document was requested and not served on this run",
)


def _as_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _as_list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _as_str(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _server_rest(doc: dict[str, object]) -> dict[str, object]:
    """The ``rest`` block this project reads: the first one in server mode or carrying resources.

    One function, so the grader and the declared-capability matrix read the same block and
    cannot disagree about which declaration a server made.
    """
    for rest in _as_list(doc.get("rest")):
        rest_d = _as_dict(rest)
        if rest_d.get("mode") == "server" or "resource" in rest_d:
            return rest_d
    return {}


def _rest_resources(doc: dict[str, object]) -> list[dict[str, object]]:
    return [_as_dict(r) for r in _as_list(_server_rest(doc).get("resource"))]


def _security_declares_oauth(doc: dict[str, object]) -> bool:
    for rest in _as_list(doc.get("rest")):
        security = _as_dict(_as_dict(rest).get("security"))
        for service in _as_list(security.get("service")):
            for coding in _as_list(_as_dict(service).get("coding")):
                code = _as_str(_as_dict(coding).get("code")) or ""
                if code.upper().replace("-", "") in {"SMARTONFHIR", "OAUTH", "OAUTH2"}:
                    return True
    return False


def _security_cors(doc: dict[str, object]) -> bool | None:
    """``rest.security.cors`` when present as a boolean, or ``None`` when omitted."""
    rest = _server_rest(doc)
    security = _as_dict(rest.get("security"))
    raw = security.get("cors")
    return raw if isinstance(raw, bool) else None


def _security_oauth_uris(doc: dict[str, object]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """``(authorize_uris, token_uris)`` declared in ``rest.security``'s ``oauth-uris`` extension."""
    authorize: list[str] = []
    token: list[str] = []
    for rest in _as_list(doc.get("rest")):
        security = _as_dict(_as_dict(rest).get("security"))
        for ext in _as_list(security.get("extension")):
            ext_d = _as_dict(ext)
            url = _as_str(ext_d.get("url")) or ""
            if not url.lower().endswith("oauth-uris"):
                continue
            for sub in _as_list(ext_d.get("extension")):
                sub_d = _as_dict(sub)
                sub_url = (_as_str(sub_d.get("url")) or "").lower()
                val = (
                    _as_str(sub_d.get("valueUri"))
                    or _as_str(sub_d.get("valueUrl"))
                    or _as_str(sub_d.get("valueString"))
                )
                if val is None:
                    continue
                if sub_url == "authorize" and val not in authorize:
                    authorize.append(val)
                elif sub_url == "token" and val not in token:
                    token.append(val)
    return tuple(authorize), tuple(token)


def _canonical(value: object) -> str | None:
    """A canonical URL, whether written as one or as a Reference-shaped object.

    R4 types ``rest.resource.profile`` as a canonical string, and servers migrated from STU3
    sometimes still send ``{"reference": "..."}``. Reading both costs nothing and avoids
    concluding "nothing declared" from a shape difference.
    """
    if isinstance(value, str):
        return _as_str(value)
    if isinstance(value, dict):
        return _as_str(value.get("reference"))
    return None


def _conformance_profiles(
    doc: dict[str, object], resources: list[dict[str, object]]
) -> list[tuple[str, str]]:
    """Every profile canonical the document declares, tagged with the element it came from.

    R4 gives a server several honest places to declare conformance. Reading one of them and
    publishing "no recognized interoperability profiles declared" states a conclusion about all
    of them.
    """
    found: list[tuple[str, str]] = []
    for element, raw in (
        ("CapabilityStatement.instantiates", doc.get("instantiates")),
        ("CapabilityStatement.imports", doc.get("imports")),
        ("meta.profile", _as_dict(doc.get("meta")).get("profile")),
    ):
        for value in _as_list(raw):
            canonical = _canonical(value)
            if canonical:
                found.append((element, canonical))
    for resource in resources:
        for value in _as_list(resource.get("supportedProfile")):
            canonical = _canonical(value)
            if canonical:
                found.append(("rest.resource.supportedProfile", canonical))
        single = _canonical(resource.get("profile"))
        if single:
            found.append(("rest.resource.profile", single))
    return found


def _resource_interactions(
    resources: list[dict[str, object]],
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Interaction codes per declared resource type, sorted, duplicates merged.

    A type declared more than once in one ``rest`` block becomes one entry whose interactions are
    the union, so a document that splits a type across two entries is not read as two resources
    with half the interactions each. ``resource_count`` deliberately still counts entries rather
    than types: it is a fingerprint field, and changing what it counts would rewrite the meaning
    of every drift observation already on record.
    """
    interactions: dict[str, set[str]] = {}
    for resource in resources:
        type_name = _as_str(resource.get("type"))
        if type_name is None:
            continue
        codes = interactions.setdefault(type_name, set())
        for entry in _as_list(resource.get("interaction")):
            code = _as_str(_as_dict(entry).get("code"))
            if code:
                codes.add(code)
    return tuple((name, tuple(sorted(codes))) for name, codes in sorted(interactions.items()))


@dataclass(frozen=True)
class _Declarations:
    """What the matrix reads from the server block, gathered in one pass."""

    interaction_entries: int
    search_parameters: tuple[tuple[str, str, str | None, str | None], ...]
    operations: tuple[tuple[str | None, str, str | None], ...]
    system_interactions: tuple[str, ...]
    resource_profiles: tuple[tuple[str, tuple[str, ...]], ...]
    unreadable: int


def _named(items: object, key: str) -> tuple[list[dict[str, object]], int]:
    """The entries of ``items`` carrying a readable ``key``, and how many did not."""
    readable: list[dict[str, object]] = []
    unreadable = 0
    for item in _as_list(items):
        entry = _as_dict(item)
        if _as_str(entry.get(key)) is None:
            unreadable += 1
        else:
            readable.append(entry)
    return readable, unreadable


def _declarations(rest: dict[str, object], resources: list[dict[str, object]]) -> _Declarations:
    """Search parameters, operations, profiles and server-level entries, as declared."""
    search: list[tuple[str, str, str | None, str | None]] = []
    operations: list[tuple[str | None, str, str | None]] = []
    profiles: dict[str, set[str]] = {}
    entries = 0
    unreadable = 0
    for resource in resources:
        type_name = _as_str(resource.get("type"))
        if type_name is None:
            unreadable += 1
            continue
        coded, missing = _named(resource.get("interaction"), "code")
        entries += len(coded)
        unreadable += missing
        params, missing = _named(resource.get("searchParam"), "name")
        unreadable += missing
        search.extend(
            (type_name, str(p["name"]), _as_str(p.get("type")), _as_str(p.get("definition")))
            for p in params
        )
        ops, missing = _named(resource.get("operation"), "name")
        unreadable += missing
        operations.extend((type_name, str(o["name"]), _as_str(o.get("definition"))) for o in ops)
        declared = profiles.setdefault(type_name, set())
        declared.update(
            c for c in (_canonical(v) for v in _as_list(resource.get("supportedProfile"))) if c
        )
        single = _canonical(resource.get("profile"))
        if single:
            declared.add(single)
    server_ops, missing = _named(rest.get("operation"), "name")
    unreadable += missing
    operations.extend((None, str(o["name"]), _as_str(o.get("definition"))) for o in server_ops)
    server_codes, missing = _named(rest.get("interaction"), "code")
    unreadable += missing
    return _Declarations(
        interaction_entries=entries,
        search_parameters=tuple(search),
        operations=tuple(operations),
        system_interactions=tuple(sorted({str(i["code"]) for i in server_codes})),
        resource_profiles=tuple(
            (name, tuple(sorted(canonicals))) for name, canonicals in sorted(profiles.items())
        ),
        unreadable=unreadable,
    )


def _non_r4_types(
    fhir_version: str | None, resource_interactions: tuple[tuple[str, tuple[str, ...]], ...]
) -> tuple[str, ...]:
    """Declared ``rest.resource.type`` strings outside the FHIR R4 (or R4B) ``ResourceType`` set.

    Evaluated only when ``fhirVersion`` is omitted or declares R4 (``4.0.*``) or R4B (``4.3.*``);
    STU3 and R5 documents carry their own value sets and always yield ``()`` here.
    """
    if fhir_version is not None and not fhir_version.startswith(("4.0", "4.3")):
        return ()
    allowed = (
        R4_RESOURCE_TYPES | R4B_ADDED_RESOURCE_TYPES
        if fhir_version is not None and fhir_version.startswith("4.3")
        else R4_RESOURCE_TYPES
    )
    return tuple(name for name, _ in resource_interactions if name not in allowed)


def parse_capability(body: bytes) -> CapabilityFacts:
    digest = hashlib.sha256(body).hexdigest()
    try:
        doc_raw = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        return CapabilityFacts(
            parsed=False, parse_error=f"not JSON: {type(exc).__name__}", document_sha256=digest
        )
    doc = _as_dict(doc_raw)
    if not doc:
        return CapabilityFacts(
            parsed=False, parse_error="JSON body is not an object", document_sha256=digest
        )
    if doc.get("resourceType") != "CapabilityStatement":
        return CapabilityFacts(
            parsed=True,
            resource_type_ok=False,
            parse_error=f"resourceType is {doc.get('resourceType')!r}",
            document_sha256=digest,
        )

    software = _as_dict(doc.get("software"))
    implementation = _as_dict(doc.get("implementation"))
    resources = _rest_resources(doc)
    declarations = _declarations(_server_rest(doc), resources)
    with_interactions = sum(1 for r in resources if _as_list(r.get("interaction")))
    profiles: list[str] = []
    for r in resources:
        for p in _as_list(r.get("supportedProfile")):
            if isinstance(p, str):
                profiles.append(p)

    guides = tuple(
        c for c in (_canonical(v) for v in _as_list(doc.get("implementationGuide"))) if c
    )
    oauth_auth, oauth_tok = _security_oauth_uris(doc)
    fhir_ver = _as_str(doc.get("fhirVersion"))
    res_interactions = _resource_interactions(resources)
    return CapabilityFacts(
        parsed=True,
        resource_type_ok=True,
        fhir_version=fhir_ver,
        software_name=_as_str(software.get("name")),
        software_version=_as_str(software.get("version")),
        implementation_description=_as_str(implementation.get("description")),
        title=_as_str(doc.get("title")),
        name=_as_str(doc.get("name")),
        publisher=_as_str(doc.get("publisher")),
        resource_count=len(resources),
        resources_with_interactions=with_interactions,
        supported_profiles=tuple(profiles),
        conformance_profiles=tuple(_conformance_profiles(doc, resources)),
        resource_interactions=res_interactions,
        declares_oauth_security=_security_declares_oauth(doc),
        document_sha256=digest,
        interaction_entries=declarations.interaction_entries,
        search_parameters=declarations.search_parameters,
        operations=declarations.operations,
        system_interactions=declarations.system_interactions,
        resource_profiles=declarations.resource_profiles,
        unreadable_declarations=declarations.unreadable,
        implementation_guides=guides,
        security_cors=_security_cors(doc),
        oauth_authorize_uris=oauth_auth,
        oauth_token_uris=oauth_tok,
        non_r4_resource_types=_non_r4_types(fhir_ver, res_interactions),
    )


_SMART_LIST_FIELDS: tuple[tuple[str, str], ...] = (
    ("token_endpoint_auth_methods_supported", "token_endpoint_auth_methods"),
    ("grant_types_supported", "grant_types"),
    ("capabilities", "capabilities"),
    ("scopes_supported", "scopes"),
    ("code_challenge_methods_supported", "code_challenge_methods"),
)


def _smart_lists(
    doc: dict[str, object],
) -> tuple[dict[str, tuple[str, ...] | None], tuple[str, ...]]:
    """The four list fields, each absent, empty or read, and the names of any malformed one."""
    read: dict[str, tuple[str, ...] | None] = {}
    malformed: list[str] = []
    for key, attribute in _SMART_LIST_FIELDS:
        value = doc.get(key)
        if key not in doc:
            read[attribute] = None
        elif isinstance(value, list) and all(isinstance(item, str) for item in value):
            read[attribute] = tuple(value)
        else:
            read[attribute] = None
            malformed.append(key)
    return read, tuple(malformed)


def parse_smart(body: bytes) -> SmartFacts:
    try:
        doc_raw = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        return SmartFacts(parsed=False, parse_error=f"not JSON: {type(exc).__name__}")
    if isinstance(doc_raw, dict) and not doc_raw:
        return SmartFacts(
            parsed=False,
            empty_object=True,
            parse_error="the document is an empty JSON object, so it declares no field",
        )
    doc = _as_dict(doc_raw)
    if not doc:
        return SmartFacts(parsed=False, parse_error="JSON body is not an object")
    lists, malformed = _smart_lists(doc)
    auth_ep = _as_str(doc.get("authorization_endpoint"))
    tok_ep = _as_str(doc.get("token_endpoint"))
    return SmartFacts(
        parsed=True,
        has_authorization_endpoint=auth_ep is not None,
        has_token_endpoint=tok_ep is not None,
        authorization_endpoint=auth_ep,
        token_endpoint=tok_ep,
        token_endpoint_auth_methods=lists["token_endpoint_auth_methods"],
        grant_types=lists["grant_types"],
        capabilities=lists["capabilities"],
        scopes=lists["scopes"],
        code_challenge_methods=lists["code_challenge_methods"],
        malformed_fields=malformed,
    )
