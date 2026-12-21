#ifndef WRP_NAND_H
#define WRP_NAND_H

#include <stdint.h>

/*
 * Saves on the NAND, through ISFS:
 *   /title/<hi>/<lo>/data/...   hi = 00010000 (discs), 00010001 (channels),
 *                               00010004 (disc channels)
 *
 * Permissions: the Homebrew Channel gives AHBPROT, but ISFS still checks
 * the title's uid/gid. Options (TODO, pick one and test):
 *   - patch ISFS permissions in the running IOS through AHBPROT
 *     (as libruntimeiospatch does);
 *   - reload into an IOS with NAND permission patches (cIOS).
 * Writing is the risky part: always back up first (nand_backup_title).
 */

#define WRP_MAX_FILES 64

typedef struct {
    char     path[64];      /* relative to data/, e.g. "save1.dat" or "dir/file" */
    uint32_t size;
    char     sha1[41];      /* lowercase hex */
} wrp_file_t;

typedef struct {
    char       tid[18];     /* "00010000/524d4350" */
    int        nfiles;
    wrp_file_t files[WRP_MAX_FILES];
} wrp_title_t;

int  nand_init(void);                              /* ISFS_Initialize + permissions */
void nand_shutdown(void);

/* Lists every title with a non-empty data folder and hashes its files.
 * *out is malloc'd; caller frees. Returns the count or <0. */
int  nand_scan(wrp_title_t **out);

/* Reads one save file (buffer malloc'd, 32-byte aligned for ISFS). */
int  nand_read(const char *tid, const char *path, uint8_t **buf, uint32_t *size);

/* Copies the whole data folder to sd:/wii-remote-play/backups/<tid>/<time>/. */
int  nand_backup_title(const char *tid);

/* Replaces the data folder with the given files (after nand_backup_title).
 * Write to data.tmp-like names first, then delete the old files, then
 * rename, so a power cut never leaves a half-written save. */
int  nand_write_title(const char *tid, const wrp_title_t *files, uint8_t *const *bufs);

#endif
