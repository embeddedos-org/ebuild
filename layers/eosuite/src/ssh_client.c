// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#include "eosuite.h"
#include "platform.h"
#include "ssh_destination.h"

static void quick_connect(void) {
    char input[MAX_INPUT_LEN];
    char user[128] = {0};
    char host[256] = {0};
    int port = 22;
    char dest[MAX_PATH_LEN];
    char cmd[MAX_PATH_LEN + 32];

    printf("\n  Enter connection (user@host[:port]): ");
    fflush(stdout);
    if (!fgets(input, sizeof(input), stdin)) return;
    input[strcspn(input, "\r\n")] = '\0';
    if (strlen(input) == 0) return;

    char *at = strchr(input, '@');
    if (at) {
        *at = '\0';
        strncpy(user, input, sizeof(user) - 1);
        char *host_part = at + 1;

        char *colon = strchr(host_part, ':');
        if (colon) {
            *colon = '\0';
            port = atoi(colon + 1);
            if (port <= 0 || port > 65535) port = 22;
        }
        strncpy(host, host_part, sizeof(host) - 1);
    } else {
        char *colon = strchr(input, ':');
        if (colon) {
            *colon = '\0';
            port = atoi(colon + 1);
            if (port <= 0 || port > 65535) port = 22;
        }
        strncpy(host, input, sizeof(host) - 1);
    }

    if (!ssh_destination(dest, sizeof(dest), user, host)) {
        term_set_color(COLOR_RED, COLOR_BLACK);
        printf("  Invalid host or user name.\n");
        term_reset_color();
        SLEEP_MS(1500);
        return;
    }

    term_set_color(COLOR_GREEN, COLOR_BLACK);
    printf("  Connecting to %s:%d...\n", dest, port);
    term_reset_color();

    snprintf(cmd, sizeof(cmd), "ssh -p %d %s", port, dest);

    system(cmd);

    printf("\n  SSH session ended. Press any key...\n");
    key_flush();
    while (!key_available()) SLEEP_MS(50);
    key_read();
}

static void custom_connect(void) {
    char host[256] = {0};
    char user[128] = {0};
    char port_str[16] = {0};
    char identity[MAX_PATH_LEN] = {0};
    char dest[MAX_PATH_LEN];
    char cmd[MAX_PATH_LEN * 2];
    char input[MAX_INPUT_LEN];

    printf("\n  Host: ");
    fflush(stdout);
    if (!fgets(host, sizeof(host), stdin)) return;
    host[strcspn(host, "\r\n")] = '\0';
    if (strlen(host) == 0) return;

    printf("  Username (blank for default): ");
    fflush(stdout);
    if (fgets(user, sizeof(user), stdin))
        user[strcspn(user, "\r\n")] = '\0';

    if (!ssh_destination(dest, sizeof(dest), user, host)) {
        term_set_color(COLOR_RED, COLOR_BLACK);
        printf("  Invalid host or user name.\n");
        term_reset_color();
        SLEEP_MS(1500);
        return;
    }

    printf("  Port (default 22): ");
    fflush(stdout);
    if (fgets(port_str, sizeof(port_str), stdin))
        port_str[strcspn(port_str, "\r\n")] = '\0';
    int port = atoi(port_str);
    if (port <= 0 || port > 65535) port = 22;

    printf("  Identity file (blank for default): ");
    fflush(stdout);
    if (fgets(identity, sizeof(identity), stdin))
        identity[strcspn(identity, "\r\n")] = '\0';

    int offset = snprintf(cmd, sizeof(cmd), "ssh -p %d", port);

    if (strlen(identity) > 0)
        offset += snprintf(cmd + offset, sizeof(cmd) - offset, " -i \"%s\"", identity);

    snprintf(cmd + offset, sizeof(cmd) - offset, " %s", dest);

    term_set_color(COLOR_GREEN, COLOR_BLACK);
    printf("  Connecting...\n");
    printf("  Command: %s\n", cmd);
    term_reset_color();

    printf("  Proceed? [Y/n]: ");
    fflush(stdout);
    if (fgets(input, sizeof(input), stdin)) {
        input[strcspn(input, "\r\n")] = '\0';
        if (input[0] == 'n' || input[0] == 'N') return;
    }

    system(cmd);

    printf("\n  SSH session ended. Press any key...\n");
    key_flush();
    while (!key_available()) SLEEP_MS(50);
    key_read();
}

void run_ssh_client(void) {
    char input[MAX_INPUT_LEN];

    for (;;) {
        CLEAR_SCREEN();
        term_set_color(COLOR_CYAN, COLOR_BLACK);
        printf("\n  +==============================+\n");
        printf("  |        SSH CLIENT            |\n");
        printf("  +==============================+\n");
        term_reset_color();
        printf("\n  1. Quick Connect (user@host[:port])\n");
        printf("  2. Custom Connection\n");
        printf("  0. Back\n\n");
        printf("  Select: ");
        fflush(stdout);

        if (!fgets(input, sizeof(input), stdin)) break;
        input[strcspn(input, "\r\n")] = '\0';

        if (strcmp(input, "1") == 0) quick_connect();
        else if (strcmp(input, "2") == 0) custom_connect();
        else if (strcmp(input, "0") == 0) break;
    }
}
