
import sys
import json
import pytest

from pathlib import Path
from app.access_control import is_visible, load_users
from app.core.config import MANIFEST_PATH, USERS_PATH

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


users = load_users(USERS_PATH)

falcon  = dict(collection="contracts",
              access_roles=["corporate_counsel", "general_counsel"],
              matter_id="MTR-017")


def test_assigned_corporate_counsel_sees_falcon():
    assert is_visible(users["adv.rao"], **falcon) is True

def test_unassigned_corporate_counsel_sees_falcon():
    assert is_visible(users["adv.nair"], **falcon) is False


def test_paralegal_is_blocked_by_access_roles():
    assert is_visible(users["para.sneha"], **falcon) is False



with open(MANIFEST_PATH) as f:
    documents = json.load(f)

## Use pytest.mark.parametrize, which runs one test per user and checks each count 
# against the expected number from docs/Access_Control.md.

@pytest.mark.parametrize("username, expected", [
    ("gc.sharma", 19),
    ("adv.rao", 10),
    ("adv.nair", 9),
    ("adv.khan", 11),
    ("adv.iyer", 10),
    ("comp.deshpande", 8),
    ("comp.bose", 7),
    ("para.sneha", 7),
])


def test_visible_document_count(username, expected):
    visible = [d for d in documents
               if is_visible(users[username], d["collection"], d["access_roles"], d["matter_id"])]
    assert len(visible) == expected