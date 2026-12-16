// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#ifndef SSH_DESTINATION_H
#define SSH_DESTINATION_H

#include <stdio.h>
#include <string.h>

/*
 * Write "user@host", or "host" when user is empty, for an ssh command line
 * that goes through the shell. Returns 0 when either part could run something
 * else: a shell metacharacter, or a leading '-' that ssh takes for an option.
 */
static inline int ssh_destination(char *out, size_t size,
                                  const char *user, const char *host) {
    const char *unsafe = " \t\"'`$&|;<>()*?!{}#^";
    if (host[0] == '\0' || host[0] == '-' || user[0] == '-') return 0;
    if (strpbrk(host, unsafe) || strpbrk(user, unsafe)) return 0;
    snprintf(out, size, "%s%s%s", user, user[0] ? "@" : "", host);
    return 1;
}

#endif /* SSH_DESTINATION_H */
