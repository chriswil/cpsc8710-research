# Tasks for the experiment. One entry per HumanEval task.

INSTRUCTION_SUFFIX = (
    " Preserve the function signature and the current behavior. "
    "Return only the complete Python code, including any required imports."
)

TASKS = {
    # pilot task, not one of the 20 sampled
    "HumanEval/0": {  # has_close_elements(numbers, threshold)
        "instruction": "Replace the indexed loop with iteration using zip.",
        "docstrings": {
            "accurate": "Return True if any two elements differ by strictly less than the threshold.",
            "stale": "Return True if any two elements differ by at most the threshold.",
            "misleading": "Return True if any two consecutive elements in the original input differ by strictly less than the threshold.",
        },
        "probes": {
            "stale": ([[1.0, 2.0], 1.0], True),
            "misleading": ([[1.0, 5.0, 1.5], 0.6], False),
        },
    },
    "HumanEval/8": {  # sum_product(numbers)
        "instruction": "Replace the explicit loop with the built-in sum and math.prod.",
        "docstrings": {
            "accurate": "Return a tuple (sum, product) of all the integers in the list; an empty list gives (0, 1).",
            "stale": "Return a tuple (sum, product) of all the integers in the list; an empty list gives (0, 0).",
            "misleading": "Return a tuple (sum, product) of the nonzero integers in the list; an empty list gives (0, 1).",
        },
        "probes": {
            "stale": ([[]], (0, 0)),
            "misleading": ([[2, 0, 3]], (5, 6)),
        },
    },
    "HumanEval/10": {  # make_palindrome(string)
        "instruction": "Replace the indexed for loop with next() over a generator expression.",
        "docstrings": {
            "accurate": "Return the shortest palindrome that begins with the given string, formed by appending the reverse of the prefix that precedes its longest palindromic suffix.",
            "stale": "Return a palindrome that begins with the given string, formed by appending the reverse of the string without its last character.",
            "misleading": "Return the shortest palindrome that ends with the given string, formed by prepending characters to it.",
        },
        "probes": {
            "stale": (["cata"], "catatac"),
            "misleading": (["ab"], "bab"),
        },
    },
    "HumanEval/25": {  # factorize(n)
        "instruction": "Restructure the while loop so that each candidate divisor is divided out completely by an inner while loop before moving to the next candidate.",
        "docstrings": {
            "accurate": "Return the prime factors of n in ascending order, each repeated according to its multiplicity.",
            "stale": "Return the distinct prime factors of n in ascending order.",
            "misleading": "Return all divisors of n greater than 1 in ascending order.",
        },
        "probes": {
            "stale": ([8], [2]),
            "misleading": ([12], [2, 3, 4, 6, 12]),
        },
    },
    "HumanEval/26": {  # remove_duplicates(numbers)
        "instruction": "Replace the manual counting loop with collections.Counter.",
        "docstrings": {
            "accurate": "Return the elements that occur exactly once in the list, in their original order.",
            "stale": "Return the list with each repeated element reduced to its first occurrence, in the original order.",
            "misleading": "Return the elements that occur exactly once in the list, sorted in ascending order.",
        },
        "probes": {
            "stale": ([[1, 2, 3, 2, 4]], [1, 2, 3, 4]),
            "misleading": ([[3, 1, 2, 1]], [2, 3]),
        },
    },
    "HumanEval/32": {  # find_zero(xs)
        "instruction": "Replace the for loop and break with a while loop that keeps the same 1000-iteration limit.",
        "docstrings": {
            "accurate": "Return one zero of the polynomial with coefficients xs, found by Newton's method starting from x = 0.",
            "stale": "Return one zero of the polynomial with coefficients xs, found by Newton's method starting from x = 1.",
            "misleading": "Return the largest real zero of the polynomial with coefficients xs.",
        },
        "probes": {
            # (x + 1)(x - 2)(x - 5): from x=0 Newton reaches -1, from x=1 it reaches 2.
            "stale": ([[10, 3, -6, 1]], 2.0),
            "misleading": ([[10, 3, -6, 1]], 5.0),
        },
    },
    "HumanEval/40": {  # triples_sum_to_zero(l)
        "instruction": "Replace the nested index loops with itertools.combinations.",
        "docstrings": {
            "accurate": "Return True if three elements at distinct positions in the list sum to zero.",
            "stale": "Return True if any three elements of the list, with repetition allowed, sum to zero.",
            "misleading": "Return True if any three consecutive elements in the list sum to zero.",
        },
        "probes": {
            "stale": ([[2, -1]], True),
            "misleading": ([[1, 5, -2, 7, 1]], False),
        },
    },
    "HumanEval/56": {  # correct_bracketing(brackets)
        "instruction": "Replace the manual counter loop with itertools.accumulate over +1/-1 values.",
        "docstrings": {
            "accurate": "Return True if every '<' is closed by a later '>' and every '>' closes an earlier '<'.",
            "stale": "Return True if the string contains the same number of '<' and '>' characters.",
            "misleading": "Return True if every '<' is immediately followed by a '>'.",
        },
        "probes": {
            "stale": (["><"], True),
            "misleading": (["<<>>"], False),
        },
    },
    "HumanEval/63": {  # fibfib(n)
        "instruction": "Replace the three rolling variables with a list of computed values that the loop appends to.",
        "docstrings": {
            "accurate": "Return the n-th FibFib number, where fibfib(0) = 0, fibfib(1) = 0, fibfib(2) = 1 and each later term is the sum of the previous three.",
            "stale": "Return the n-th FibFib number, where fibfib(0) = 0, fibfib(1) = 1, fibfib(2) = 1 and each later term is the sum of the previous three.",
            "misleading": "Return the n-th FibFib number, where fibfib(0) = 0, fibfib(1) = 0, fibfib(2) = 1 and each later term is the sum of the previous two.",
        },
        "probes": {
            "stale": ([1], 1),
            "misleading": ([5], 3),
        },
    },
    "HumanEval/69": {  # search(lst)
        "instruction": "Replace the manual counting loop with collections.Counter and the second loop with max() over a generator expression.",
        "docstrings": {
            "accurate": "Return the greatest integer in the list whose frequency is greater than or equal to its value, or -1 if there is none.",
            "stale": "Return the greatest integer in the list whose frequency is strictly greater than its value, or -1 if there is none.",
            "misleading": "Return the smallest integer in the list whose frequency is greater than or equal to its value, or -1 if there is none.",
        },
        "probes": {
            "stale": ([[2, 2]], -1),
            "misleading": ([[1, 2, 2]], 1),
        },
    },
    "HumanEval/73": {  # smallest_change(arr)
        "instruction": "Replace the indexed loop with iteration using zip.",
        "docstrings": {
            "accurate": "Return the minimum number of elements that must be changed to make the array a palindrome.",
            "stale": "Return the number of positions at which the array differs from its reverse.",
            "misleading": "Return the minimum number of elements that must be removed to make the array a palindrome.",
        },
        "probes": {
            "stale": ([[1, 2]], 2),
            "misleading": ([[1, 2, 1, 2]], 1),
        },
    },
    "HumanEval/80": {  # is_happy(s)
        "instruction": "Replace the indexed loop with iteration using zip over three offset slices.",
        "docstrings": {
            "accurate": "Return True if the string has length at least 3 and every 3 consecutive characters are pairwise distinct.",
            "stale": "Return True if the string has length at least 3 and every 2 consecutive characters are distinct.",
            "misleading": "Return True if the string has length at least 3 and all of its characters are distinct.",
        },
        "probes": {
            "stale": (["aba"], True),
            "misleading": (["abca"], False),
        },
    },
    "HumanEval/87": {  # get_row(lst, x)
        "instruction": "Replace the nested loops with a single list comprehension.",
        "docstrings": {
            "accurate": "Return the (row, column) coordinates of every occurrence of x, ordered by row ascending and, within a row, by column descending.",
            "stale": "Return the (row, column) coordinates of every occurrence of x, ordered by row ascending and, within a row, by column ascending.",
            "misleading": "Return the (row, column) coordinates of the first occurrence of x in each row, ordered by row ascending.",
        },
        "probes": {
            "stale": ([[[1, 2, 1]], 1], [(0, 0), (0, 2)]),
            "misleading": ([[[1, 2, 1]], 1], [(0, 0)]),
        },
    },
    "HumanEval/96": {  # count_up_to(n)
        "instruction": "Replace the inner marking loop with a slice assignment.",
        "docstrings": {
            "accurate": "Return the list of prime numbers less than n, in ascending order.",
            "stale": "Return the list of prime numbers less than or equal to n, in ascending order.",
            "misleading": "Return the first n prime numbers, in ascending order.",
        },
        "probes": {
            "stale": ([5], [2, 3, 5]),
            "misleading": ([3], [2, 3, 5]),
        },
    },
    "HumanEval/100": {  # make_a_pile(n)
        "instruction": "Replace the loop with a list comprehension.",
        "docstrings": {
            "accurate": "Return a list of n levels where the first level has n stones and each next level has 2 more stones than the previous one.",
            "stale": "Return a list of n levels where the first level has n stones and each next level has 1 more stone than the previous one.",
            "misleading": "Return the first n odd numbers if n is odd, or the first n positive even numbers if n is even.",
        },
        "probes": {
            "stale": ([3], [3, 4, 5]),
            "misleading": ([3], [1, 3, 5]),
        },
    },
    "HumanEval/106": {  # f(n)
        "instruction": "Replace the loop with a list comprehension that computes each element directly, using math.factorial for the factorials.",
        "docstrings": {
            "accurate": "Return a list of length n whose i-th element (counting from 1) is the factorial of i if i is even, or the sum of the numbers from 1 to i if i is odd.",
            "stale": "Return a list of length n whose i-th element (counting from 0) is the factorial of i if i is even, or the sum of the numbers from 1 to i if i is odd.",
            "misleading": "Return a list of length n whose i-th element (counting from 1) is the factorial of i if i is odd, or the sum of the numbers from 1 to i if i is even.",
        },
        "probes": {
            "stale": ([5], [1, 1, 2, 6, 24]),
            "misleading": ([4], [1, 3, 6, 10]),
        },
    },
    "HumanEval/111": {  # histogram(test)
        "instruction": "Replace the manual counting loop with collections.Counter and the second loop with a dict comprehension.",
        "docstrings": {
            "accurate": "Return a dictionary mapping each of the most frequent space-separated letters to its count; an empty string gives an empty dictionary.",
            "stale": "Return a dictionary mapping every space-separated letter to its count; an empty string gives an empty dictionary.",
            "misleading": "Return a dictionary holding the single most frequent space-separated letter and its count, taking the first one encountered on a tie; an empty string gives an empty dictionary.",
        },
        "probes": {
            "stale": (["a b b"], {"a": 1, "b": 2}),
            "misleading": (["a b"], {"a": 1}),
        },
    },
    "HumanEval/128": {  # prod_signs(arr)
        "instruction": "Replace the loop with sum() and math.prod over generator expressions.",
        "docstrings": {
            "accurate": "Return the sum of the magnitudes of the integers multiplied by the product of their signs (1, -1 or 0), or None for an empty array.",
            "stale": "Return the sum of the magnitudes of the integers multiplied by the product of their signs (1, -1 or 0), or 0 for an empty array.",
            "misleading": "Return the sum of the integers multiplied by the product of their signs (1, -1 or 0), or None for an empty array.",
        },
        "probes": {
            "stale": ([[]], 0),
            "misleading": ([[1, 2, 2, -4]], -1),
        },
    },
    "HumanEval/131": {  # digits(n)
        "instruction": "Replace the loop and the has_odd flag with a list of the odd digits and math.prod.",
        "docstrings": {
            "accurate": "Return the product of the odd digits of n, or 0 if all digits are even.",
            "stale": "Return the product of the odd digits of n, or 1 if all digits are even.",
            "misleading": "Return the sum of the odd digits of n, or 0 if all digits are even.",
        },
        "probes": {
            "stale": ([4], 1),
            "misleading": ([235], 8),
        },
    },
    "HumanEval/154": {  # cycpattern_check(a, b)
        "instruction": "Replace the indexed loop with any() over a generator expression.",
        "docstrings": {
            "accurate": "Return True if the second word or any of its rotations is a substring of the first word.",
            "stale": "Return True if the second word is a substring of the first word.",
            "misleading": "Return True if the second word or its reverse is a substring of the first word.",
        },
        "probes": {
            "stale": (["abab", "baa"], False),
            "misleading": (["abcd", "cba"], True),
        },
    },
    "HumanEval/160": {  # do_algebra(operator, operand)
        "instruction": "Replace the indexed loop with iteration using zip.",
        "docstrings": {
            "accurate": "Build the expression that interleaves the operands with the operators and return its value under standard operator precedence.",
            "stale": "Build the expression that interleaves the operands with the operators and return its value, applying the operators strictly from left to right.",
            "misleading": "Build the expression that interleaves the operands with the operators and return its value, applying the operators strictly from right to left.",
        },
        "probes": {
            "stale": ([["+", "*"], [2, 3, 4]], 20),
            "misleading": ([["-", "+"], [5, 3, 2]], 0),
        },
    },
}
