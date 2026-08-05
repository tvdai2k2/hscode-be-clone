"""
tests/test_llm_explainer.py
Kiểm tra việc chuẩn hóa output LLM. Model nhỏ (gemma3:1b) trả cấu trúc
không ổn định; trước đây dict không có khóa 'results' làm vòng lặp ở
orchestrator chạy trên key string -> TypeError làm sập cả pipeline.

Chạy: python -m tests.test_llm_explainer
"""
import json

from app.ranking.generation.llm_explainer import LLMExplainer

normalize = LLMExplainer._normalize


def test_plain_list_passes_through():
    content = json.dumps([{"hs_code": "01012100", "confidence": 0.9, "reasoning": "x"}])
    assert normalize(content) == [{"hs_code": "01012100", "confidence": 0.9, "reasoning": "x"}]


def test_list_wrapped_in_known_keys():
    for key in ("results", "suggestions", "candidates", "data", "items"):
        content = json.dumps({key: [{"hs_code": "0101", "confidence": 0.5}]})
        assert normalize(content) == [{"hs_code": "0101", "confidence": 0.5}], key


def test_single_dict_is_wrapped_into_list():
    content = json.dumps({"hs_code": "0101", "confidence": 0.5, "reasoning": "y"})
    assert normalize(content) == [{"hs_code": "0101", "confidence": 0.5, "reasoning": "y"}]


def test_dict_without_hs_code_returns_empty_instead_of_crashing():
    """Đây là ca gây sập pipeline trước khi sửa."""
    assert normalize(json.dumps({"ket_qua": "khong xac dinh"})) == []
    assert normalize(json.dumps({"confidence": 0.5})) == []


def test_invalid_or_empty_json_returns_empty():
    assert normalize("day khong phai json") == []
    assert normalize("") == []
    assert normalize(None) == []


def test_non_dict_elements_are_filtered_out():
    content = json.dumps([{"hs_code": "0101"}, "rac", 123, None, {"khong_co_ma": 1}])
    assert normalize(content) == [{"hs_code": "0101"}]


def test_scalar_json_returns_empty():
    assert normalize(json.dumps("chuoi")) == []
    assert normalize(json.dumps(42)) == []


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
    print(f"\n{failures} failed")
    raise SystemExit(1 if failures else 0)
