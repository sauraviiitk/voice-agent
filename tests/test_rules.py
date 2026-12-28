import pytest

from voice_agent.rules import find_danger, wants_no_calls


@pytest.mark.parametrize("text", [
    "There is a burning smell", "smoke is coming out", "I got an electric shock", "gas leak",
    "Washing machine se jalne ki smell aa rahi hai", "dhuan nikal raha hai", "current lag raha hai",
    "मशीन से जलने की बदबू आ रही है", "धुआँ निकल रहा है", "करंट लग रहा है",
])
def test_danger(text):
    assert find_danger(text)


@pytest.mark.parametrize("text", [
    "The fridge is not cooling", "एसी ठंडा नहीं कर रहा", "paani nahi nikal raha", "Water is leaking",
    "Come at 9", "current time is fine", "AC on nahi ho raha",
])
def test_no_danger(text):
    assert not find_danger(text)


@pytest.mark.parametrize("text", [
    "Do not call me again", "Don’t call me.", "stop calling me", "mujhe call mat karna", "मुझे कॉल मत करना",
])
def test_opt_out(text):
    assert wants_no_calls(text)


@pytest.mark.parametrize("text", ["Do not call me before 10 am", "Please call me later", "मुझे कॉल करना"])
def test_not_opt_out(text):
    assert not wants_no_calls(text)
