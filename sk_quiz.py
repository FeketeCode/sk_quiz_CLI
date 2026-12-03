import json
from argparse import ArgumentParser
from typing import Any, TypedDict, cast
from typing_extensions import ReadOnly
from enum import Enum, auto
from random import shuffle


class CaseForms(TypedDict):
    nominative: ReadOnly[str]
    genitive: ReadOnly[str]
    dative: ReadOnly[str]
    accusative: ReadOnly[str]
    locative: ReadOnly[str]
    instrumental: ReadOnly[str]


class Pattern(TypedDict):
    noun: str
    singular: ReadOnly[CaseForms]
    plural: ReadOnly[CaseForms]


class UserCaseForms(TypedDict, total=False):
    nominative: str
    genitive: str
    dative: str
    accusative: str
    locative: str
    instrumental: str


class UserPattern(TypedDict, total=False):
    noun: str
    singular: UserCaseForms
    plural: UserCaseForms


class PatternDiff(TypedDict):
    noun: str
    number: str
    case: str
    submitted: str | None
    correct: str


NUMBER_KEYS = ('singular', 'plural')
CASE_NAMES = (
    'nominative',
    'genitive',
    'dative',
    'accusative',
    'locative',
    'instrumental',
)


class Action(Enum):
    BACK = auto()
    STOP = auto()
    FORWARD = auto()


def validate_pattern(pattern: Any) -> Pattern:
    """Validates the shape of the given pattern.

    The patterns must be dictionaries with exactly the keys in
    NUMBER_KEYS. Each value must be a dictionary with exactly the keys
    in CASE_NAMES. All case forms must be strings.

    Args:
        pattern: The object to validate.

    Returns:
        The validated pattern as type Pattern.

    Raises:
        ValueError: The pattern has an invalid type, unexpected keys,
            non-dictionary number values, incorrect case names, or
            non-string case forms.
    """

    if not isinstance(pattern, dict):
        raise ValueError(
            f"Expected each pattern to be {dict}, but received "
            f"{type(pattern)} in pattern {pattern}"
        )
    if tuple(pattern.keys()) != NUMBER_KEYS:
        raise ValueError(
            f"Expected each pattern to have the keys {sorted(NUMBER_KEYS)}, "
            f"but received {sorted(pattern.keys())} in pattern {pattern}"
        )

    for number in NUMBER_KEYS:
        cases = pattern[number]

        if not isinstance(cases, dict):
            raise ValueError(
                f"Expected {sorted(NUMBER_KEYS)} keys in each pattern to map "
                f"to {dict}, but {number} is mapped to {type(cases)} in "
                f"pattern {pattern}"
            )
        if tuple(cases.keys()) != CASE_NAMES:
            raise ValueError(
                f"Expected keys for {number} number are {sorted(CASE_NAMES)}, "
                f"but received {sorted(cases.keys())} in pattern {pattern}"
            )

        if not all(isinstance(value, str) for value in cases.values()):
            raise ValueError(
                f"Expected each declension pattern value to be of {str}, but "
                f"received {cases.values()}."
            )

    return cast(Pattern, pattern)


def load_patterns(
    file_name: str = 'slovak_declension_patterns.jsonl', ordered: bool = False
) -> list[Pattern]:
    """Loads and validates all declension patterns found in the given
    JSON file.

    Each line must contain a JSON object representing one declension
    pattern. The function validates each object, adds its singular
    nominative form under the noun key, and returns the patterns in
    randomized order by default.

    Args:
        file_name: Name of the JSON file containing the declension
            patterns.
        ordered: Preserve the file order of patterns instead of
            shuffling.

    Returns:
        A list of validated declension patterns.
    """

    patterns: list[Pattern] = []
    with open(file_name, mode='r') as f:
        for line in f:
            pattern = validate_pattern(json.loads(line))
            pattern['noun'] = pattern['singular']['nominative']
            patterns.append(pattern)

    if not ordered:
        shuffle(patterns)

    return patterns


def create_question_triples(pattern: Pattern) -> list[tuple[str, str, str]]:
    """Creates '(noun, number, case)' question triples from a pattern.

    Args:
        pattern: A compound dictionary containing the pattern used to
            create question triples.

    Returns:
        A list of (noun, number, case) tuples, one for each case under
        each number.
    """
    noun = pattern['noun']
    return [
        (noun, number, case)
        for number in NUMBER_KEYS
        for case in pattern[number]
    ]


def ask_questions(
    questions: list[tuple[str, str, str]],
) -> tuple[Action, UserPattern]:
    """Asks the user every question in the list, except for the
    nominative case, then saves their answers.

    Prints each question individually then prompts for a user input.
    The singular nominative case is used to display the current noun.
    The inputs 'q', 'pn', 'pc' mean quit, return to the previous noun,
    return to the previous case, respectively. Other inputs are saved
    as answers.

    Args:
        questions: A list of (noun, number, case) tuples storing the
            questions.

    Returns:
        A tuple containing the action to take and the collected answers
        (answers may be incomplete if the user quits or navigates back).
    """

    noun = questions[0][0]
    print(f"{noun.capitalize()}")

    user_answers: UserPattern = {key: {} for key in NUMBER_KEYS}
    user_answers['noun'] = noun
    user_answers['singular']['nominative'] = noun

    # Skip the nominative case
    curr_pos = 1
    while curr_pos < len(questions):
        _, number, case = questions[curr_pos]
        prompt = f"{number} {case}: "
        user_input = input(prompt).strip().lower()

        if user_input == 'q':
            return Action.STOP, user_answers
        elif user_input == 'pn':
            return Action.BACK, user_answers
        elif user_input == 'pc':
            curr_pos = max(curr_pos - 1, 1)
        else:
            user_answers[number][case] = user_input
            curr_pos += 1

    return Action.FORWARD, user_answers


