"""
tests/test_product_profile.py
Kiểm tra việc ép kiểu output LLM khi dựng ProductProfile.
Model nhỏ (gemma3:1b) trả list cho trường text, trước đây làm pydantic
báo "Input should be a valid string" và sập tầng bóc tách.

Chạy: python -m tests.test_product_profile
"""
from app.extraction.schemas.product_profile import ProductProfile


def test_list_for_material_and_function_is_joined():
    """Đây là ca lỗi thực tế: material=['rau','củ','lá'], function=['ăn','luộc',...]."""
    profile = ProductProfile(
        submission_id="s1",
        description="Rau cu tuoi",
        material=["rau", "củ", "lá"],
        function=["ăn", "luộc", "hấp", "xào"],
    )
    assert profile.material == "rau, củ, lá"
    assert profile.function == "ăn, luộc, hấp, xào"


def test_plain_strings_pass_through_unchanged():
    profile = ProductProfile(
        submission_id="s1", description="mo ta", material="nhựa PVC", brand="ABC"
    )
    assert profile.material == "nhựa PVC"
    assert profile.brand == "ABC"
    assert profile.description == "mo ta"


def test_nested_object_is_flattened():
    profile = ProductProfile(
        submission_id="s1",
        description="x",
        material={"chinh": "thep", "phu": ["nhua", "cao su"]},
    )
    assert profile.material == "chinh: thep, phu: nhua, cao su"


def test_numbers_are_stringified():
    profile = ProductProfile(submission_id="s1", description="x", origin_country=84)
    assert profile.origin_country == "84"


def test_empty_and_none_become_none_except_description():
    profile = ProductProfile(
        submission_id="s1", description="x", material=[], function=None, brand=""
    )
    assert profile.material is None
    assert profile.function is None
    assert profile.brand == ""


def test_description_never_becomes_none():
    """description là bắt buộc; list rỗng hoặc None phải thành chuỗi rỗng, không được lỗi."""
    assert ProductProfile(submission_id="s1", description=[]).description == ""
    assert ProductProfile(submission_id="s1", description=None).description == ""
    assert ProductProfile(submission_id="s1", description=["a", "b"]).description == "a, b"


def test_attributes_with_nested_values_are_flattened():
    profile = ProductProfile(
        submission_id="s1",
        description="x",
        attributes={"kich_thuoc": {"dai": 10, "rong": 5}, "mau": ["do", "xanh"], "so": 7},
    )
    assert profile.attributes == {
        "kich_thuoc": "dai: 10, rong: 5",
        "mau": "do, xanh",
        "so": "7",
    }


def test_attributes_non_dict_becomes_empty():
    assert ProductProfile(submission_id="s1", description="x", attributes=["a"]).attributes == {}
    assert ProductProfile(submission_id="s1", description="x", attributes="rac").attributes == {}


if __name__ == "__main__":
    failures = 0
    for name, func in sorted(globals().items()):
        if not name.startswith("test_") or not callable(func):
            continue
        try:
            func()
            print(f"PASS  {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL  {name}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
    print(f"\n{failures} failed")
    raise SystemExit(1 if failures else 0)
