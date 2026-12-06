#!/usr/bin/env python3
"""
Unit tests for AI Buddy backend — parse_ollama_response, _deduplicate_text,
_deduplicate_actions, extract_json, and _clamp_num.

Run: python3 test_app.py
"""
import sys
import os
import json
import importlib.util

# ---------------------------------------------------------------------------
# Import app.py as a module (avoids running the Flask server)
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("app", os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py"))
app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)

parse_ollama_response = app_module.parse_ollama_response
_deduplicate_text = app_module._deduplicate_text
_deduplicate_actions = app_module._deduplicate_actions
extract_json = app_module.extract_json
_clamp_num = app_module._clamp_num

# ---------------------------------------------------------------------------
# Test harness
# ---------------------------------------------------------------------------
PASS = 0
FAIL = 0
ERRORS = []

def check(name, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        ERRORS.append(f"{name}: {detail}")
        print(f"  ❌ {name} — {detail}")

def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

# ===========================================================================
# 1. extract_json
# ===========================================================================
section("1. extract_json")

# 1a. Clean JSON object
r = extract_json('{"reply":"Hi!","keywords":["hi"],"actions":[]}')
check("clean JSON object", r is not None and r.get("reply") == "Hi!", f"got {r}")

# 1b. JSON with surrounding text
r = extract_json('Sure! Here is the response: {"reply":"Hello!","keywords":[],"actions":[]} Hope that helps!')
check("JSON with surrounding text", r is not None and r.get("reply") == "Hello!", f"got {r}")

# 1c. JSON in code fences
r = extract_json('```json\n{"reply":"Yo!","keywords":[],"actions":[]}\n```')
check("JSON in code fences", r is not None and r.get("reply") == "Yo!", f"got {r}")

# 1d. JSON array
r = extract_json('[{"reply":"A"},{"reply":"B"}]')
check("JSON array", r is not None and isinstance(r, list) and len(r) == 2, f"got {r}")

# 1e. No JSON at all
r = extract_json('just plain text with no json')
check("no JSON returns None", r is None, f"got {r}")

# 1f. Nested JSON object
r = extract_json('{"reply":"{\"reply\":\"inner\"}","keywords":[]}')
check("nested JSON string in reply", r is not None and isinstance(r, dict), f"got {r}")

# ===========================================================================
# 2. _deduplicate_text
# ===========================================================================
section("2. _deduplicate_text")

# 2a. English repeated sentence
result = _deduplicate_text("Hi! Hi! Hi!")
check("English repeated 'Hi!'", result == "Hi!", f"got '{result}'")

# 2b. English repeated full sentence
result = _deduplicate_text("Yum! A banana! Yum! A banana!")
check("English repeated sentence", result == "Yum! A banana!", f"got '{result}'")

# 2c. Japanese repeated sentence
result = _deduplicate_text("こんにちは！こんにちは！こんにちは！")
check("Japanese repeated 'こんにちは！'", result == "こんにちは！", f"got '{result}'")

# 2d. Japanese mixed
result = _deduplicate_text("バナナ！バナナ！バナナ！")
check("Japanese repeated 'バナナ！'", result == "バナナ！", f"got '{result}'")

# 2e. No repetition (should be unchanged)
result = _deduplicate_text("Hello! How are you?")
check("No repetition unchanged", result == "Hello! How are you?", f"got '{result}'")

# 2f. Empty string
result = _deduplicate_text("")
check("Empty string", result == "", f"got '{result}'")

# 2g. Very short string (< 5 chars)
result = _deduplicate_text("Hi!")
check("Short string passthrough", result == "Hi!", f"got '{result}'")

# 2h. Non-consecutive duplicates
result = _deduplicate_text("Hello! World! Hello!")
check("Non-consecutive duplicates", result == "Hello! World!", f"got '{result}'")

# 2i. Case-insensitive dedup
result = _deduplicate_text("Hello! hello! HELLO!")
check("Case-insensitive dedup", result == "Hello!", f"got '{result}'")

# ===========================================================================
# 3. _deduplicate_actions
# ===========================================================================
section("3. _deduplicate_actions")

# 3a. Duplicate spawn actions
actions = [
    {"type": "spawn", "object": "banana", "x": 50, "y": 60},
    {"type": "spawn", "object": "banana", "x": 30, "y": 40},
    {"type": "spawn", "object": "ball", "x": 70, "y": 50},
]
result = _deduplicate_actions(actions)
check("Duplicate spawn removed", len(result) == 2, f"got {len(result)} actions: {result}")
check("First banana kept", result[0]["object"] == "banana", f"got {result[0]}")
check("Ball kept", result[1]["object"] == "ball", f"got {result[1]}")

# 3b. Duplicate background actions
actions = [
    {"type": "background", "theme": "space"},
    {"type": "background", "theme": "space"},
    {"type": "background", "theme": "beach"},
]
result = _deduplicate_actions(actions)
check("Duplicate background removed", len(result) == 2, f"got {len(result)} actions: {result}")
check("Space kept first", result[0]["theme"] == "space", f"got {result[0]}")
check("Beach kept", result[1]["theme"] == "beach", f"got {result[1]}")

# 3c. No duplicates
actions = [
    {"type": "spawn", "object": "banana", "x": 50, "y": 60},
    {"type": "background", "theme": "space"},
]
result = _deduplicate_actions(actions)
check("No duplicates preserved", len(result) == 2, f"got {len(result)} actions")

# 3d. Empty list
result = _deduplicate_actions([])
check("Empty list", result == [], f"got {result}")

# 3e. Mixed types with duplicates
actions = [
    {"type": "spawn", "object": "star", "x": 10, "y": 10},
    {"type": "spawn", "object": "star", "x": 90, "y": 90},
    {"type": "background", "theme": "night"},
    {"type": "background", "theme": "night"},
    {"type": "spawn", "object": "fish", "x": 50, "y": 50},
]
result = _deduplicate_actions(actions)
check("Mixed dedup: 3 unique", len(result) == 3, f"got {len(result)}: {result}")

# ===========================================================================
# 4. _clamp_num
# ===========================================================================
section("4. _clamp_num")

check("clamp in range", _clamp_num(50, 10, 90, 50) == 50, f"got {_clamp_num(50, 10, 90, 50)}")
check("clamp below range", _clamp_num(5, 10, 90, 50) == 10, f"got {_clamp_num(5, 10, 90, 50)}")
check("clamp above range", _clamp_num(95, 10, 90, 50) == 90, f"got {_clamp_num(95, 10, 90, 50)}")
check("clamp invalid type", _clamp_num("abc", 10, 90, 50) == 50, f"got {_clamp_num('abc', 10, 90, 50)}")
check("clamp None", _clamp_num(None, 10, 90, 50) == 50, f"got {_clamp_num(None, 10, 90, 50)}")

# ===========================================================================
# 5. parse_ollama_response — normal case
# ===========================================================================
section("5. parse_ollama_response — normal JSON object")

raw = '{"reply":"Yum! A banana!","keywords":["banana"],"actions":[{"type":"spawn","object":"banana","x":50,"y":60}]}'
result = parse_ollama_response(raw, "banana")
check("reply correct", result["reply"] == "Yum! A banana!", f"got '{result['reply']}'")
check("keywords correct", result["keywords"] == ["banana"], f"got {result['keywords']}")
check("actions correct", len(result["actions"]) == 1 and result["actions"][0]["object"] == "banana", f"got {result['actions']}")

# ===========================================================================
# 6. parse_ollama_response — JSON array (model bug)
# ===========================================================================
section("6. parse_ollama_response — JSON array (model bug)")

# Model returns array of two identical objects
raw = '[{"reply":"Hi!","keywords":["hi"],"actions":[]},{"reply":"Hi!","keywords":["hi"],"actions":[]}]'
result = parse_ollama_response(raw, "hi")
check("Array: reply extracted", result["reply"] == "Hi!", f"got '{result['reply']}'")
check("Array: keywords extracted", result["keywords"] == ["hi"], f"got {result['keywords']}")
check("Array: single result (not duplicated)", "actions" in result, f"got {result}")

# Array with different objects — should pick first valid one
raw = '[{"reply":"First!","keywords":["a"],"actions":[]},{"reply":"Second!","keywords":["b"],"actions":[]}]'
result = parse_ollama_response(raw, "test")
check("Array: picks first object", result["reply"] == "First!", f"got '{result['reply']}'")

# ===========================================================================
# 7. parse_ollama_response — nested JSON in reply field
# ===========================================================================
section("7. parse_ollama_response — nested JSON in reply field")

# Model wraps the real JSON as a string inside "reply"
inner = json.dumps({"reply": "Hello friend!", "keywords": ["hello"], "actions": []})
raw = json.dumps({"reply": inner, "keywords": [], "actions": []})
result = parse_ollama_response(raw, "hello")
check("Nested: reply extracted", result["reply"] == "Hello friend!", f"got '{result['reply']}'")
check("Nested: keywords extracted", result["keywords"] == ["hello"], f"got {result['keywords']}")

# ===========================================================================
# 8. parse_ollama_response — repeated text in reply (dedup)
# ===========================================================================
section("8. parse_ollama_response — repeated text in reply (dedup)")

raw = '{"reply":"Yum! A banana! Yum! A banana! Yum! A banana!","keywords":["banana","banana","banana"],"actions":[{"type":"spawn","object":"banana","x":50,"y":60},{"type":"spawn","object":"banana","x":50,"y":60}]}'
result = parse_ollama_response(raw, "banana banana banana")
check("Dedup: reply deduplicated", result["reply"] == "Yum! A banana!", f"got '{result['reply']}'")
check("Dedup: actions deduplicated", len(result["actions"]) == 1, f"got {len(result['actions'])} actions")

# ===========================================================================
# 9. parse_ollama_response — invalid object name filtered out
# ===========================================================================
section("9. parse_ollama_response — invalid object/theme filtered")

raw = '{"reply":"Sure!","keywords":[],"actions":[{"type":"spawn","object":"dragon","x":50,"y":50},{"type":"background","theme":"underwater"},{"type":"spawn","object":"ball","x":50,"y":50}]}'
result = parse_ollama_response(raw, "dragon")
check("Invalid object filtered", len(result["actions"]) == 1, f"got {len(result['actions'])} actions: {result['actions']}")
check("Valid object kept", result["actions"][0]["object"] == "ball", f"got {result['actions']}")

# ===========================================================================
# 10. parse_ollama_response — raw text fallback (no JSON)
# ===========================================================================
section("10. parse_ollama_response — raw text fallback")

result = parse_ollama_response("I'm just a plain text response!", "hello")
check("Fallback: reply is raw text", result["reply"] == "I'm just a plain text response!", f"got '{result['reply']}'")
check("Fallback: empty keywords", result["keywords"] == [], f"got {result['keywords']}")
check("Fallback: empty actions", result["actions"] == [], f"got {result['actions']}")

# ===========================================================================
# 11. parse_ollama_response — empty raw
# ===========================================================================
section("11. parse_ollama_response — empty raw")

result = parse_ollama_response("", "hello")
check("Empty: fallback reply", result["reply"] == "I'm listening!", f"got '{result['reply']}'")

# ===========================================================================
# 12. Full flow simulation — 'banana banana banana' bug
# ===========================================================================
section("12. Full flow — 'banana banana banana' repetition bug")

# Simulate the exact bug: model returns repeated content in all fields
buggy_raw = json.dumps({
    "reply": "Yum! A banana! Yum! A banana! Yum! A banana!",
    "keywords": ["banana", "banana", "banana"],
    "actions": [
        {"type": "spawn", "object": "banana", "x": 50, "y": 60},
        {"type": "spawn", "object": "banana", "x": 50, "y": 60},
        {"type": "spawn", "object": "banana", "x": 50, "y": 60}
    ]
})
result = parse_ollama_response(buggy_raw, "banana banana banana")
check("Bug fix: reply is single sentence", result["reply"] == "Yum! A banana!", f"got '{result['reply']}'")
check("Bug fix: only 1 action", len(result["actions"]) == 1, f"got {len(result['actions'])} actions")
check("Bug fix: action is banana", result["actions"][0]["object"] == "banana", f"got {result['actions']}")

# Simulate the array bug variant
buggy_raw_array = json.dumps([
    {"reply": "Yum! A banana!", "keywords": ["banana"], "actions": [{"type": "spawn", "object": "banana", "x": 50, "y": 60}]},
    {"reply": "Yum! A banana!", "keywords": ["banana"], "actions": [{"type": "spawn", "object": "banana", "x": 50, "y": 60}]},
    {"reply": "Yum! A banana!", "keywords": ["banana"], "actions": [{"type": "spawn", "object": "banana", "x": 50, "y": 60}]}
])
result = parse_ollama_response(buggy_raw_array, "banana banana banana")
check("Array bug: single reply", result["reply"] == "Yum! A banana!", f"got '{result['reply']}'")
check("Array bug: single action", len(result["actions"]) == 1, f"got {len(result['actions'])} actions")

# ===========================================================================
# 13. parse_ollama_response — Japanese input
# ===========================================================================
section("13. parse_ollama_response — Japanese")

raw = '{"reply":"バナナ！おいしいね！","keywords":["バナナ"],"actions":[{"type":"spawn","object":"banana","x":50,"y":60}]}'
result = parse_ollama_response(raw, "バナナ")
check("Japanese: reply preserved", result["reply"] == "バナナ！おいしいね！", f"got '{result['reply']}'")
check("Japanese: keyword preserved", result["keywords"] == ["バナナ"], f"got {result['keywords']}")

# Japanese with repetition
raw = '{"reply":"バナナ！バナナ！バナナ！","keywords":["バナナ","バナナ","バナナ"],"actions":[]}'
result = parse_ollama_response(raw, "バナナ バナナ バナナ")
check("Japanese: dedup works", result["reply"] == "バナナ！", f"got '{result['reply']}'")

# ===========================================================================
# 14. parse_ollama_response — code-fenced JSON
# ===========================================================================
section("14. parse_ollama_response — code-fenced JSON")

raw = '```json\n{"reply":"Let\'s go to space!","keywords":["space"],"actions":[{"type":"background","theme":"space"}]}\n```'
result = parse_ollama_response(raw, "in space")
check("Code fence: reply", result["reply"] == "Let's go to space!", f"got '{result['reply']}'")
check("Code fence: action", len(result["actions"]) == 1 and result["actions"][0]["theme"] == "space", f"got {result['actions']}")

# ===========================================================================
# 15. parse_ollama_response — x/y clamping
# ===========================================================================
section("15. parse_ollama_response — x/y clamping")

raw = '{"reply":"Here!","keywords":[],"actions":[{"type":"spawn","object":"ball","x":-50,"y":200}]}'
result = parse_ollama_response(raw, "ball")
check("Clamp x to min", result["actions"][0]["x"] == 10, f"got x={result['actions'][0]['x']}")
check("Clamp y to max", result["actions"][0]["y"] == 90, f"got y={result['actions'][0]['y']}")

# ===========================================================================
# Summary
# ===========================================================================
print(f"\n{'='*60}")
print(f"  RESULTS: {PASS} passed, {FAIL} failed, {PASS+FAIL} total")
print(f"{'='*60}")

if ERRORS:
    print("\n  Failures:")
    for e in ERRORS:
        print(f"    ❌ {e}")

sys.exit(1 if FAIL > 0 else 0)
