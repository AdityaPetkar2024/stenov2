from __future__ import annotations

import time
from contextlib import contextmanager

from fastapi import HTTPException

from ..store import get_store


def fields_dict(case_id: str, only_confirmed: bool = False) -> dict[str, str]:
    return {f["field_key"]: f["field_value"] for f in get_store().get_fields(case_id)
            if f["confirmed"] or not only_confirmed}


def load_case(case_id: str) -> dict:
    c = get_store().get_case(case_id)
    if not c:
        raise HTTPException(404, "case not found")
    return c


@contextmanager
def traced(case_id, tool: str, inp):
    t0 = time.time()
    box: dict = {}
    yield box
    get_store().add_trace(case_id, tool, inp, box.get("out"), int((time.time() - t0) * 1000))


def full_case(case_id: str) -> dict:
    s = get_store()
    c = load_case(case_id)
    c["fields"] = s.get_fields(case_id)
    c["events"] = s.list_events(case_id)
    return c
