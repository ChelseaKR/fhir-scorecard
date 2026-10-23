"""The owner pack for opening the paid tier says what the code and Terraform say.

``docs/tier-owner-pack/`` is prose and one JSON file the owner applies by hand. Nothing runs it,
so nothing would notice if the price in the JSON drifted from ``data/bundle/plan.json``, if a
resource count went stale after a Terraform edit, or if a secret name were mistyped. These tests
compare each of those against the source of truth. None of them reads daily-rewritten data, and
none assumes the tier is closed, so they stay true on the pull request that opens it.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from fhir_scorecard import site

REPO = Path(__file__).resolve().parents[1]
PACK = REPO / "docs" / "tier-owner-pack"
MAIN_TF = (REPO / "infra" / "compliance-bundle" / "main.tf").read_text(encoding="utf-8")
SETUP_SH = (REPO / "scripts" / "stripe-setup.sh").read_text(encoding="utf-8")
WEBHOOK_PY = (REPO / "infra" / "compliance-bundle" / "webhook_handler.py").read_text("utf-8")
PLAN = json.loads((REPO / "data" / "bundle" / "plan.json").read_text(encoding="utf-8"))


def _objects() -> dict[str, Any]:
    return json.loads((PACK / "stripe-objects.json").read_text(encoding="utf-8"))


def _price_problems(objects: dict[str, Any]) -> list[str]:
    problems = []
    prices = {p["plan"]: p for p in objects["prices"]}
    if tuple(prices) != site.BUNDLE_PLANS:
        problems.append(f"plans {tuple(prices)} are not {site.BUNDLE_PLANS}")
    for key, price in prices.items():
        planned = PLAN["products"].get(key)
        if planned is None:
            problems.append(f"{key} is not in plan.json")
            continue
        if price["unit_amount"] != planned["price"] * 100:
            problems.append(f"{key} unit_amount {price['unit_amount']} != plan.json price")
        if price["page_label"] != planned["label"]:
            problems.append(f"{key} label differs from plan.json")
        if price["nickname"] != key or price["currency"] != PLAN["currency"].lower():
            problems.append(f"{key} nickname or currency differs")
    if {link["plan"] for link in objects["payment_links"]} != set(prices):
        problems.append("payment links do not cover exactly the priced plans")
    return problems


def _object_problems(objects: dict[str, Any]) -> list[str]:
    """Where the JSON the owner applies disagrees with what the repository sells."""
    problems = _price_problems(objects)
    if f'--name "{objects["product"]["name"]}"' not in SETUP_SH:
        problems.append("product name differs from scripts/stripe-setup.sh")
    if f'--description "{objects["product"]["description"]}"' not in SETUP_SH:
        problems.append("product description differs from scripts/stripe-setup.sh")
    setup_form = "/bundle/setup/?session_id={CHECKOUT_SESSION_ID}"
    if any(
        setup_form not in link["after_completion_redirect_url"] for link in objects["payment_links"]
    ):
        problems.append("redirect url is not the setup form with the session id")
    events = tuple(re.findall(r'"(checkout\.session\.[a-z_]+)"', _checkout_events_source()))
    if tuple(objects["webhook"]["events"]) != events:
        problems.append(f"webhook events {objects['webhook']['events']} != handler {events}")
    return problems


def _checkout_events_source() -> str:
    match = re.search(r"CHECKOUT_EVENTS = \((.*?)\)", WEBHOOK_PY, re.DOTALL)
    assert match, "webhook_handler.py has no CHECKOUT_EVENTS"
    return match.group(1)


def test_the_stripe_objects_agree_with_the_plan_the_script_and_the_webhook() -> None:
    assert _object_problems(_objects()) == []


def test_negative_control_a_drifted_price_label_or_event_is_found() -> None:
    clean = _objects()
    for mutate, expected in (
        (lambda o: o["prices"][1].__setitem__("unit_amount", 29900), "unit_amount"),
        (lambda o: o["prices"][0].__setitem__("page_label", "One archive"), "label"),
        (lambda o: o["webhook"]["events"].pop(), "webhook events"),
        (lambda o: o["product"].__setitem__("name", "Something else"), "product name"),
    ):
        broken = copy.deepcopy(clean)
        mutate(broken)
        assert broken != clean, "sabotage did not apply"
        assert any(expected in p for p in _object_problems(broken)), expected


def _resource_addresses() -> list[str]:
    return [f"{t}.{n}" for t, n in re.findall(r'^resource "(\w+)" "(\w+)"', MAIN_TF, re.M)]


def _terraform_doc_problems(doc: str, addresses: list[str]) -> list[str]:
    problems = [f"{a} is not in 02-terraform.md" for a in addresses if f"`{a}`" not in doc]
    if f"The {len(addresses)} resources" not in doc:
        problems.append(f"the heading does not say {len(addresses)}")
    return problems


def test_the_terraform_page_lists_every_resource_and_the_count() -> None:
    addresses = _resource_addresses()
    assert len(addresses) == 28
    doc = (PACK / "02-terraform.md").read_text(encoding="utf-8")
    assert _terraform_doc_problems(doc, addresses) == []
    rows = re.findall(r"^\| (\d+) \| `", doc, re.M)
    assert [int(r) for r in rows] == list(range(1, len(addresses) + 1))


def test_negative_control_a_missing_resource_or_stale_count_is_found() -> None:
    addresses = _resource_addresses()
    doc = (PACK / "02-terraform.md").read_text(encoding="utf-8")
    dropped = doc.replace("`aws_s3_bucket_policy.artifacts`", "`removed`")
    assert dropped != doc, "sabotage did not apply"
    assert _terraform_doc_problems(dropped, addresses)
    stale = doc.replace("The 28 resources", "The 27 resources")
    assert stale != doc, "sabotage did not apply"
    assert _terraform_doc_problems(stale, addresses)


def _secret_problems(doc: str) -> list[str]:
    prefix = re.search(r'variable "ssm_prefix" \{.*?default\s+= "([^"]+)"', MAIN_TF, re.S)
    names = re.search(r"secret_names\s+=\s+\[(.*?)\]", MAIN_TF)
    assert prefix and names
    wanted = [f"{prefix.group(1)}/{n}" for n in re.findall(r'"([a-z-]+)"', names.group(1))]
    found = [w for w in wanted if f"`{w}`" in doc]
    return [] if found == wanted and len(wanted) == 3 else [f"missing from the doc: {wanted}"]


def test_the_secrets_page_names_the_three_ssm_parameters_exactly() -> None:
    assert _secret_problems((PACK / "03-secrets-and-names.md").read_text(encoding="utf-8")) == []


def test_negative_control_a_mistyped_parameter_name_is_found() -> None:
    doc = (PACK / "03-secrets-and-names.md").read_text(encoding="utf-8")
    broken = doc.replace("github-dispatch-token", "github-dispatch-tokens")
    assert broken != doc, "sabotage did not apply"
    assert _secret_problems(broken)


SECRET_SHAPES = re.compile(r"\b(?:rk|sk|pk)_(?:test|live)_[A-Za-z0-9]{8,}|whsec_[A-Za-z0-9]{8,}")


def test_the_pack_holds_no_secret_shaped_value_and_every_file_is_listed() -> None:
    readme = (PACK / "README.md").read_text(encoding="utf-8")
    for path in sorted(PACK.iterdir()):
        assert not SECRET_SHAPES.search(path.read_text(encoding="utf-8")), path.name
        if path.name != "README.md":
            assert f"`{path.name}`" in readme, path.name


def test_negative_control_the_secret_pattern_catches_a_pasted_key() -> None:
    pasted = "export STRIPE_API_KEY=rk_live_51Habcdefghijklmnop"
    assert SECRET_SHAPES.search(pasted)
    assert not SECRET_SHAPES.search("a key that starts rk_live_ and is never written out")


def test_the_pack_never_flips_the_flag_itself() -> None:
    """The flip is the owner's one-line pull request; no file here may carry the open value."""
    for path in PACK.glob("*.json"):
        assert '"paymentsAvailable": true' not in path.read_text(encoding="utf-8")
