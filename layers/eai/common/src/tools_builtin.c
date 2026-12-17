// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#include "eai/tools_builtin.h"
#include "eai/log.h"
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define LOG_MOD "tools"

/* Leaves room in a 4 KB result for the rest of the JSON object. */
#define JSON_ARG_MAX 3840

/* Write src as the inside of a JSON string. Returns false if it does not fit. */
static bool json_escape(const char *src, char *dst, size_t dst_size)
{
    size_t used = 0;
    for (; *src; src++) {
        unsigned char c = (unsigned char)*src;
        char piece[8];
        if (c == '"' || c == '\\') snprintf(piece, sizeof(piece), "\\%c", c);
        else if (c < 0x20)         snprintf(piece, sizeof(piece), "\\u%04x", c);
        else                       snprintf(piece, sizeof(piece), "%c", c);

        size_t len = strlen(piece);
        if (used + len >= dst_size) return false;
        memcpy(dst + used, piece, len);
        used += len;
    }
    dst[used] = '\0';
    return true;
}

static eai_status_t argument_too_long(eai_tool_result_t *result)
{
    snprintf(result->data, sizeof(result->data), "error: argument too long");
    result->len = strlen(result->data);
    return EAI_ERR_INVALID;
}

/* ========== mqtt.publish ========== */

static eai_status_t tool_mqtt_publish_exec(const eai_kv_t *args, int arg_count,
                                            eai_tool_result_t *result)
{
    const char *topic = NULL;
    const char *payload = NULL;
    const char *qos_str = NULL;

    for (int i = 0; i < arg_count; i++) {
        if (strcmp(args[i].key, "topic") == 0)   topic = args[i].value;
        if (strcmp(args[i].key, "payload") == 0)  payload = args[i].value;
        if (strcmp(args[i].key, "qos") == 0)      qos_str = args[i].value;
    }

    if (!topic || !payload) {
        snprintf(result->data, sizeof(result->data), "error: topic and payload required");
        result->len = strlen(result->data);
        return EAI_ERR_INVALID;
    }

    char topic_json[JSON_ARG_MAX];
    if (!json_escape(topic, topic_json, sizeof(topic_json)))
        return argument_too_long(result);

    int qos = qos_str ? atoi(qos_str) : 0;

    EAI_LOG_INFO(LOG_MOD, "mqtt.publish topic='%s' qos=%d payload='%s'", topic, qos, payload);

    /* stub: real implementation would use MQTT client */
    snprintf(result->data, sizeof(result->data),
             "{\"status\":\"published\",\"topic\":\"%s\",\"qos\":%d}", topic_json, qos);
    result->len = strlen(result->data);
    return EAI_OK;
}

eai_status_t eai_tool_mqtt_publish_register(eai_tool_registry_t *reg)
{
    eai_tool_t tool = {0};
    strncpy(tool.name, "mqtt.publish", EAI_TOOL_NAME_MAX - 1);
    tool.description = "Publish a message to an MQTT topic";
    tool.params[0] = (eai_tool_param_t){"topic",   EAI_PARAM_STRING, true};
    tool.params[1] = (eai_tool_param_t){"payload", EAI_PARAM_STRING, true};
    tool.params[2] = (eai_tool_param_t){"qos",     EAI_PARAM_INT,    false};
    tool.param_count = 3;
    tool.permissions[0] = "mqtt:write";
    tool.permission_count = 1;
    tool.exec = tool_mqtt_publish_exec;
    return eai_tool_register(reg, &tool);
}

/* ========== device.read_sensor ========== */

