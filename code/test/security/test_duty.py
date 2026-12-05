"""Separation of duty by staff ID (AGENTS I2, 11.2; edge catalogue 'People and decisions')."""

from dataclasses import dataclass

import pytest

from mcv.adapters.models import HeaderRow
from mcv.app.authz import Actor, Refused, check_duty

# REQ-1001: requestor NAC101, approver NAC900 (AGENTS 3.3). maker1 (NAC800) submitted it.
HEADER = HeaderRow(request_id="REQ-1001", customer_id="CUST-9001", requestor="NAC101", approver="NAC900")
HEADER_DICT = {"request_id": "REQ-1001", "customer_id": "CUST-9001", "requestor": "NAC101", "approver": "NAC900"}
SUBMITTER = "NAC800"


def person(staff_id):
    return Actor(user="someone", staff_id=staff_id, role="operator")


@pytest.mark.parametrize("header", [HEADER, HEADER_DICT], ids=["dataclass", "dict"])
def test_independent_checker_is_allowed(header):
    assert check_duty(person("NAC905"), header, SUBMITTER) is True


@pytest.mark.parametrize("header", [HEADER, HEADER_DICT], ids=["dataclass", "dict"])
@pytest.mark.parametrize("staff", ["NAC101", "NAC900", "NAC800"], ids=["requestor", "approver", "submitter"])
def test_requestor_approver_and_submitter_are_refused(header, staff):
    with pytest.raises(Refused) as caught:
        check_duty(person(staff), header, SUBMITTER)
    assert caught.value.code == "refused: separation of duty"


@pytest.mark.parametrize("staff", [
    "nac101",              # case
    " NAC101",             # leading space
    "NAC101 \t",           # trailing whitespace
    "NAC​101",        # zero-width space inside
    "‌NAC101",        # zero-width non-joiner
    "NAC101‍",        # zero-width joiner
    "⁠NAC101",        # word joiner
    "﻿NAC101",        # byte-order mark
    " NAC101 ",  # non-breaking spaces
    "Nac​900 ",       # approver, mixed tricks
    "ＮＡＣ８００",           # full-width look-alike of the submitter
])
def test_disguised_staff_ids_are_still_refused(staff):
    with pytest.raises(Refused):
        check_duty(person(staff), HEADER, SUBMITTER)


def test_disguised_header_and_submitter_values_still_match():
    header = {"request_id": "REQ-1001", "customer_id": "CUST-9001",
              "requestor": " nac​101 ", "approver": "NAC900﻿"}
    with pytest.raises(Refused):
        check_duty(person("NAC101"), header, SUBMITTER)
    with pytest.raises(Refused):
        check_duty(person("NAC800"), HEADER, " nac800")


def test_raw_header_column_names_are_also_checked():
    # A header passed straight from the source keeps requestor_id / approver_id.
    header = {"request_id": "REQ-1001", "customer_id": "CUST-9001",
              "requestor_id": "NAC101", "approver_id": "NAC900"}
    with pytest.raises(Refused):
        check_duty(person("NAC101"), header, SUBMITTER)
    with pytest.raises(Refused):
        check_duty(person("NAC900"), header, SUBMITTER)
    assert check_duty(person("NAC905"), header, SUBMITTER) is True


@dataclass(frozen=True)
class HeaderWithExecutor:
    request_id: str
    customer_id: str
    requestor: str
    approver: str
    executor: str = ""


def test_executor_is_checked_when_mapped():
    header = HeaderWithExecutor("REQ-1001", "CUST-9001", "NAC101", "NAC900", executor="NAC777")
    with pytest.raises(Refused):
        check_duty(person("nac777"), header, SUBMITTER)
    with pytest.raises(Refused):
        check_duty(person("NAC777"), {**HEADER_DICT, "executor": "NAC777"}, SUBMITTER)
    assert check_duty(person("NAC905"), header, SUBMITTER) is True


def test_blank_executor_is_treated_as_not_mapped():
    header = HeaderWithExecutor("REQ-1001", "CUST-9001", "NAC101", "NAC900", executor="  ")
    assert check_duty(person("NAC905"), header, SUBMITTER) is True
    assert check_duty(person("NAC905"), {**HEADER_DICT, "executor": None}, SUBMITTER) is True


@pytest.mark.parametrize("staff", [None, "", "   ", "​​", " "])
def test_blank_actor_staff_id_is_refused(staff):
    with pytest.raises(Refused) as caught:
        check_duty({"user": "x", "staff_id": staff, "role": "operator"}, HEADER, SUBMITTER)
    assert caught.value.code == "refused: missing staff id"


@pytest.mark.parametrize("field", ["requestor", "approver"])
@pytest.mark.parametrize("value", [None, "", " ", "​"])
def test_header_without_requestor_or_approver_is_refused(field, value):
    # Duty cannot be proven without both people; when unsure, refuse.
    header = {**HEADER_DICT, field: value}
    with pytest.raises(Refused) as caught:
        check_duty(person("NAC905"), header, SUBMITTER)
    assert caught.value.code == "refused: duty data missing"


@pytest.mark.parametrize("submitter", [None, "", "  ", "​"])
def test_blank_submitter_is_refused(submitter):
    with pytest.raises(Refused) as caught:
        check_duty(person("NAC905"), HEADER, submitter)
    assert caught.value.code == "refused: duty data missing"


def test_missing_header_is_refused():
    with pytest.raises(Refused):
        check_duty(person("NAC905"), None, SUBMITTER)


def test_dict_actor_is_supported():
    with pytest.raises(Refused):
        check_duty({"user": "requestor101", "staff_id": "NAC101", "role": "operator"}, HEADER, SUBMITTER)
    assert check_duty({"user": "checker2", "staff_id": "NAC906", "role": "operator"}, HEADER, SUBMITTER) is True


def test_refusal_is_a_permission_error():
    with pytest.raises(PermissionError):
        check_duty(person("NAC101"), HEADER, SUBMITTER)
