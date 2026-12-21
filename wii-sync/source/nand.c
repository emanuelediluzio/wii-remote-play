#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <gccore.h>
#include "nand.h"

/*
 * TODO (implementation):
 *  - nand_scan: ISFS_ReadDir on /title/00010000 etc. (call it once with a
 *    NULL buffer to get the count), then recurse into <lo>/data.
 *    Hash with libogc's SHA engine (ogc/sha.h: SHA_Init / SHA_Calculate —
 *    check your libogc version) or a small software SHA-1.
 *  - ISFS buffers must be 32-byte aligned: memalign(32, size).
 *  - nand_write_title: ISFS_CreateFile (owner = the title's uid/gid, keep
 *    the attributes of the original file: ISFS_GetAttr), ISFS_Open
 *    (ISFS_OPEN_WRITE), ISFS_Write, ISFS_Close, ISFS_Rename.
 *  - Also skip titles whose data folder only has banner.bin? (decide)
 */

int nand_init(void)
{
    if (ISFS_Initialize() < 0) return -1;
    /* TODO: enable NAND access to other titles (see nand.h). */
    return 0;
}

void nand_shutdown(void)
{
    ISFS_Deinitialize();
}

int nand_scan(wrp_title_t **out)
{
    *out = NULL;
    return -1; /* TODO */
}

int nand_read(const char *tid, const char *path, uint8_t **buf, uint32_t *size)
{
    (void)tid; (void)path;
    *buf = NULL;
    *size = 0;
    return -1; /* TODO */
}

int nand_backup_title(const char *tid)
{
    (void)tid;
    return -1; /* TODO: read every file with nand_read and fwrite to sd: */
}

int nand_write_title(const char *tid, const wrp_title_t *files, uint8_t *const *bufs)
{
    (void)tid; (void)files; (void)bufs;
    return -1; /* TODO, see the notes above */
}
