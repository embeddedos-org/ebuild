// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#ifndef FILE_UTIL_H
#define FILE_UTIL_H

#include <stdio.h>

/*
 * Close a file that was written to. Returns 1 when everything reached it.
 * Output is buffered, so a full disk is often only reported by fclose().
 */
static inline int close_written(FILE *f) {
    int failed = ferror(f);
    return fclose(f) == 0 && !failed;
}

#endif /* FILE_UTIL_H */
