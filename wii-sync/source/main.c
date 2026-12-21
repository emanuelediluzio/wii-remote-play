/*
 * wii-remote-play sync homebrew.
 *
 * Started by the wake mail (NANDBOOTINFO points at its forwarder channel)
 * or by hand from the Homebrew Channel. It uploads the saves that changed
 * on the Wii, writes back the progress made in Dolphin, then either goes
 * back to standby (remote wake) or returns to the menu.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <gccore.h>
#include <network.h>
#include <fat.h>
#include <wiiuse/wpad.h>
#include "nand.h"
#include "sync.h"

static void *xfb;

static void video_init(void)
{
    VIDEO_Init();
    GXRModeObj *rmode = VIDEO_GetPreferredMode(NULL);
    xfb = MEM_K0_TO_K1(SYS_AllocateFramebuffer(rmode));
    console_init(xfb, 20, 20, rmode->fbWidth, rmode->xfbHeight,
                 rmode->fbWidth * VI_DISPLAY_PIX_SZ);
    VIDEO_Configure(rmode);
    VIDEO_SetNextFramebuffer(xfb);
    VIDEO_SetBlack(false);
    VIDEO_Flush();
    VIDEO_WaitVSync();
    /* TODO: nicer screen ("Remote Play is syncing your saves..."). The TV may
     * be off during a remote wake, so nothing here may wait for input. */
}

static void status(const char *msg)
{
    printf("%s\n", msg);
}

static int read_config(char *server, int len, int *standby)
{
    /* TODO: parse sd:/apps/wii-remote-play/config.ini (see config.example.ini);
     * wii-store's config.c can be reused. */
    (void)server; (void)len;
    *standby = 1;
    return -1;
}

/* TODO: tell a remote wake from a manual start. Ideas: the forwarder passes
 * an argument, or check how the console was powered on (STM / the
 * NANDBOOTINFO written by KD). */
static int started_by_wake(int argc, char **argv)
{
    return argc > 1 && strcmp(argv[1], "--wake") == 0;
}

int main(int argc, char **argv)
{
    video_init();
    WPAD_Init();
    fatInitDefault();

    char server[128] = "";
    int standby = 1;
    if (read_config(server, sizeof server, &standby) != 0) {
        status("Missing sd:/apps/wii-remote-play/config.ini");
        goto out;
    }

    status("Connecting...");
    int tries = 0;
    while (net_init() < 0 && ++tries < 5) ;
    if (tries == 5) { status("No network."); goto out; }

    if (nand_init() != 0) { status("Cannot open the NAND."); goto out; }

    wrp_sync_result_t res;
    int rc = sync_run(server, &res, status);
    printf("Done: %d up, %d down, %d conflicts, %d errors (rc %d)\n",
           res.uploaded, res.downloaded, res.conflicts, res.errors, rc);
    nand_shutdown();

out:
    if (started_by_wake(argc, argv) && standby) {
        /* Back to the yellow LED: WiiConnect24 keeps polling, so the next
         * "send progress home" wake can reach it. */
        STM_ShutdownToIdle();
    }
    /* Manual start: return to the Homebrew Channel / loader. */
    return 0;
}
