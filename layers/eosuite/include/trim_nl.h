// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#ifndef TRIM_NL_H
#define TRIM_NL_H

#include <string.h>

/* Remove the newline that fgets() leaves at the end of a line. */
static inline void trim_nl(char *s) {
    size_t len = strlen(s);
    if (len > 0 && s[len - 1] == '\n') s[len - 1] = '\0';
}

#endif /* TRIM_NL_H */