def compare_patterns(
    user_pattern: UserPattern, correct_pattern: Pattern
) -> list[PatternDiff]:
    """Compares the user's declension pattern with the expected pattern.

    Args:
        user_pattern: The declension patterns written by the user.
        correct_pattern: The expected declension pattern.

    Returns:
        A list of differences. Each difference contains the noun,
        number, case, submitted form (it's 'None' if not given by
        user), and correct form.
    """

    noun = correct_pattern['noun']
    pattern_diffs: list[PatternDiff] = []
    for num in NUMBER_KEYS:
        user_p, correct_p = user_pattern[num], correct_pattern[num]
        for case in correct_p.keys():
            submitted_answer = user_p.get(case)
            correct_answer = correct_p[case]
            if submitted_answer != correct_answer:
                pattern_diffs.append(
                    {
                        'noun': noun,
                        'number': num,
                        'case': case,
                        'submitted': submitted_answer,
                        'correct': correct_answer,
                    }
                )

    return pattern_diffs


def compare_all_patterns(
    user_answers: list[UserPattern], correct_patterns: list[Pattern]
) -> list[PatternDiff]:
    """Compares user answers and expected patterns.

    Args:
        user_answers: A list storing the user's answers. Must be in the
            same order as correct_patterns. May be incomplete.
        correct_patterns: A list storing the expected patterns.

    Returns:
        A list of pattern differences.
    """

    pattern_diffs = []
    for user_ans, correct_pat in zip(user_answers, correct_patterns):
        diffs = compare_patterns(user_ans, correct_pat)
        pattern_diffs.extend(diffs)

    return pattern_diffs


def format_incorrect_answers_table(
    incorrect_answers: list[PatternDiff],
) -> str:
    """Formats incorrect answers as a table grouped by noun.

    Args:
        incorrect_answers: A list storing the incorrect answers of the
            user.

    Returns:
        Formatted string tables showing the incorrect answers in the
            first column, and the expected answers in the second column.
    """

    tables = []
    PADDING = 25
    previous_noun = None
    for incorrect_answer in incorrect_answers:
        noun, number, case, submitted, correct = incorrect_answer.values()
        submitted = "" if submitted is None else submitted
        table = []

        if previous_noun != noun:
            previous_noun = noun
            table.append(f"\nIncorrect cases for noun {noun.capitalize()}:\n")
            # Table header
            table.append(
                f"{'|':27} "
                f"| {'RECEIVED':^{PADDING}} "
                f"| {'EXPECTED':^{PADDING}} |\n"
            )
        # Table row
        num_case = f"{number} {case}"
        table.append(
            f"| {num_case:{PADDING}} "
            f"| {str(submitted):{PADDING}} "
            f"| {correct:{PADDING}} |\n"
        )

        tables.append("".join(table))

    return "".join(tables)


def display_incorrect_answers(
    incorrect_answers_table: str, save_path: str = None
) -> None:
    """Prints the incorrect-answers table and optionally save it to a
    file.

    Prints the incorrect-answers table and optionally save it if
    'save_location' was provided. If the file already exists, it's
    overwritten.

    Args:
        incorrect_answers_table: The string of the table to print and
            save.
        save_path: Path to the output file.
    """

    print(incorrect_answers_table)

    if save_path:
        with open(save_path, 'w') as f:
            f.write(incorrect_answers_table)


def print_instructions() -> None:
    """Prints quiz navigation instructions."""

    print("Enter 'q' at any time to quit.")
    print("Enter 'pc' to return to previous case.")
    print("Enter 'pn' to return to prevous noun.\n")


def main():
    parser = ArgumentParser()
    parser.add_argument(
        "-s",
        "--save",
        type=str,
        nargs='?',
        const='results.txt',
        default=None,
        help=(
            "save the feedback at the end of the session to the "
            "specified file (defaults to 'results.txt')"
        ),
    )
    parser.add_argument(
        "-o",
        "--ordered",
        action='store_true',
        help=(
            "make the questions appear in the order they're listed in "
            "the input file"
        ),
    )
    args = parser.parse_args()

    patterns = load_patterns(ordered=args.ordered)

    print_instructions()
    user_answer_patterns = []
    curr_pos = 0
    while curr_pos < len(patterns):
        question = create_question_triples(patterns[curr_pos])

        action, user_answer_pattern = ask_questions(question)
        user_answer_patterns.append(user_answer_pattern)

        if action is Action.FORWARD:
            curr_pos += 1
        elif action is Action.BACK:
            curr_pos = max(curr_pos - 1, 0)
        else:
            break

    pattern_diffs = compare_all_patterns(user_answer_patterns, patterns)
    inc_ans_table = format_incorrect_answers_table(pattern_diffs)
    display_incorrect_answers(inc_ans_table, args.save)


if __name__ == '__main__':
    main()
