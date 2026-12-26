/* Global EQ on the GP-50 V1.1.0 control processor: takes settings from the app, passes them to the
 * audio processor, and keeps them in flash. Built and linked into section b by patch_eq_host.py.
 * No global data, so the stock $gp stays untouched. Addresses are stock functions. */

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#define FLASH_READ ((int (*)(u32, void *, u32, u32))0x10f9e)
#define FLASH_WRITE ((int (*)(u32, const void *, u32, u32))0x11160)
#define FLASH_ERASE ((int (*)(u32, u32))0x11648)
#define SEND_AUDIO ((int (*)(u32, const void *, u32, u32))0x15480)
#define WAIT_AUDIO ((void (*)(void))0x467a2)
#define REPLY ((int (*)(const void *, u32, u32))0x40942)
#define COPY ((void *(*)(void *, const void *, u32))0x58d6a)
#define ALLOCATE ((void *(*)(u32))0x5cfb0)
#define RELEASE ((void (*)(void *))0x5cfd8)

#define SLEEP ((void (*)(u32))0x5cb88) /* milliseconds */
#define BUTTONS ((volatile const u8 *)0x20004b7c) /* refreshed every 10 ms by the stock button task, 0 = pressed */

#define SECTOR 0x1c0000 /* between the factory presets and the settings; no stock code refers to it */
#define SECTOR_SIZE 0x1000
#define MAGIC 0x31514547 /* "GEQ1" */
#define COMMAND 0x15
#define BODY 124 /* what the audio processor needs */
#define VIEW 32  /* what the app needs to show the same settings again */

enum { LIVE = 0, SAVE = 1, READ = 2 };

typedef struct {
    u32 magic, check;
    u8 data[BODY + VIEW];
} Record;

typedef struct {
    Record now, old;
    u16 command, length;
    u8 body[BODY];
    u32 chunk[64];
    u8 reply[3 + BODY + VIEW];
} Work;

static u32 checksum(const Record *record)
{
    u32 sum = MAGIC, i;
    for (i = 0; i < BODY + VIEW; i++)
        sum = (sum << 5) + sum + record->data[i];
    return sum;
}

static int load(Record *record)
{
    FLASH_READ(SECTOR, record, sizeof *record, 10);
    return record->magic == MAGIC && record->check == checksum(record);
}

static void send(Work *work, const u8 *body)
{
    work->command = 0x3000;
    work->length = 4 + BODY;
    COPY(work->body, body, BODY);
    SEND_AUDIO(0, &work->command, 4 + BODY, 0); /* 0: give up when no answer comes, 1 would repeat for ever */
}

/* Never erase anything but an empty sector or our own record. */
static int may_erase(Work *work)
{
    u32 at, i;
    if (work->old.magic == MAGIC)
        return 1;
    for (at = 0; at < SECTOR_SIZE; at += sizeof work->chunk) {
        FLASH_READ(SECTOR + at, work->chunk, sizeof work->chunk, 10);
        for (i = 0; i < 64; i++)
            if (work->chunk[i] != 0xffffffff)
                return 0;
    }
    return 1;
}

static void save(Work *work, const u8 *data)
{
    COPY(work->now.data, data, BODY + VIEW);
    work->now.magic = MAGIC;
    work->now.check = checksum(&work->now);
    if (load(&work->old) && work->old.check == work->now.check) {
        u32 i;
        for (i = 0; i < BODY + VIEW && work->old.data[i] == work->now.data[i]; i++)
            ;
        if (i == BODY + VIEW)
            return; /* unchanged: spare the flash */
    }
    if (!may_erase(work))
        return;
    FLASH_ERASE(SECTOR, SECTOR_SIZE);
    FLASH_WRITE(SECTOR, &work->now, sizeof work->now, 1000);
}

/* App message 11 15 <action> [settings]; length counts the two leading bytes. */
void eq_command(u32 index, const u8 *payload, u32 length, u32 transport)
{
    Work *work;
    if (length < 3 || !(work = ALLOCATE(sizeof *work)))
        return;
    if (payload[0] == READ) {
        work->reply[0] = 0x12;
        work->reply[1] = COMMAND;
        work->reply[2] = load(&work->old);
        COPY(work->reply + 3, work->old.data, BODY + VIEW);
        REPLY(work->reply, sizeof work->reply, transport);
    } else if (payload[0] <= SAVE && length == 3 + BODY + VIEW) {
        send(work, payload + 1);
        if (payload[0] == SAVE)
            save(work, payload + 1);
    }
    RELEASE(work);
}

/* Any of the four buttons down, twice in a row. All four "down" means the button task has not run yet. */
static int button_held(void)
{
    u32 tries, seen = 0;
    for (tries = 0; tries < 30; tries++) {
        u32 up = (BUTTONS[0] & 0x40) | (BUTTONS[1] & 0x70) << 4;
        if (up == 0x740)
            return 0;
        if (up && ++seen == 2)
            return 1;
        SLEEP(20);
    }
    return 0;
}

/* Replaces the last wait of the stock start-up sequence for the audio processor. */
void eq_start(void)
{
    Work *work;
    WAIT_AUDIO();
    if (!(work = ALLOCATE(sizeof *work)))
        return;
    if (load(&work->old)) {
        if (button_held()) /* EQ off until the next start or the next message from the app */
            work->old.data[0] = work->old.data[1] = work->old.data[2] = work->old.data[3] = 0;
        send(work, work->old.data);
        WAIT_AUDIO();
    }
    RELEASE(work);
}

/* Replaces the parser's call to its command table (r0 index, r1 payload, r7 length, [sp+4] transport). */
__asm__(".text\n"
        ".globl eq_dispatch\n"
        "eq_dispatch:\n"
        "    movi $r15, 15\n"
        "    beq $r0, $r15, 1f\n"
        "    j stock_dispatch\n"
        "1:  move $r2, $r7\n"
        "    lwi $r3, [$sp + 4]\n"
        "    j eq_command\n");