static eai_status_t tool_device_read_sensor_exec(const eai_kv_t *args, int arg_count,
                                                   eai_tool_result_t *result)
{
    const char *sensor_id = NULL;
    const char *sensor_type = NULL;

    for (int i = 0; i < arg_count; i++) {
        if (strcmp(args[i].key, "sensor_id") == 0)   sensor_id = args[i].value;
        if (strcmp(args[i].key, "type") == 0)         sensor_type = args[i].value;
    }

    if (!sensor_id) {
        snprintf(result->data, sizeof(result->data), "error: sensor_id required");
        result->len = strlen(result->data);
        return EAI_ERR_INVALID;
    }

    char sensor_json[JSON_ARG_MAX];
    if (!json_escape(sensor_id, sensor_json, sizeof(sensor_json)))
        return argument_too_long(result);

    EAI_LOG_INFO(LOG_MOD, "device.read_sensor id='%s' type='%s'",
                 sensor_id, sensor_type ? sensor_type : "auto");

    /* stub: simulate sensor readings */
    double temp_value = 23.5 + (rand() % 100) / 10.0;
    snprintf(result->data, sizeof(result->data),
             "{\"sensor_id\":\"%s\",\"value\":%.2f,\"unit\":\"C\",\"timestamp\":%lu}",
             sensor_json, temp_value, (unsigned long)time(NULL));
    result->len = strlen(result->data);
    return EAI_OK;
}

eai_status_t eai_tool_device_read_sensor_register(eai_tool_registry_t *reg)
{
    eai_tool_t tool = {0};
    strncpy(tool.name, "device.read_sensor", EAI_TOOL_NAME_MAX - 1);
    tool.description = "Read a value from a hardware sensor";
    tool.params[0] = (eai_tool_param_t){"sensor_id", EAI_PARAM_STRING, true};
    tool.params[1] = (eai_tool_param_t){"type",      EAI_PARAM_STRING, false};
    tool.param_count = 2;
    tool.permissions[0] = "sensor:read";
    tool.permission_count = 1;
    tool.exec = tool_device_read_sensor_exec;
    return eai_tool_register(reg, &tool);
}

/* ========== http.get ========== */

static eai_status_t tool_http_get_exec(const eai_kv_t *args, int arg_count,
                                        eai_tool_result_t *result)
{
    const char *url = NULL;
    const char *timeout_str = NULL;

    for (int i = 0; i < arg_count; i++) {
        if (strcmp(args[i].key, "url") == 0)     url = args[i].value;
        if (strcmp(args[i].key, "timeout") == 0) timeout_str = args[i].value;
    }

    if (!url) {
        snprintf(result->data, sizeof(result->data), "error: url required");
        result->len = strlen(result->data);
        return EAI_ERR_INVALID;
    }

    char url_json[JSON_ARG_MAX];
    if (!json_escape(url, url_json, sizeof(url_json)))
        return argument_too_long(result);

    int timeout = timeout_str ? atoi(timeout_str) : 5000;

    EAI_LOG_INFO(LOG_MOD, "http.get url='%s' timeout=%dms", url, timeout);

    /* stub: real implementation would use HTTP client (curl, etc.) */
    snprintf(result->data, sizeof(result->data),
             "{\"status\":200,\"url\":\"%s\",\"body\":\"[stub response]\"}", url_json);
    result->len = strlen(result->data);
    return EAI_OK;
}

eai_status_t eai_tool_http_get_register(eai_tool_registry_t *reg)
{
    eai_tool_t tool = {0};
    strncpy(tool.name, "http.get", EAI_TOOL_NAME_MAX - 1);
    tool.description = "Perform an HTTP GET request";
    tool.params[0] = (eai_tool_param_t){"url",     EAI_PARAM_STRING, true};
    tool.params[1] = (eai_tool_param_t){"timeout", EAI_PARAM_INT,    false};
    tool.param_count = 2;
    tool.permissions[0] = "network:http";
    tool.permission_count = 1;
    tool.exec = tool_http_get_exec;
    return eai_tool_register(reg, &tool);
}

/* ========== Register all built-in tools ========== */

eai_status_t eai_tools_register_builtins(eai_tool_registry_t *reg)
{
    if (!reg) return EAI_ERR_INVALID;

    eai_status_t s;
    s = eai_tool_mqtt_publish_register(reg);
    if (s != EAI_OK) return s;

    s = eai_tool_device_read_sensor_register(reg);
    if (s != EAI_OK) return s;

    s = eai_tool_http_get_register(reg);
    if (s != EAI_OK) return s;

    EAI_LOG_INFO(LOG_MOD, "registered %d built-in tools", reg->count);
    return EAI_OK;
}
