from tastyai.data.postfilter import high_carb_signal, time_minutes_signal


def test_time_signal_reads_hours() -> None:
    assert time_minutes_signal(["Bake at 350 for 1 hour"]) == 60


def test_high_carb_signal_uses_ingredients_or_ner() -> None:
    assert high_carb_signal(["1 cup pasta"], []) is True
    assert high_carb_signal(["1 lb chicken"], ["chicken"]) is False
    assert high_carb_signal(["1 lb chicken"], ["rice"]) is True
