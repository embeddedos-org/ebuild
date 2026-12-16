# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Two quick turns between steps do not run the terminal snake into itself.

The snake may not reverse, but the check compared a key with the direction
last *requested*. Moving right, Up then Left within one step passed both
checks, and the step went left into the snake's own neck: game over.
"""

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

# Keys are read every 10 ms and a step takes 150 ms, so 15 keys make one step.
STEP = 15


def head_after(tmp_path, *keys):
    """Head position after one step; the snake starts at 20,10 going right."""
    typed = ["'s'"] + list(keys) + ["'.'"] * (STEP - len(keys)) + ["0"]
    binary = build(tmp_path, PRELUDE + '#include "snake.c"\n' + """
int main(void) {
    static const int keys[] = { %s };
    next_keys = keys;
    run_snake();
    printf("HEAD %%d,%%d\\n", snake[0].x, snake[0].y);
    return 0;
}
""" % ", ".join(typed))
    return run(binary).stdout.split("HEAD ")[1].strip()


def test_up_then_left_in_one_step_goes_up(tmp_path):
    assert head_after(tmp_path, "KEY_UP", "KEY_LEFT") == "20,9"


def test_the_last_allowed_turn_wins(tmp_path):
    assert head_after(tmp_path, "KEY_UP", "KEY_DOWN") == "20,11"


def test_single_keys_are_unchanged(tmp_path):
    assert head_after(tmp_path, "KEY_DOWN") == "20,11"
    assert head_after(tmp_path, "KEY_LEFT") == "21,10"
