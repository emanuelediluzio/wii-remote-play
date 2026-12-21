#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sync.h"
#include "nand.h"

char *sync_games_json(void)
{
    /* TODO: scan the usb:/wbfs and usb:/games folders ("<Title> [ID6]")
     * and return [{"id":"RMCP01","title":"...","platform":"wii"}, ...] */
    return strdup("[]");
}

int sync_run(const char *server, wrp_sync_result_t *res, void (*status)(const char *msg))
{
    memset(res, 0, sizeof(*res));
    (void)server;

    status("Reading saves...");
    wrp_title_t *titles = NULL;
    int n = nand_scan(&titles);
    if (n < 0) return -1;

    /* TODO:
     * 1. build {"titles": {tid: {path: {sha1,size}}}, "games": sync_games_json()}
     * 2. POST plan, then for each action:
     *    - upload/conflict: PUT the missing blobs (nand_read), POST commit
     *    - download: GET version + blobs, nand_backup_title, nand_write_title,
     *      POST ack
     * 3. update res and call status() with progress ("Saving Mario Kart...") */
    status("Syncing with your computer...");

    free(titles);
    return -1;
}
