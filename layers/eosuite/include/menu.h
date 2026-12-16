// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#ifndef MENU_H
#define MENU_H

#include <stdlib.h>

/*
 * The number typed at a menu prompt, or -1 when the line holds no number.
 * atoi() returns 0 for both "0" and "", and 0 is "Exit" / "Back" in every menu.
 */
static inline int menu_choice(const char *input) {
    char *end;
    long choice = strtol(input, &end, 10);
    return (end == input || choice < 0 || choice > 999) ? -1 : (int)choice;
}

#endif /* MENU_H */
