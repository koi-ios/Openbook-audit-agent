"""calculate (PLAN.md A.1 step 5, A.2): round(18.5) gives 19; a name is refused."""
import unittest

from agent import tools

REFUSED = {"refused": [tools.REFUSALS["calculate"]]}


class Calculate(unittest.TestCase):
    def test_round_half_up(self):
        self.assertEqual(tools.calculate("round(18.5)"), 19)

    def test_round_uses_the_number_as_typed(self):
        # Rounding the binary float, as Python's round does, would give 2.67 and 1.0.
        self.assertEqual(tools.calculate("round(2.675, 2)"), 2.68)
        self.assertEqual(tools.calculate("round(1.005, 2)"), 1.01)

    def test_round_to_the_digits_of_the_claim(self):
        # The hard case of A.6: a record's 0.7134 against a claim of 71.3.
        self.assertEqual(tools.calculate("round(0.7134 * 100, 1)"), 71.3)

    def test_arithmetic_abs_min_max(self):
        self.assertEqual(tools.calculate("(abs(-6) + min(4, 9) - max(1, 2)) * 3 / 4"), 6)

    def test_a_name_is_refused(self):
        for expression in ["x + 1", "round", "(1).real", "open('records/new.txt', 'w')", "__import__('os')"]:
            with self.subTest(expression=expression):
                self.assertEqual(tools.calculate(expression), REFUSED)

    def test_what_gives_no_number_is_refused(self):
        # DECISIONS.md row 55: refused with the text for a name, and the claim goes on.
        for expression in ["71.34 %", "1 / 0", "round(1, 2, 3)"]:
            with self.subTest(expression=expression):
                self.assertEqual(tools.calculate(expression), REFUSED)


if __name__ == "__main__":
    unittest.main()
