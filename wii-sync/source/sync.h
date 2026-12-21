#ifndef WRP_SYNC_H
#define WRP_SYNC_H

/*
 * Talks to sync/sync_server.py as device "wii". Same protocol as the
 * Python client (sync/client.py), which is the reference implementation:
 *
 *   POST /api/v1/devices/wii/plan    {"titles": {...}, "games": [...]}
 *   upload / conflict -> PUT /api/v1/blobs/<sha1> for "missing",
 *                        then POST /api/v1/devices/wii/commit
 *   download          -> GET /api/v1/titles/<hi>/<lo>/versions/<n>,
 *                        GET /api/v1/blobs/<sha1>, write, POST .../ack
 *
 * HTTP and JSON: reuse wii-store's http.c and ws_json.c (same author).
 */

typedef struct {
    int uploaded, downloaded, conflicts, errors;
} wrp_sync_result_t;

/* Lists installed games (usb:/wbfs/..., usb:/games/...) for the "games" field. */
char *sync_games_json(void);

int sync_run(const char *server, wrp_sync_result_t *res, void (*status)(const char *msg));

#endif
