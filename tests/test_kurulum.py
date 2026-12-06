"""Kurulum duman testi: bağımlılıklar ve paket içe aktarılabiliyor mu?"""


def test_bagimliliklar():
    import openai  # noqa: F401
    import pydantic  # noqa: F401
    from dotenv import load_dotenv  # noqa: F401
    from ortools.sat.python import cp_model

    # CP-SAT gerçekten çalışıyor mu: x + y == 3, x <= 1 → çözüm olmalı
    model = cp_model.CpModel()
    x = model.new_int_var(0, 3, "x")
    y = model.new_int_var(0, 3, "y")
    model.add(x + y == 3)
    model.add(x <= 1)
    durum = cp_model.CpSolver().solve(model)
    assert durum in (cp_model.OPTIMAL, cp_model.FEASIBLE)


def test_paket():
    import planlayici  # noqa: F401
