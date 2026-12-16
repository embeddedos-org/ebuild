// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#ifndef OUTPUT_NAME_H
#define OUTPUT_NAME_H

#include <stdio.h>
#include <string.h>

/*
 * Write path with its extension replaced by suffix: "a/b.pdf" and
 * "_signed.pdf" give "a/b_signed.pdf". A dot in a folder name is not an
 * extension. A path too long for out is cut, never the suffix.
 */
static inline void output_name(char *out, size_t size,
                               const char *path, const char *suffix) {
    const char *dot = strrchr(path, '.');
    size_t stem = strlen(path), room = size - strlen(suffix) - 1;
    if (dot && !strpbrk(dot, "/\\")) stem = (size_t)(dot - path);
    if (stem > room) stem = room;
    snprintf(out, size, "%.*s%s", (int)stem, path, suffix);
}

#endif /* OUTPUT_NAME_H */
