/* Test double for the GP-50 control board, linked at 0x300000 and run in the Andes instruction simulator.
 * test_eq_host.py points the listed stock functions here; everything else that runs is Valeton's code.
 * Script and log are lists of [u32 kind][u32 length][data padded to 4]. */
typedef unsigned char u8;
typedef unsigned int u32;

#define SCRIPT ((u32 *)0x1000000)
#define LOG ((u32 *)0x1100000)
#define S ((State *)0x1200000)
#define HEAP 0x1300000
#define GP 0x20011658
#define FLASH_LIMIT 0x200000

enum { BOOT, USB, BLUETOOTH, FLASH_SET, CUT_POWER_AFTER_ERASE, FAIL_MALLOC, HOLD_BUTTON };
enum { L_AUDIO = 1, L_REPLY, L_ERASE, L_WRITE, L_STOCK, L_BAD, L_LEAK, L_STEP };

typedef struct { u32 *log; u32 heap, live, cut, fail, up, sent; } State;

static void log_(u32 kind, const u8 *data, u32 length)
{
    u8 *to = (u8 *)(S->log + 2);
    u32 i;
    S->log[0] = kind;
    S->log[1] = length;
    for (i = 0; i < length; i++)
        to[i] = data[i];
    S->log += 2 + (length + 3) / 4;
    S->log[0] = 0;
}

int flash_read(u32 at, u8 *to, u32 length, u32 wait)
{
    while (length--)
        *to++ = *(u8 *)at++;
    return 0;
}

int flash_erase(u32 at, u32 length)
{
    u32 args[2] = {at, length}, i;
    log_(L_ERASE, (u8 *)args, 8);
    if ((at & 0xfff) || length != 0x1000 || at + length > FLASH_LIMIT)
        log_(L_BAD, (u8 *)args, 8);
    for (i = 0; i < length; i += 4)
        *(u32 *)(at + i) = 0xffffffff;
    return 0;
}

int flash_write(u32 at, const u8 *from, u32 length, u32 wait)
{
    u32 args[2] = {at, length};
    log_(L_WRITE, (u8 *)args, 8);
    if (S->cut)
        length = S->cut; /* power fails part way */
    while (length--)
        *(u8 *)at++ &= *from++; /* flash can only clear bits */
    return 0;
}

void *allocate(u32 size)
{
    u8 *block = (u8 *)S->heap;
    u32 i;
    if (S->fail)
        return 0;
    for (i = 0; i < size; i++)
        block[i] = 0xcc;
    S->heap += (size + 15) & ~7;
    S->live++;
    return block;
}

void release(void *block) { S->live--; }
int nothing(void) { return 0; }
int transport(const u8 *data, u32 length, u32 route) { log_(L_REPLY, data, length); return 0; }
void stock(u32 index, const u8 *payload) { log_(L_STOCK, (u8 *)&index, 4); }

/* The audio link starts a transfer from the buffer at gp - 28484. */
int transfer(void *port, u32 length) { S->sent = 1; log_(L_AUDIO, (const u8 *)(GP - 28484), length & 0xffff); return 0; }

/* For the real wait loop: a transfer is over at the first look, and no answer ever comes. */
int transferred(void) { u32 sent = S->sent; S->sent = 0; return sent; }

/* The stock button task updates the state while others sleep. */
void sleep(u32 time) { ((u8 *)0x20004b7c)[0] = S->up; ((u8 *)0x20004b7c)[1] = S->up >> 8; }

void drain(void)
{
    u32 i;
    for (i = 0; i < 12; i++)
        ((void (*)(void))0x15548)();
}

static void power_on(void)
{
    u32 i;
    for (i = GP - 0xf000; i < GP + 0x1000; i += 4)
        *(u32 *)i = 0;
    S->heap = HEAP;
    S->live = S->cut = S->fail = S->sent = 0;
    ((void (*)(void))0x15646)();
    ((void (*)(void))0x436d4)();
    ((void (*)(void))0x43820)();
    S->live = 0;
}

void run(void)
{
    u32 *step = SCRIPT;
    S->log = LOG;
    S->up = 0xffff;
    power_on();
    while (step[0] != 0xffffffff) {
        u32 kind = step[0], length = step[1], i;
        u8 *data = (u8 *)(step + 2);
        log_(L_STEP, 0, 0);
        if (kind == BOOT) {
            power_on();
            ((void (*)(void))0x46872)();
        } else if (kind == USB) {
            ((void (*)(u8 *, u32))0x438f0)(data, length);
        } else if (kind == BLUETOOTH) {
            ((void (*)(u8 *, u32))0x43724)(data, length);
        } else if (kind == FLASH_SET) {
            for (i = 4; i < length; i++)
                (*(u8 **)data)[i - 4] = data[i];
        } else if (kind == CUT_POWER_AFTER_ERASE) {
            S->cut = 40;
        } else if (kind == FAIL_MALLOC) {
            S->fail = 1;
        } else if (kind == HOLD_BUTTON) {
            S->up = *(u32 *)data;
        }
        drain();
        if (kind == BOOT && S->live)
            log_(L_LEAK, 0, 0);
        step += 2 + (length + 3) / 4;
    }
}
