from report import summarise


def test_odd_number_of_runs():
    assert summarise([3, 1, 2]) == {"runs": 3, "mean": 2, "median": 2}


def test_even_number_of_runs():
    assert summarise([10, 40, 20, 30])["median"] == 25
